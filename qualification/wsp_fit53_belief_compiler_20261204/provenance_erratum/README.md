# Checkpoint provenance correction, 2026-12-04

The fixed input of this B49 qualification is **the frozen derived research
baseline `d64fe724...`, not the untouched original trained fit53 checkpoint**.
The old input bytes, plans, seals, failed primary, accepted LP and FISTA
candidates, native executions and raw receipts remain unchanged. This
correction changes the interpretation of the comparator, not those records.

| Identity | Bytes | SHA256 |
|---|---:|---|
| Original trained renewal checkpoint | 384440 | `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937` |
| Historical continuation incumbent, pretty JSON | 641543 | `56f1440b6ac62ed8c35edbeabfff7503e8aab4c5d739f9dc1487f6845890e437` |
| Same incumbent, archived gzip | 172562 | `b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24` |
| Same incumbent, compact JSON used in this qualification | 384444 | `d64fe724e54a73aed5ae4bb638e8b2f0ffd2168668016b038cfd57d5b72b8f0c` |

The original training archive has SHA
`87173e7699117f9870393832f428b9f3e0046efe7f92035be7b37f5348ad9124`,
14,316,376 bytes. Ten published Git binary parts and all 3,550 regular
archive members were authenticated. The model and its original training
receipt were recovered from that archive without running training.

The old [checked continuation study](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d0120e208ed81515837a7530c9f6943af03e87f/tools/hcsn/wsp_20261104/joint/records/results_checked.json.gz)
explicitly binds fit53 source `608e4f54...` to candidate `56f1440b...`.
Its [algorithm](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d0120e208ed81515837a7530c9f6943af03e87f/tools/hcsn/wsp_20261104/joint/run_head_edit.py)
fits the 147 continuation coefficients using masked proximal least squares,
then selects a fixed-grid lambda using original validation full-policy
utility. Fit53 selected lambda .001 from `[1e-5,1e-4,1e-3,1e-2,.1,1]`,
using 341 collected rows from 64 TRAIN worlds and 69 rows from 16 VAL worlds.
Its norm radius was .6493010465191316 and observed edit L2 was
.2214354430092608. This is an earlier statistically fitted readout.

The [later input builder](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5669aa349fde9eb0b6692dbfaa55a1b9897f6e69/tools/hcsn/wsp_native_value_20261105/value_edit/prepare_inputs.py)
copies the trained model, installs the saved continuation head and checks
that exact historical candidate hash. Subsequent packages call it C or KEEP.
Those names identify an incumbent of those experiments, not the training
endpoint.

The audit also checks saved [A/C heads](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/2d0120e208ed81515837a7530c9f6943af03e87f/tools/hcsn/wsp_20261104/analytic_belief_compile/records/fit_53_BEFORE_TEST.json):
A matches every original trained head word, C matches every current derived
head word. Installing C into the trained model reproduces the historical
pretty JSON and its archived gzip payload exactly; compact serialization
reproduces every current `d64fe724...` byte. Exactly all 147 Q words differ
from training. The other 4,177 network words, including encoder and Belief,
and every non-network field are unchanged.

## Consequences for this package

The observed B49 LP/FISTA quality equality and all 792 target-action checks
remain valid **relative to the fixed derived baseline, on the two disclosed
worlds, under normalized stored T/C**. They do not demonstrate that the
12-word Belief edit alone improves the untouched trained model. The
original training-model anchor is a separate fixed-candidate experiment,
archived in [PR 8010](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8010).
Its distinct results must not be substituted into the historical B49 receipt.

The environment here is the policy checkpoint's normalized stored tables.
It is separate from the original independent synthetic CTMC generator.
The original confusion matrix was calibrated from 64 TRAIN packets with
counts `[[32,0],[0,32]]` and .5-per-cell smoothing. Neither this package nor
that calibration authenticates unknown FullHX population decoder confusion
or market dynamics.

Frozen plans and machine receipts retain their historical field names such
as `original_json` and `original_head`. In those records these names mean
the SHA-bound input of that run. They must be read with this correction.
The current READMEs and PR description now name the derived baseline
explicitly. Before-correction READMEs, manifests and follow-up index are
preserved in `before_correction/`, and their original Git commit is
`62f9ca67573765dfbd8687cae73382c93e883dc6`.

`BASELINE_LINEAGE_AUDIT.json` contains the exact word-domain and identity
checks. The included audit source only reads retained historical records;
it invokes no fitting, policy forward, DP or new sample draw. Model arrays
and complete private training records remain outside this review package.
