# Validation record

Local release checks for 0.1.0 on 2026-12-14. The test suite, fictional example, project guides, public document histories and external feedback answer different questions.

## Functional checks

The input archive matched all 39 SHA-256 entries, including 38 project files. Before any implementation changes, the original suite ran on both environments below.

| Code | Runtime | Passed | Skipped | Failed |
| --- | --- | ---: | ---: | ---: |
| Original | Windows 11, CPython 3.13.17 | 23 | 3 | 0 |
| Original | Cygwin, Python 3.12.12 | 26 | 0 | 0 |
| Updated | Windows 11, CPython 3.11.9 | 42 | 3 | 0 |
| Updated | Windows 11, CPython 3.13.17 | 42 | 3 | 0 |
| Updated | Windows 11, CPython 3.14.11 | 42 | 3 | 0 |
| Updated | Cygwin, Python 3.12.12 | 44 | 0 | 0 |

Command: `python -m unittest discover -s tests -v`. Native Windows could not create symlinks (WinError 1314). The three affected tests ran with Cygwin symlink support. Native Windows also ran one Windows-only NTFS junction test outside the restricted shell. In a restricted shell without junction permission, that test also skips. Cygwin is a POSIX environment on Windows. The original handoff separately reported 26 passing tests on Linux with Python 3.12.16.

Reproduced and fixed the following failures.

- On a case-insensitive disk, `ack GUIDE.md` could succeed while the real `guide.md` stayed unreviewed. The spelling of each component is now checked in both trees.
- A legacy output encoding could make a successful acknowledgement appear to fail. Tested a Unicode MDX path with an ASCII pipe and verified UTF-8 output.
- An absent configuration, a repeated source prefix, or a missing translation previously produced low-level errors. Diagnostics now identify the next action. UTF-8 BOM-prefixed TOML loads.
- Malformed state with very large numbers previously raised a traceback. Damaged or mismatched state now produces exit 2 and remains intact. Ambiguous repeated BOM or CR input is rejected before saving an unreadable checkpoint.
- A simulated competing state update during serialization survived, as did the last checkpoint after a simulated replacement failure. Temporary files were removed. A race is still possible in the final check/replace interval.
- The original source archive omitted local README targets. A clean source distribution now includes the demo, both tracked checkpoints, guides, tests, and linked documentation.

## Installation and package contents

- Installed the checkout with `python -m pip install .` in a dedicated environment. Built the source archive, then the wheel from that archive with Python 3.13.17, build 1.6.1 and setuptools 84.2.1. See [reproduction steps](CONTRIBUTING.md).
- Checked relative Markdown links and file names in the project and unpacked source archive. Verified the wheel includes the MIT license, targets Python 3.11+, and declares no runtime dependencies.
- Installed the wheel with `--no-index --no-deps` in a fresh environment. Ran `pip check`, verified both CLI entry points report 0.1.0 and checked imports came from the installed package outside the checkout.
- PyPI's project JSON and simple index endpoints both returned HTTP 404 for `doc-review-queue` on the check date. The control request for pip returned 200. This does not reserve or guarantee the name. No PyPI publication was performed.

## Synthetic demonstration

```sh
python -m doc_review_queue status --config examples/demo/doc-review.toml --diff
python -m doc_review_queue status --config examples/demo/doc-review.toml --format json --check
```

The original and updated tools both reported 5 paths and 4 review tasks, with exits 0 and 1 respectively. All five statuses occurred once. The changed command in `quickstart.md` remained visible with `target_edited=true`. The installed wheel matched the checked-in [Markdown report](examples/demo/report.md).

On a copy, acknowledging a valid path alongside a missing translation returned 2 and left the entire state byte-for-byte unchanged. Acknowledging only `contributing.md` reduced the count to 3. The original demo state did not change.

## Project's own workflow

The paired [English](docs/en/workflow.md) and [Chinese](docs/zh/workflow.md) guides began with no pending work. Updating the English guide produced exit 1. Updating the Chinese guide left that source task open with the translation-edit flag set. After comparing the two guides, an explicit `ack workflow.md` restored exit 0. This exercise checks the project's own process.

## Public document histories

[Two local replays](docs/HISTORY.md) cover nine revisions, including a simultaneous edit in both languages that still required confirmation. The sample was selected for inspection. It provides no population statistics or upstream defect claims.

## External use and hosted checks

No independent maintainer trial, external adoption or measured time saving has been verified. Record future trials separately with permission, date, a reproducible example and both useful and unnecessary reminders. Report hosted tests from the [actual Actions runs](https://github.com/aa0398627ms-boop/doc-review-queue/actions), separately from the local environments above.
