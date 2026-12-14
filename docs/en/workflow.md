# Reviewing translated documentation

## Establish a checkpoint

Run `doc-review-queue status` from the directory containing `doc-review.toml`. For this repository the two files are `docs/en/workflow.md` and `docs/zh/workflow.md`. The queue shows their shared path, `workflow.md`. A new pair starts as `unreviewed`.

Read the source and the translation. Update the translation if needed. Only after review, record the exact path from the queue.

```sh
doc-review-queue ack workflow.md --config doc-review.toml
```

Check the state diff before committing it with the documents. It includes the full source text at review time. If you are just trying the commands, work on a copy.

## Review later changes

```sh
doc-review-queue status --config doc-review.toml --diff
```

Compare the old and new source. A formatting change can require a review even when the translation needs no edit. An unrelated typo fix in the translation leaves a changed source in the queue. A matching source cannot tell you whether the translation is accurate or complete.

For a missing translation, create the matching file and review it. For an orphan, decide whether to restore the source, move the translation, or retire it. A rename creates a new path. Neither an orphan nor a missing translation can be acknowledged.

## Recover a shared state file

- If many previously reviewed pairs suddenly have no baseline, check the configuration, branch and state path. Restore the last trusted state from version control before continuing. Starting over loses the old diff.
- For an invalid file, preserve a copy. Check for merge markers and a mismatched directory pair. Keep a separate state file for each pair. Never repair a snapshot by inventing a hash.
- Serialize writes. After a merge conflict, recover the last reviewed entries for unaffected paths and recheck conflicting pairs against the current files. Run `ack` only for the paths you have reviewed, then inspect `status --diff` and the state diff. Atomic replacement does not lock out another writer.

## Add CI gradually

Start with a Markdown report. Use `--no-diff` if the summary must omit source excerpts. Enable `--check` only if the team wants open translation tasks to fail the step. CI should never run `ack` to make a check pass.
