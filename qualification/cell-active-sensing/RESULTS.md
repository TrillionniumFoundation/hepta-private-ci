# Native information value: arithmetic qualification results

The nine source files were published at commit
`4c787224a132021b9cfc37b9e62cea517f36ef39`, fetched and checked byte for byte
before both formal runs. Each run compiled a fresh object and ELF shared
library using clean compiler pin `1f42d962952a9ab76ac9d09be453d074e587b7fb`
and executed the actual scalar C ABI. No task confirmation, external probe,
owner mutation or learned belief was run.

## Mathematical scope

The [first derivation](DERIVATION.md) assumes independent binary goal and mode
beliefs. The [joint extension](JOINT_DERIVATION.md) allows any normalized 2x2
joint table and gives sharp bounds when only the marginals are known.
The same marginals can yield opposite probe decisions: q=3/4, p=1/2, sensor
error zero and cost 1/8 give net value +1/8 under independence, but -1/8 for
the stated correlated table. The sensor model, unit reward, optimal terminal
action and one-step horizon are assumptions, not learned properties.

## Actual finite qualification

| Check | Product belief | Arbitrary joint belief |
| --- | ---: | ---: |
| Valid represented inputs | 2,543 | 4,649 |
| Domain/normalization refusals | 16 | 26 |
| Original-probability quantization cases | 1,034 | 1,034 |
| Malformed host ABI cases, zero dispatch | 8 | 8 |
| Actual native calls | 6,152 | 10,384 |
| Native integer disagreement | 0 | 0 |
| Maximum represented real-utility error | 2.9802322388e-8 | 2.9802322388e-8 |
| Maximum observed original-belief error | 8.8317696242e-8 | 1.0286835300e-7 |
| Proved full quantization bound | 5/(2Q) = 1.4901161194e-7 | 11/(2Q) = 3.2782554626e-7 |
| Query-decision disagreements near zero | 2 | 2 |
| Formal-run wall seconds | 0.724850792 | 2.332422745 |

Q=2^24. All differing decisions are inside the proved margin band. Explicit
boundary cases are retained; random tests alone rarely exercise this issue.
Joint arithmetic also checks nearest/even half ties with both even and odd
represented costs. Rounding gross value before subtraction is part of the ABI.

For the joint formula, 1,215 exact marginal/noise/cost configurations attain
both association bounds. The independent-belief special case agrees exactly
in all 1,215 configurations. These finite checks accompany the derivation;
they are not independent statistical trials. Native output is in [-Q,Q/2],
and INT64_MIN exclusively signals refusal.

## Artifacts and retained failures

The product ELF SHA256 is
`d7128ff3157daf0a6550d190b885190ea74025dca2e322bba53ec6a3eb9cbb3a`;
the joint ELF SHA256 is
`84a14957ec8573a32e3ba4c22f666f36303f61ae9545995c81513132ee888b9e`.
Their uncompressed case corpus SHA256 values are respectively
`e89e2f3583de10f67da6f985d449356f4f3a62e22eef392c3dc8acb39759a2c9`
and `40ab06ccc833d64351e120b33a496f92639e25008541ca77323b85e5639d1fa5`.

[The complete archive](evidence/run_01/all_arithmetic_runs.tar.gz) has 60 files
from all six development/formal output directories: source snapshots, Core,
native objects, shared libraries, compressed per-case records and reports.
It is 729,807 bytes, SHA256
`ab0a12057518e7338f27b5b662621bf73c601e808d3228248df7bacfb1879d81`.
Every member was read back against the [manifest](evidence/run_01/MANIFEST.json).
Formal reports are also exposed as [product](evidence/run_01/PRODUCT_REPORT.json)
and [joint](evidence/run_01/JOINT_REPORT.json).

The first joint development build was rejected for duplicate SSA names before
native execution; its failed report and exact source remain in the archive.
The first product development run passed without the deliberately near-zero
and malformed-wrapper cases. Those were added before source freeze.
Where unchanged, development and formal corpora are identical; they are not
counted as new data or repeated scientific confirmation.

## Remaining integration

An actual probe needs an owner-recorded identity, outcome and cost. PERC must
update belief from that receipt; CTRL must consume the accepted cohort and
joint or explicitly independent belief model. Compare final task utility with
always/never-query, supplied physics and matched learned beliefs, providing
every arm the same sensor and cost. Calibration, incorrect sensor models,
action-induced state changes and multiple probes need separate experiments.
This does not establish task gain, Cell superiority, learned association,
full HIA self-hosting or RSI.
