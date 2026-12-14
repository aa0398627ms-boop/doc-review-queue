"""Local, explicit review snapshots for paired Markdown documentation.

A target edit never acknowledges a source edit.  Only ``acknowledge`` updates
the reviewed source snapshot.  Hashes compare normalized text, not meaning.
"""

from __future__ import annotations

import difflib
import fnmatch
import hashlib
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import stat
import tempfile
import tomllib
from dataclasses import dataclass


class QueueError(Exception):
    """An invalid configuration, unsafe path, or incomplete operation."""


@dataclass(frozen=True)
class Config:
    root: Path
    source: Path
    target: Path
    state: Path
    exclude: tuple[str, ...]


_SUFFIXES = {".md", ".mdx"}
_STATUSES = (
    "missing_translation",
    "source_changed",
    "unreviewed",
    "orphaned",
    "source_unchanged",
)
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def _relative_path(value: object, *, document: bool = False) -> str:
    if not isinstance(value, str) or not value:
        raise QueueError("Paths must be nonempty strings.")
    if "\\" in value or any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF for c in value):
        raise QueueError(f"Use a UTF-8 path with '/' separators and no control characters: {value!r}")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or PureWindowsPath(value).drive
        or (os.name == "nt" and any(":" in part or part.endswith((" ", ".")) for part in path.parts))
        or ".." in path.parts
        or path.as_posix() != value
        or value == "."
    ):
        raise QueueError(f"Use a canonical relative path without '.' or '..': {value!r}")
    if document and path.suffix not in _SUFFIXES:
        raise QueueError(f"Expected a .md or .mdx document path: {value!r}")
    return value


def _inside(path: Path, directory: Path) -> bool:
    return path == directory or directory in path.parents


def _is_junction(info: os.stat_result) -> bool:
    # Path.is_junction() is unavailable on Python 3.11.
    return os.name == "nt" and getattr(info, "st_reparse_tag", 0) == stat.IO_REPARSE_TAG_MOUNT_POINT


def _check_components(root: Path, path: Path) -> os.stat_result | None:
    """Reject link traversal and distinguish a missing path from a failed lookup."""
    try:
        relative = path.relative_to(root)
    except ValueError as error:
        raise QueueError(f"Path must remain inside the configuration directory: {path}") from error
    current = root
    info = None
    for part in relative.parts:
        current = current / part
        try:
            info = current.lstat()
        except FileNotFoundError:
            return None
        except OSError as error:
            raise QueueError(f"Cannot inspect path {current}: {error}") from error
        if stat.S_ISLNK(info.st_mode) or _is_junction(info):
            raise QueueError(f"Symbolic links and junctions are not supported: {current}")
        if current != path and not stat.S_ISDIR(info.st_mode):
            raise QueueError(f"Expected a directory: {current}")
    return info


def _validate_config(config: Config) -> None:
    if not config.root.is_absolute() or config.root != config.root.resolve():
        raise QueueError("The configuration root must be an absolute resolved directory.")
    for path in (config.source, config.target, config.state):
        if not path.is_absolute() or ".." in path.parts:
            raise QueueError(f"Configuration paths must be normalized absolute paths: {path}")
        _check_components(config.root, path)
    if _inside(config.source, config.target) or _inside(config.target, config.source):
        raise QueueError("Source and target directories must be separate, non-nested trees.")
    if config.state == config.root:
        raise QueueError("The state path must name a file, not the configuration directory.")
    for tree in (config.source, config.target):
        if _inside(config.state, tree) or _inside(tree, config.state):
            raise QueueError("The state file must be separate from both documentation trees.")
    if not isinstance(config.exclude, tuple) or any(
        not isinstance(pattern, str) or not pattern for pattern in config.exclude
    ):
        raise QueueError("Exclude patterns must be a tuple of nonempty strings.")


