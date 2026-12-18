# Original empty-patch harness failure: run 46730466876

The first automatic qualification failed before the frozen container task was reached.
This directory preserves the failure and the independent artifact readback. It does not
change the original result, rerun the workflow, or qualify a model, learned Cell, payment,
or useful-work claim.

## Exact run and complete original

| Item              | Identity                                                                                                                              |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| Source            | `13093338bdf14c068a13e90dec7289e63a589bd8` ([source PR #7903](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7903))  |
| Workflow          | [run 46730466876](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46730466876), attempt 1, job `142940093438` |
| Original artifact | `15532754202`, `official-empty-patch-e1-46730466876-attempt-1`                                                                        |
| Complete ZIP      | 116,588,529 bytes, SHA-256 `91eda5ae68678f86a765bf44755bfb66df5f4d4334cc9e41cbde7a8ff1ecba96`                                         |
| Manifest          | All 327 original members and all 326 manifest entries verified                                                                        |
| Actual source     | All 34 selected source files matched independent Git blob identities; before and after observations were identical and clean          |

The complete ZIP is preserved as
[hepta-official-empty-patch-e1-failure-run-46730466876.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-1ce917b0c11481918318822cef676234_2a707b49f4e88191b36ca8a6f555e3a2&account_id=personal),
version 0. The successful standard upload was performed once by the root owner after an
independent complete-file SHA check. `PROVENANCE.json` binds its file identifiers and
the same byte identity. The complete ZIP exceeds GitHub's ordinary 100 MiB Git blob
limit; this directory contains selected small originals and readback records, not a
replacement complete archive.

## What failed

The supervisor's only recorded host command was
`systemctl show heptaempty46730466876a1.slice --property=LoadState --value`.
It returned exit 0 and exactly the seven bytes `loaded\n`. The original preflight
required `not-found` and raised `RuntimeError: do not adopt an existing unit`.

The fixed source and complete retained command and exception trace place this refusal
before the creation intent, image pull, container creation and worker invocation.
That is a derived reached-stage finding. The original outer `task_calls` field remains
`UNKNOWN`; it is not rewritten to zero. The outer collector then raised a separate
`FileNotFoundError` for the absent worker loaded-code report. The original nested
supervisor failure remains inside the outer result.

The fixed task remains the original physical row 1957,
`Project-MONAI__MONAI-3837`. No replacement row, gold solution patch, external model,
or consumed final dataset was used. Container execution, its full 10 fail-to-pass and
36 pass-to-pass panel, and scoped container CPU measurement remain unqualified.

## Completed engineering gates and limits

The actual bootstrap reported 53 verified wheels, 6,682 installed payloads, four
installed script bodies, 12 wheel mapping controls and six physical subprocess
controls. These are engineering results. They are not task passes or learning gains.
The hosted final formatter and blob policy commands were not reached. Driver and
subprocess timings are nested and cannot be summed into an independent total.

`read_original.py` and `bind_source.py` are the exact two locally executed readers,
both of which returned exit 0. They only read and hash the original archive and its
metadata; they did not import or execute archive code. Their original fixed local
paths and output bytes are preserved. `SOURCE_PINS.json.gz` records the independently
read Git identities used by the second reader.

The original readback was written before the complete ZIP upload, so its historical
`raw_original_persistence` value still says the durable save was pending.
`PROVENANCE.json` records the later successful save without rewriting that report.
All `.gz` files use standard gzip and round-trip to their exact original bytes;
raw and stored sizes, SHA-256 values and Git blob identifiers are recorded separately.

`FORMAT_PREPARATION_ORIGINAL.zip` preserves the earlier source-format preparation
records: 15 members, 14 manifest entries, and the original receipt with Git blob
`232c96204c61a01a2dad4a8e80a76471a3741aea`. Packing those already retained records did
not rerun formatting, controls or a task. The four earlier subprocess-control archives
remain reachable in the parent source history.

This evidence publication changes no workflow, executable candidate, frozen input,
budget, or success threshold. The first run remains failed, and any executor correction
requires a distinct reviewed source epoch.
