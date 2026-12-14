# Reviewing two public documentation histories

On 2026-12-14 we replayed two English/Chinese Markdown pairs, one from each repository. We selected paths with visible updates in both languages to test the usefulness and cost of a checkpoint. These are **local replays**. Neither project provided a checkpoint, used Doc Review Queue in this study, or evaluated the results.

## How to reproduce

1. For each table, start with a fresh temporary folder containing a version 1 configuration with `source = "en"` and `target = "zh"`. Each revision link identifies one Git tree. Take **both** files from that tree. Save their original bytes to `en/<filename>` and `zh/<filename>`. Only the language roots were shortened. No upstream code was run.
2. Run `doc-review-queue status --format json --check` at each revision, keeping state between rows. The tables show the result **before** any local acknowledgement. A missing checkpoint or changed source returned 1. A matching source returned 0. Every report left the previous state intact.
3. Compare the pair at the indicated review points and run `doc-review-queue ack <filename>` only there. These are explicit decisions made for this experiment. Each acknowledgement was followed by a matching source and a cleared translation-edit flag.
4. For each changed source, compare the added and removed lines to `git diff --no-index -- reviewed.md current.md` using the source files from the checkpoint and current trees. Exclude headers and context. Repeated reports of the same change are separate observations of one pending task.

## Kubernetes website

File paths are `content/en/docs/concepts/overview/working-with-objects/names.md` and `content/zh-cn/docs/concepts/overview/working-with-objects/names.md`.

| Revision | What changed in this sample | Status | Target edited | Local action after report |
| --- | --- | --- | --- | --- |
| [93383341a5](https://github.com/kubernetes/website/commit/93383341a5544614518e7052c37a8d383d0e21b4) | Starting pair after a localization update | unreviewed | No baseline | Review and ack |
| [f98830b5bf](https://github.com/kubernetes/website/commit/f98830b5bf403701013c46ececb3651b55722c60) | English expands the explanation of object identity | source_changed | No | Keep open |
| [54c5ff36ff](https://github.com/kubernetes/website/commit/54c5ff36ff9de07633abfd572d54723bc8c74f94) | Chinese incorporates the list of identity attributes | source_changed | Yes | Review and ack |
| [49b1719239](https://github.com/kubernetes/website/commit/49b1719239f7e1a3047d5652d1a90a513079c0af) | Chinese edits naming rules and moves a note, English unchanged | source_unchanged | Yes | Leave as observed |

The two changed-source reports retained the same 12 added or removed lines through the localized update. After the second review, the next Chinese-only change produced no new source task. That last edit changed substantive wording. Translation review still matters even when the source matches.

## FastAPI

File paths are `docs/en/docs/tutorial/first-steps.md` and `docs/zh/docs/tutorial/first-steps.md`.

| Revision | What changed in this sample | Status | Target edited | Local action after report |
| --- | --- | --- | --- | --- |
| [6119d87586](https://github.com/fastapi/fastapi/commit/6119d875861a1ff1d4f4352fe6c87c42a8d820dc) | Starting pair after a Chinese update | unreviewed | No baseline | Review and ack |
| [1c83302d78](https://github.com/fastapi/fastapi/commit/1c83302d783783d4c9703df94b823dd39e545b63) | English changes CLI examples and adds an editor tip | source_changed | No | Keep open |
| [f3644b33cd](https://github.com/fastapi/fastapi/commit/f3644b33cdaf1b14868d77f1c309e0a455c6bac8) | English also changes links | source_changed | No | Keep open |
| [a77d04a266](https://github.com/fastapi/fastapi/commit/a77d04a26616fbef2a7fb7b7c4e15cf3bd586f8a) | Chinese reflects the commands, tip and links | source_changed | Yes | Review and ack |
| [993400812c](https://github.com/fastapi/fastapi/commit/993400812ce9f21a2a424e8366984b49b11f25f5) | Both languages update seven code snippet references together | source_changed | Yes | Leave as observed |

The source diff accumulated 14, then 18 changed lines against the same checkpoint. The translation update kept all 18 visible. The last revision produced 14 changed lines in seven hunks against the new checkpoint. The references on both sides already matched, so this was an extra confirmation with no apparent translation edit required for those references.

## What this tells us

Across all six changed-source observations, the added and removed lines matched Git's output. With a known baseline, Git already exposes the changes. The queue remembers that baseline per file and keeps a task open through later edits. This costs an explicit acknowledgement and storage of the source text. Neither time savings nor error rates were measured.

The next useful test is a maintainer trying one real update with and without the queue. Record initial setup time, how they chose the first checkpoint, any missed or unnecessary reminders, and whether they would keep the state file. See [the validation record](../VALIDATION.md) for adoption evidence.