def load_config(path: Path) -> Config:
    """Load version-1 TOML. Paths are relative to the TOML file's directory."""
    try:
        path = Path(path)
        if not stat.S_ISREG(path.lstat().st_mode):
            raise QueueError(f"Expected a regular TOML configuration file: {path}")
        config_path = path.resolve(strict=True)
        data = tomllib.loads(config_path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError as error:
        raise QueueError(
            f"Configuration not found: {path}. Run from the documentation project root, "
            "pass --config PATH, or create doc-review.toml with version = 1, source and target."
        ) from error
    except (OSError, ValueError, RuntimeError) as error:
        raise QueueError(f"Cannot load configuration {path}: {error}") from error
    allowed = {"version", "source", "target", "state", "exclude"}
    if set(data) - allowed:
        raise QueueError(f"Unknown configuration keys: {', '.join(sorted(set(data) - allowed))}")
    if type(data.get("version")) is not int or data["version"] != 1:
        raise QueueError("Configuration version must be 1.")

    def setting(key: str, default: str | None = None) -> str:
        try:
            return _relative_path(data.get(key, default))
        except QueueError as error:
            raise QueueError(f"Invalid configuration key {key!r} in {path}: {error}") from error

    source = setting("source")
    target = setting("target")
    state_path = setting("state", ".doc-review-state.json")
    exclude = data.get("exclude", [])
    if not isinstance(exclude, list) or any(
        not isinstance(pattern, str) or not pattern for pattern in exclude
    ):
        raise QueueError("Configuration 'exclude' must be an array of nonempty strings.")
    root = config_path.parent
    config = Config(root, root / source, root / target, root / state_path, tuple(exclude))
    _validate_config(config)
    if config.state == config_path:
        raise QueueError("The state file cannot overwrite the configuration file.")
    return config


def _mapping(config: Config) -> tuple[str, str]:
    return (
        config.source.relative_to(config.root).as_posix(),
        config.target.relative_to(config.root).as_posix(),
    )


def _normalize(text: str) -> str:
    return text.removeprefix("\ufeff").replace("\r\n", "\n")


def _sha256(text: str) -> str:
    try:
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
    except UnicodeEncodeError as error:
        raise QueueError("Text contains invalid Unicode data.") from error


def _read_bytes(root: Path, path: Path) -> bytes:
    info = _check_components(root, path)
    try:
        if info is None or not stat.S_ISREG(info.st_mode):
            raise QueueError(f"Expected a regular file: {path}")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(path, flags)
        with os.fdopen(descriptor, "rb") as handle:
            return handle.read()
    except OSError as error:
        raise QueueError(f"Cannot read {path}: {error}") from error


def _read_document(config: Config, path: Path) -> tuple[str, str]:
    try:
        text = _normalize(_read_bytes(config.root, path).decode("utf-8"))
    except UnicodeDecodeError as error:
        raise QueueError(f"Document must be UTF-8: {path}") from error
    if text.startswith("\ufeff") or "\r\n" in text:
        raise QueueError(f"Remove repeated UTF-8 BOMs or repeated CR before LF in {path}")
    return text, _sha256(text)


def _excluded(config: Config, relative: str) -> bool:
    return any(fnmatch.fnmatchcase(relative, pattern) for pattern in config.exclude)


def _scan(config: Config, directory: Path, *, optional: bool = False) -> dict:
    info = _check_components(config.root, directory)
    if info is None:
        if optional:
            return {}
        raise QueueError(
            f"Source documentation directory does not exist: {directory}. "
            "Check 'source' relative to the configuration file."
        )
    if not stat.S_ISDIR(info.st_mode):
        raise QueueError(f"Expected a documentation directory: {directory}")
    documents = {}

    def visit(current: Path) -> None:
        try:
            with os.scandir(current) as listing:
                items = sorted(listing, key=lambda item: item.name)
            for item in items:
                path = current / item.name
                relative = path.relative_to(directory).as_posix()
                is_document = path.suffix in _SUFFIXES
                if item.is_symlink():
                    if is_document and not _excluded(config, relative):
                        raise QueueError(f"Symbolic-link documents are not supported: {path}")
                    # Never follow a directory symlink, including links outside root.
                    if item.is_dir():
                        raise QueueError(f"Symbolic-link directories are not supported: {path}")
                    continue
                if item.is_dir(follow_symlinks=False):
                    if os.name == "nt" and _is_junction(item.stat(follow_symlinks=False)):
                        raise QueueError(f"Directory junctions are not supported: {path}")
                    visit(path)
                elif is_document and not _excluded(config, relative):
                    _relative_path(relative, document=True)
                    documents[relative] = _read_document(config, path)
        except OSError as error:
            raise QueueError(f"Cannot scan documentation directory {current}: {error}") from error

    visit(directory)
    return documents


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise QueueError(f"Duplicate key in the state file: {key!r}")
        result[key] = value
    return result


def _state_bytes(config: Config) -> bytes | None:
    if _check_components(config.root, config.state) is None:
        return None
    return _read_bytes(config.root, config.state)


def _load_state(config: Config) -> tuple[dict, bytes | None]:
    source, target = _mapping(config)
    raw = _state_bytes(config)
    if raw is None:
        return {"version": 1, "source": source, "target": target, "entries": {}}, None
    try:
        return _parse_state(raw, source, target), raw
    except QueueError as error:
        raise QueueError(
            f"Invalid state {config.state}: {error} Check the configured state path "
            "or restore the last reviewed state from version control."
        ) from error


def _parse_state(raw: bytes, source: str, target: str) -> dict:
    try:
        state = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError) as error:
        raise QueueError(f"Invalid state JSON: {error}.") from error
    if not isinstance(state, dict) or set(state) != {"version", "source", "target", "entries"}:
        raise QueueError("State must contain exactly version, source, target, and entries.")
    if type(state["version"]) is not int or state["version"] != 1:
        raise QueueError("State version must be 1.")
    if state["source"] != source or state["target"] != target:
        raise QueueError("State source/target mapping does not match the configuration.")
    if not isinstance(state["entries"], dict):
        raise QueueError("State entries must be an object keyed by document path.")
    for relative, entry in state["entries"].items():
        _relative_path(relative, document=True)
        if not isinstance(entry, dict) or set(entry) != {
            "source_text", "source_sha256", "target_sha256"
        }:
            raise QueueError(f"Invalid state entry structure for {relative!r}.")
        text = entry["source_text"]
        if not isinstance(text, str) or _normalize(text) != text:
            raise QueueError(f"State source_text must be normalized UTF-8 text: {relative!r}")
        for name in ("source_sha256", "target_sha256"):
            if not isinstance(entry[name], str) or not _DIGEST.fullmatch(entry[name]):
                raise QueueError(f"Invalid {name} in state entry {relative!r}.")
        if _sha256(text) != entry["source_sha256"]:
            raise QueueError(f"State source hash does not match its snapshot: {relative!r}")
    return state


