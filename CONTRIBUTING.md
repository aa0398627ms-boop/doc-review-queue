# Contributing

Start with a reproducible documentation-review problem: a small source/translation pair, the previous checkpoint, the change, and the report you expected. Synthetic reproductions are welcome; label them as such and remove private material.

## Local development

Python 3.11+ is required. Run from the checkout:

```sh
python -m unittest discover -s tests -v
python -m doc_review_queue status --config examples/demo/doc-review.toml --diff
```

No runtime dependencies are required. Keep the source comparison deterministic. Changes to the state schema must include a migration or an explicit incompatibility error. A translation edit must never automatically acknowledge a changed source.

Tests should exercise observable behavior, especially source changes, acknowledgement, invalid state, and file boundaries. Avoid relying on the current date, network access, or a user's Git identity.

## Build and check an install

Use a build environment with Python 3.11+ in the checkout.

```sh
python -m pip install build
python -m build
```

This creates a source archive and a pure-Python wheel in `dist/`. The source archive includes the documentation, tests and demo, including both checked-in state files. Extract it in a fresh directory and run the tests and demo there too.

Copy the wheel to a directory outside the checkout. In a new, activated virtual environment in that directory, run the following with the actual wheel name.

```sh
python -m pip install --no-index --no-deps doc_review_queue-0.1.0-py3-none-any.whl
python -m pip check
doc-review-queue --version
python -m doc_review_queue --version
```

Point the installed command at the demo using an explicit `--config` path. Expect 5 paths and 4 tasks, with exit 1 only when `--check` is used. Try acknowledgements on a copy. Check the package metadata, README links, changelog, and hosted workflow results before tagging.

## Changes and releases

Explain the user problem in a pull request, include a focused regression case where appropriate, and update the relevant documentation. Keep experimental status and limitations accurate. Check the actual installed package, not just imports from the source checkout, before a release.

Use the [issue tracker](https://github.com/aa0398627ms-boop/doc-review-queue/issues) for bug reports and trial feedback. If you tried the tool on real documents, describe how you chose the first checkpoint, one useful or unnecessary alert, and how the workflow compared with your previous approach. Do not attach private state files, reports, or full source snapshots.
