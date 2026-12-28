# Required CI compatibility review

Current reviewed source: `4f9fd71ab0332fe3efbc3e65098719ec19a8b9c6`. Both recorded check snapshots show 11 queued checks; they do not reuse the earlier f607 failure as a new result.

The independent report found a relevant upstream hosted-pair change but no authenticated match to the originally rejected socket owner. No workflow patch, CI rerun, runner change or bypass is applied. This blocker remains open.

`SOURCE_BUNDLE.compact.json` retains all eight original members. Parse and serialize with JSON.stringify(value,null,2)+"\\n" to recover the original 126366 B bundle, SHA256 96ac62069bb78f5c7bef76757feb2d2f73e7ffcf65a795891c210ffb6f32661e, Git blob 4eb927f215bde405ef1589f1e5f4b0a84b03547e.

The author's initial immutable create returned UNKNOWN; a read of the expected object returned 404. An identical-byte create retry and complete readback subsequently succeeded. Neither attempt changed refs or triggered CI. Raw provider times in the observations are preserved as provider data.
