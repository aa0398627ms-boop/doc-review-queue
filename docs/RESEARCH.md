# Research notes

Checked: 2026-12-14. These notes separate observed primary-source facts from the product hypothesis. They are not an exhaustive survey or evidence of adoption. No third-party implementation code was copied for this research.

## Product hypothesis

Some teams already maintain translated Markdown as ordinary files in Git and want an explicit record of which source version a person has reviewed. A small local queue might fit their workflow without introducing a translation service or message-catalog pipeline. This hypothesis has not been validated with external users.

The proposed v0.1 records a source-text snapshot only after a person acknowledges an individual file. Later scans compare the current source with that snapshot. Editing the translation alone does not acknowledge source changes. The report shows source-file differences; it does not establish semantic equivalence or translation quality. Plain-text formatting changes can also appear in the queue.

## Primary sources and their limits

### Kubernetes localization triage

- [Issue #54896](https://github.com/kubernetes/website/issues/54896) describes problems with using timestamps and commit chronology to identify outdated translations. In particular, a minor localized edit can conceal an earlier source update. The issue was closed on October 21, 2026, because the merged triage script covered the team's immediate needs.
- [Merged PR #55731](https://github.com/kubernetes/website/pull/55731) added `scripts/l10n-outdatedness-triage.py` on June 17, 2026. It compares current source and localized documents using structural and version-related signals, produces Markdown reports, and explicitly leaves final judgment to maintainers.

These sources demonstrate a real maintenance workflow and an existing solution. They do not show that Kubernetes needs this prototype or would adopt it. Our acknowledged source-snapshot workflow differs from comparing the current source and translation, but that difference is not evidence of superiority.

### Sphinx and gettext

- [Sphinx internationalization documentation](https://www.sphinx-doc.org/en/master/usage/advanced/intl.html) describes extracting source messages into POT templates, maintaining translations in PO catalogs, and updating catalogs when source content changes.

This is an established alternative with a different unit of work: translatable messages rather than a manually acknowledged whole source file. Teams already using it may not need another review-state system. The cited documentation does not establish that Sphinx uses the file-snapshot algorithm proposed here.

### mdpo

- [mdpo repository](https://github.com/mondeja/mdpo) provides Markdown translation tooling using GNU PO files.

Markdown projects can therefore use a catalog-based workflow without this prototype. Before recommending a new queue, check whether adopting or retaining that workflow would solve the team's problem more effectively.

### Crowdin

- [Crowdin file management](https://support.crowdin.com/file-management/) documents source-file revisions, comparisons between previous and updated source strings, and choices about retaining translations and approvals after an update.

Source-change review and explicit approval are already part of larger translation workflows. This prototype has a smaller local scope; it does not replace Crowdin's collaboration features. This source is not evidence that Crowdin uses file-level hashes or snapshots internally.

### Alternatives considered

- [envgap](https://github.com/Pinak-Datta/envgap), [envsleuth](https://github.com/k38f/envsleuth), and [envlint](https://github.com/drawliin/envlint) already cover environment-variable checks overlapping a generic code-versus-`.env.example` tool. This motivated rejecting that broad starting point. Whether a particular framework has a useful narrower gap would require separate research.
- [uv issue #11455](https://github.com/astral-sh/uv/issues/11455) discusses why an editable installation can fail to expose problems present in a built wheel, including missing package data. It is evidence of a packaging concern, not proof that a new standalone release verifier is needed. The issue was closed as not planned.

## Boundaries for the prototype

The initial audience is a team already reviewing paired Markdown files manually. v0.1 handles one source/translation directory pair, records acknowledgments per file, and produces text, Markdown, or JSON reports. It operates locally without a paid API. Optional CI checking must not be described as automatic translation approval.

The baseline state can contain complete source text. Pilot use should involve content appropriate for publication. Before sharing state or reports, inspect what they contain: an old snapshot can retain text removed from the current source. Local execution does not make generated files safe to publish indiscriminately.

There is no claim of a vacant market, a novel tracking primitive, adoption by any cited project, or accuracy on an external dataset. Public issue discussions establish that a category of work exists; they do not establish demand for this particular implementation.

## Validation plan

First verify deterministic behavior with labeled demonstrations, including source-only changes, translation-only edits, missing files, and explicit acknowledgment. Then compare the workflow with a few willing maintainers' existing processes, using traceable source changes and their own review decisions. Record setup effort, useful reminders, unnecessary reminders, and continued use. Do not infer semantic errors from a missing acknowledgment, or present demonstration fixtures as real-world adoption.

If an existing script, catalog workflow, or platform is sufficient, the appropriate result may be to use that solution rather than extend this prototype.

The [historical replay](HISTORY.md) looks at two real documentation paths. The [validation record](../VALIDATION.md) tracks local checks and external feedback separately.
