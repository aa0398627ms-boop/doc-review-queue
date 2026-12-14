"""Stable, readable reports; source diffs are treated as literal text."""

from __future__ import annotations

import json
import re


LABELS = {
    "missing_translation": "Missing translation",
    "source_changed": "Source changed",
    "unreviewed": "No review baseline",
    "orphaned": "Source missing",
    "source_unchanged": "Source matches baseline",
}


def visible(text: str) -> str:
    """Keep terminal control characters out of paths and source excerpts."""
    return "".join(
        char
        if char in "\n\t" or (char.isprintable() and char != "\x7f")
        else f"\\u{ord(char):04x}"
        for char in text
    )


def inline(text: str) -> str:
    text = single_line(text)
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]()#+.!|])", r"\\\1", text)


def single_line(text: str) -> str:
    return visible(text).replace("\n", "\\n").replace("\t", "\\t")


def diff_block(text: str) -> str:
    runs = [len(match.group()) for match in re.finditer(r"`+", text)]
    fence = "`" * max(3, max(runs, default=0) + 1)
    content = visible(text).rstrip("\n")
    return f"{fence}diff\n{content}\n{fence}"


def render_json(report: dict, *, include_diff: bool = True) -> str:
    if not include_diff:
        report = {**report, "entries": [{**e, "diff": ""} for e in report["entries"]]}
    return json.dumps(report, ensure_ascii=True, indent=2, sort_keys=True) + "\n"


def render_text(report: dict, *, include_diff: bool = False) -> str:
    summary = report["summary"]
    lines = [
        "Doc Review Queue",
        f"Paths needing review: {summary['needs_review']} of {summary['files']}",
        f"Source: {single_line(report['source'])}",
        f"Target: {single_line(report['target'])}",
        "",
    ]
    for entry in report["entries"]:
        marker = "REVIEW" if entry["needs_review"] else "MATCH"
        path = single_line(entry["path"])
        line = f"[{marker}] {path}: {LABELS[entry['status']]}"
        if entry["target_edited"]:
            line += " (translation edited since acknowledgement)"
        lines.append(line)
        if include_diff and entry["diff"]:
            lines.extend([visible(entry["diff"]).rstrip("\n"), ""])
    if not report["entries"]:
        lines.append("No .md or .mdx documents found. Check the directories and exclude patterns.")
    if summary.get("unreviewed"):
        lines.extend(["", "After reviewing both files, use 'ack' with the exact path shown above."])
    lines.extend(["", "A matching source baseline does not verify translation quality or completeness."])
    return "\n".join(lines).rstrip() + "\n"


def render_markdown(report: dict, *, include_diff: bool = True) -> str:
    summary = report["summary"]
    lines = [
        "# Translation review queue",
        "",
        f"**Paths needing review: {summary['needs_review']} of {summary['files']}**",
        "",
        f"Source: {inline(report['source'])}  ",
        f"Target: {inline(report['target'])}",
        "",
        "| Document | Status | Translation edited since acknowledgement |",
        "| --- | --- | --- |",
    ]
    for entry in report["entries"]:
        status = LABELS[entry["status"]]
        changed = "Yes" if entry["target_edited"] else "No"
        if entry["reviewed_source_sha256"] is None:
            changed = "N/A"
        lines.append(f"| {inline(entry['path'])} | {status} | {changed} |")
    if include_diff:
        for entry in report["entries"]:
            if entry["diff"]:
                lines.extend(["", f"## {inline(entry['path'])}", "", diff_block(entry["diff"])])
    lines.extend(
        [
            "",
            "A matching source baseline does not verify translation quality or completeness. "
            "Review the source changes and the translation before acknowledging a document.",
        ]
    )
    return "\n".join(lines) + "\n"
