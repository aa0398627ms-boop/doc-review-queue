# Doc Review Queue

[简体中文](README.zh-CN.md) · [Example report](examples/demo/report.md) · [Validation](VALIDATION.md)

Find source edits that still need a human translation review in parallel Markdown folders.

Suppose an English guide changes an installation flag. A contributor then fixes a typo in the Chinese title. Which change still needs attention? Doc Review Queue shows the English diff against the last **explicitly reviewed source**. The typo fix leaves that task open.

```text
[REVIEW] quickstart.md: Source changed (translation edited since acknowledgement)
-python widget.py --mode legacy
+python widget.py --mode current
```

Version 0.1.0 is an early command-line tool for teams that already review files in Git. It runs locally with Python 3.11+ and no runtime dependencies. It has no network calls, telemetry, API keys, or translation service. See [the alternatives](docs/RESEARCH.md) if you already use a message catalog or translation platform.

## Try it without installing

From the root of the checkout or unpacked source archive, run

```sh
python -m doc_review_queue status --config examples/demo/doc-review.toml --diff
python -m doc_review_queue status --config examples/demo/doc-review.toml --format json --check
```

The [fictional example](examples/demo/README.md) contains **5 paths and 4 review tasks**. The first command exits 0. The second exits **1** because work remains. Leave its checkpoints intact, or copy the example to try `ack`.

## Install from source

Use a dedicated virtual environment in the **tool checkout**. On macOS or Linux run

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
doc-review-queue --version
```

In Windows PowerShell, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
$env:Path = "$PWD\.venv\Scripts;$env:Path"
doc-review-queue --version
```

The Windows path change lasts for this shell session. In either shell, `python -m doc_review_queue` also works with the installed interpreter. Building from source may download setuptools. The project has no PyPI release. For an offline install, use a locally built wheel as described in [Contributing](CONTRIBUTING.md).

## Review your first document

1. In the same shell, switch to **your documentation project**. For this example, use an existing `docs/en/guide.md` and `docs/zh/guide.md`. Create a UTF-8 file named `doc-review.toml` in the project root.

   ```toml
   version = 1
   source = "docs/en"
   target = "docs/zh"
   state = ".doc-review-state.json"
   exclude = ["drafts/*"]
   ```

2. Run `doc-review-queue status --diff`. With no checkpoint, an existing pair is `unreviewed`. There is no previous source to diff yet. Read both files and correct the translation if needed.
3. Run `doc-review-queue ack guide.md` to record only this review. Use the exact path from the report, relative to the source folder. For a nested file use `ack setup/install.mdx`. To name a file starting with a dash use `ack -- -guide.md`.
4. Run `doc-review-queue status --check`. When only this pair exists, the count is now 0. Change the source and rerun `status --diff`. Editing the translation alone leaves the source diff pending until you review and explicitly acknowledge it.

To run from another directory, put `--config path/to/doc-review.toml` **after** the command name. All paths inside the file resolve from its parent directory. A single `ack` may name several reviewed pairs. If one is invalid the entire update fails. Only `ack` writes checkpoints. Neither command modifies your documents.

## Read the queue

| Status | Meaning | Needs review |
| --- | --- | --- |
| `unreviewed` | Both files exist, with no recorded checkpoint | Yes |
| `source_changed` | The source differs from its checkpoint | Yes |
| `missing_translation` | Only the source exists | Yes |
| `orphaned` | Only the translation exists | Yes |
| `source_unchanged` | The source matches its checkpoint | No source-review task |

**A matching source cannot establish translation accuracy or completeness.** With a checkpoint, `target_edited` compares the translation hash independently and also detects a deleted translation. Without a checkpoint the flag is false and the Markdown report shows N/A. Only `source_changed` has a source diff.

## Share checkpoints deliberately

- The default state file is `.doc-review-state.json`. It contains **full reviewed source text**, source and translation hashes, and the directory mapping. The first successful `ack` creates it. Review the diff before committing it with the configuration and documents. Private snapshots and reports belong outside public commits.
- Source text removed later can remain in the state, a diff, or Git history. Deleting both files hides the entry and retains the checkpoint. Reusing that path can bring it back. Renames are treated as different paths.
- Each language pair needs its own configuration and state file. A missing state starts an empty history. If unexpected, restore the reviewed file before acknowledging anything. Corrupt or mismatched state stops both commands. See [recovery and team workflow](docs/en/workflow.md).

## Reports and CI

```sh
doc-review-queue status --format markdown > translation-review.md
doc-review-queue status --format json --no-diff > translation-review.json
doc-review-queue status --check
```

Text needs `--diff` to print source changes. Markdown and JSON include them by default. Use `--no-diff` to omit source excerpts. Keep output files outside both document trees. Redirected CLI output is UTF-8. Some older shells can re-encode redirected output.

| Exit | Meaning |
| --- | --- |
| 0 | Successful report or acknowledgement, including a report with pending work without `--check` |
| 1 | `status --check` found pending review work |
| 2 | Invalid input, configuration, state, or file operation |

Start CI with a report. Use `--check` only if pending translations should block that step. This project's own paired guide uses a read-only job summary.

## Matching rules and limits

- Use `/` separators with exact case. Pair paths ending in lowercase `.md` or `.mdx`. The source directory must exist. A missing target counts as an empty tree.
- Keep both trees separate and inside the configuration directory. Put the state outside both trees. Symlinked documents, directory symlinks and Windows junctions are unsupported. Documents are read as text.
- Optional `exclude` patterns use case-sensitive Python `fnmatchcase` on each relative path in both trees. `*` can match `/`. Patterns filter files and do not prune directory traversal.
- A single leading UTF-8 BOM and CRLF/LF differences are normalized. Other whitespace and front matter can trigger review. Repeated BOMs or a repeated CR before LF cause an input error.
- State is replaced atomically without a cross-process lock. Serialize writes and review merge conflicts. No automatic bulk acknowledgement or semantic translation scoring is provided.

## Development

```sh
python -m unittest discover -s tests -v
```

[Contributing](CONTRIBUTING.md) · [Product brief](docs/PRODUCT_BRIEF.zh-CN.md) · [Changelog](CHANGELOG.md) · [MIT license](LICENSE)
