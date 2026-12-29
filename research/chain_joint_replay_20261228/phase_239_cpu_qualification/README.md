# CPU numerical input provenance, phase 239

[已验证] Two dependency stacks on one Desktop, three trees per stack. The 22-file source subset at cd2470e2dd81a8bdbd3ebbc26a2d49e86093b3c7 failed the frozen 151-term equality gate on both stacks. The upstream 47bb63e2d91d9511447086115368cbf6d1381b4c already addressed the numeric comparison. We only added SELECTION.lock.json to the top-level source manifest at 907a3e6e037644760fc7eeecf542eb414e6c87b0. The upstream and follow-up reports match in all analytic result fields except elapsed time within each stack. Across the two stacks all 2,002 fixed predictions agree. Both read the original selection lock unchanged. No threshold edits in our change.

| Tree | CPU sections | Manifest | Torch | Theta | Analytic |
| --- | --- | --- | --- | --- | --- |
| cd2470e2 | 5/6 | 18 | 4/4 | 42/42 | stopped before result |
| 47bb63e2 | 6/6 | 18 | 4/4 | 42/42 | 41/41 |
| 907a3e6e | 6/6 | 19 | 4/4 | 42/42 | 41/41 |

Each stack regenerated nine differing rates and ten differing normalized weights, up to one ULP from the frozen numbers. The byte identity predicate for the stored bank is separate from the formula consistency criterion. Independent Decimal checks use Machin's formula at 65 and 100 digits. They agree after binary64 projection. They checked this fixture only. Maximum relative differences of the bank from this calculation are 4.946e-15 or less for rates and 2.437e-15 or less for weights. At the second anchor t=1/5 omitted positive terms are bounded by total mass times exp(-400). See reference.py.

Run `python3 -IBO verify.py` and `python3 -IBO reference.py` after `sha256sum --check SHA256SUMS`. These are offline checks on retained data, including all six summaries. Encoded tables use base64 over zlib-compressed JSON. Each source entry stores the Git object ID, SHA256 and text. Delta has three upstream replacements and the extra proposed runner named lock. Re-executing the runner requires the indicated Python packages and a fresh output directory. Run `python tools/hcsn/qualification_20261229/run_cpu.py --output ../results` in the corresponding source tree. Earlier observations are intentionally retained. A local pilot had the old analytic 37 checks pass and Torch unavailable. An earlier Desktop wrapper stopped on a missing result after the first baseline failure. Both later full matrices handle the absent field. 
   
[未解决 / 纯概念] The source-specific CI observation for our commit had no runs or checks. Upstream GitHub workflow results in runs.json are assigned only to their own SHAs. Canceled runs give no passing evidence. These fixed numeric exercises have no semantic holdout, multi-generation benefit, independent consumer or production approval.
