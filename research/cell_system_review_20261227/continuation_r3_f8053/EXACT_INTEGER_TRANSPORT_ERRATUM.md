# R3 exact-integer transport correction

Independent delivery review found that three Python integers were passed
through JavaScript JSON.parse/JSON.stringify before the first Git upload.
They exceed JavaScript's exact-integer range. The published JSON at commit
6a379184138e05a2e4bf502632ad7f1d7939a6de therefore differed from the actual
Python output. The original Git version remains available in history.

| Field | Incorrect transported value | Exact integer |
|---|---|---|
| epsilon_q80_exact | 1208925819614629000 | 1208925819614629120 |
| wide_square_low_integer_upper | 2305843005992468500 | 2305843005992468481 |
| accumulation_integer_upper | 4.951760234512773e+27 | 4951760234512773554932760576 |

The checker now emits these three fields as decimal strings under schema
hepta.event-stem.independent-mathematical-review.r3.1. Its complete Python
stdout is retained as a UTF-8 string for transport; it is not parsed and
reserialized to publish the result.

The revised checker was rerun against both original frozen source snapshots
and exited zero. Its rational calculations, profile bounds, model parameters
and experimental thresholds are unchanged. This correction concerns the
serialized proof report. It does not change native execution logs or convert
any failed numerical case into a success.

Current file hashes are in NUMERICAL_REVIEW_EXECUTION_RECEIPT.json. Future
exact machine-integer evidence must be preserved as original bytes or use
an explicitly lossless decimal-string encoding.