def _diff(previous: str, current: str, path: str) -> str:
    lines = difflib.unified_diff(
        previous.splitlines(keepends=True),
        current.splitlines(keepends=True),
        fromfile=f"{path} (reviewed)",
        tofile=f"{path} (current)",
    )
    output = []
    for line in lines:
        output.append(line)
        if not line.endswith("\n"):
            output.append("\n\\ No newline at end of file\n")
    return "".join(output)


def collect(config: Config, *, include_diff: bool = True) -> dict:
    """Return a deterministic, read-only review queue for the current files."""
    _validate_config(config)
    state, _ = _load_state(config)
    sources = _scan(config, config.source)
    targets = _scan(config, config.target, optional=True)
    entries = []
    for path in sorted(sources.keys() | targets.keys()):
        source = sources.get(path)
        target = targets.get(path)
        baseline = state["entries"].get(path)
        source_hash = source[1] if source else None
        target_hash = target[1] if target else None
        reviewed_hash = baseline["source_sha256"] if baseline else None
        if source is None:
            status = "orphaned"
        elif target is None:
            status = "missing_translation"
        elif baseline is None:
            status = "unreviewed"
        elif source_hash != reviewed_hash:
            status = "source_changed"
        else:
            status = "source_unchanged"
        entries.append({
            "path": path,
            "status": status,
            "needs_review": status != "source_unchanged",
            "target_edited": bool(baseline and target_hash != baseline["target_sha256"]),
            "source_sha256": source_hash,
            "reviewed_source_sha256": reviewed_hash,
            "diff": _diff(baseline["source_text"], source[0], path)
            if include_diff and status == "source_changed" else "",
        })
    summary = {"files": len(entries), "needs_review": sum(item["needs_review"] for item in entries)}
    summary.update({status: sum(item["status"] == status for item in entries) for status in _STATUSES})
    source, target = _mapping(config)
    return {"schema_version": 1, "source": source, "target": target, "entries": entries, "summary": summary}


