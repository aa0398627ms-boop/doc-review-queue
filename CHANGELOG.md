# Changelog

## 0.1.0 — initial preview

- Track explicit source snapshots for paired Markdown and MDX documentation.
- Report changed sources, missing translations, unreviewed pairs, and orphaned translations.
- Show source diffs and separate translation edits from source acknowledgement.
- Produce deterministic text, Markdown, and JSON reports.
- Support optional CI failure when review work remains.
- Check exact file names on both sides before acknowledgement, including on Windows.
- Explain missing configurations, missing files and state recovery. Write redirected reports in UTF-8.
- Reject invalid snapshots and Windows directory junctions. Recheck state just before atomic replacement.
- Include paired guides, tests and the example in the source distribution.

This preview uses version 1 of the configuration, state and JSON report formats.
