# Synthetic review example

These files describe a fictional Widget command. Do not execute the commands in the documents; they are example content for the report.

The stored baseline represents an earlier, explicitly reviewed snapshot of `quickstart.md` and `overview.md`. In the current source, the Widget command changed from `--mode legacy` to `--mode current`. The translation then received a heading edit but still contains the old command. The queue must continue to flag the source change.

Expected report:

| Document | Expected status |
| --- | --- |
| `advanced.md` | Missing translation |
| `contributing.md` | No review baseline |
| `overview.md` | Source matches baseline |
| `quickstart.md` | Source changed; translation edited since acknowledgement |
| `retired.md` | Source missing |

From the repository root:

```sh
python -m doc_review_queue status --config examples/demo/doc-review.toml --diff
```

There are five paths and four review tasks. With `--check`, expect exit 1. See the [generated report](report.md). N/A means there is no prior translation hash to compare.

To try acknowledgement, copy this entire directory including the hidden state file. Compare both versions of `contributing.md` in the copy. If you have reviewed the pair, run `doc-review-queue ack contributing.md` there using the installed command. The count should fall to three and `quickstart.md` should still need review.