def _write_state(config: Config, state: dict, previous: bytes | None) -> None:
    """Write once, after every selected document has been validated."""
    temporary = None
    try:
        _check_components(config.root, config.state)
        config.state.parent.mkdir(parents=True, exist_ok=True)
        _check_components(config.root, config.state)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="\n", delete=False,
            dir=config.state.parent, prefix=f".{config.state.name}.", suffix=".tmp",
        ) as handle:
            temporary = Path(handle.name)
            json.dump(state, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        # Check after the potentially slow serialization, as close to replace as possible.
        if _state_bytes(config) != previous:
            raise QueueError("The state file changed during this operation. Retry the review.")
        os.replace(temporary, config.state)
        temporary = None
    except (OSError, ValueError) as error:
        raise QueueError(f"Cannot save state {config.state}: {error}") from error
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def _selected_document(
    config: Config, tree: Path, relative: str, listings: dict[Path, set[str]]
) -> tuple[str, str]:
    """Require the same spelling as status, even on case-insensitive filesystems."""
    path = tree / relative
    if _check_components(config.root, path) is not None:
        parent = tree
        for part in PurePosixPath(relative).parts:
            if parent not in listings:
                try:
                    listings[parent] = set(os.listdir(parent))
                except OSError as error:
                    raise QueueError(f"Cannot inspect {parent}: {error}") from error
            if part not in listings[parent]:
                break
            parent = parent / part
        else:
            return _read_document(config, path)

    source, target = _mapping(config)
    if tree == config.source:
        raise QueueError(
            f"Missing source: {source}/{relative}. Use the exact case-sensitive path "
            f"shown by 'status', relative to {source!r} (for example, 'guide.md')."
        )
    raise QueueError(
        f"Missing translation: {target}/{relative}. Create or rename it to match "
        "the source path and case, then review both documents before running 'ack'."
    )


def acknowledge(config: Config, paths: list[str]) -> list[str]:
    """Explicitly acknowledge selected existing source/target pairs atomically."""
    _validate_config(config)
    if not isinstance(paths, list) or not paths:
        raise QueueError("Select at least one explicit document path to acknowledge.")
    selected = sorted({_relative_path(path, document=True) for path in paths})
    state, previous = _load_state(config)
    updates = {}
    listings: dict[Path, set[str]] = {}
    for relative in selected:
        if _excluded(config, relative):
            raise QueueError(f"Cannot acknowledge an excluded document: {relative}")
        source_text, source_hash = _selected_document(config, config.source, relative, listings)
        _, target_hash = _selected_document(config, config.target, relative, listings)
        updates[relative] = {
            "source_text": source_text,
            "source_sha256": source_hash,
            "target_sha256": target_hash,
        }
    state["entries"].update(updates)
    _write_state(config, state, previous)
    return selected
