# First-render visual review

The frozen `plot_comparison_results.py` was run once on the actual recovered
comparison, the passing records audit and its paired rows, and the passing
Direct algebra audit. It returned exit code 0 with `rendered = true`,
`publication_ready = true`, and zero issues. Publication readiness here means
that the displayed evidence is bound and complete; it is not a quality gate.

The PNG was opened directly with `view_image`. The full image was inspected:
the title, four panels, axis labels, numerical annotations, work table and
scope footnotes are legible, with no observed clipping or material overlap.
No layout change or second render was needed. The first PNG and PDF remain
unchanged.

The plot visibly retains the negative findings: Direct's positive endpoint
CE changes, lost development correct predictions, and measured time above the
matched BP search arm. The shared zero reference and displayed correct counts
are intact. The time panel keeps nested intervals separate, and the work panel
retains Direct's forced-law, observation and solver costs alongside zero body
VJP/JVP counts. No model, derivative, solver or training was run to draw it.

## Artifact identities

- `HCSN_REFLECTED_COMPARISON_20261221.png`: 962,054 bytes;
  SHA256 `5f833a62a2590e2a5cfafd760359dbf968b87f3c580c7c6f06cfe75720506b57`.
- `HCSN_REFLECTED_COMPARISON_20261221.pdf`: 35,075 bytes;
  SHA256 `0dff57056194e9abaaf907d5e3670470db0a642302090063dcf3ff1a4c5d2cd0`.
- `COMPARISON_PLOT_MANIFEST.json`:
  SHA256 `b871621bdc9213782686f31e24f4d26db0a90097fd58c142320ea19ff8ed5b46`.

The plot manifest records 7.0106163719992765 wall seconds and
6.985869671 CPU seconds from after argument parsing/output-directory creation
through the PNG/PDF writes, excluding the final manifest write. The separate
`PLOT_PROCESS_RECEIPT.json` retains the exact command and complete subprocess
cost, including startup and termination: 7.665278974998728 wall seconds,
5.760133 user CPU seconds and 1.869402 system CPU seconds. These are nested
measurements and must not be added. Stdout and the empty stderr are preserved.

This review is a visual inspection, not an additional scientific run or a
replacement for the saved-data audits.
