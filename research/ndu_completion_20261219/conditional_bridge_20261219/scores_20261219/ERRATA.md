# Post-score wording clarification

The original generated `RESULTS_ZH.md` calls SHA-256
`03d349225472d4e9e509746b35e461f70c17a9090a21c80c950d24cc47a77086`
“固定输出身份”. The more precise label is **the identity of the complete pre-scoring freeze manifest**, `../run/FIXED_BEFORE_SCORING.json`.

It is not the digest of `OUTPUTS.json` alone. The manifest identifies every retained model, input, output, training record and source snapshot. Its `OUTPUTS.json` entry is:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `run/FIXED_BEFORE_SCORING.json` | 1,699 | `03d349225472d4e9e509746b35e461f70c17a9090a21c80c950d24cc47a77086` |
| `run/OUTPUTS.json` | 705,986 | `2f50ca03b75a1a7b3cafe8b00881954c571d92606fe1d0ce89a472fce1c1f761` |

This post-score note corrects wording only. The original scoring source, generated report, raw outputs, metrics, manifests and verification receipts have not been rewritten. The retained scoring source SHA-256 remains `9b01b2e8af21741d897055e9736a1fe0b5d0e59465b13f839360a89b64cbcb48`. New publication additions are listed by the separate root publication index; the historical scoring artifact manifest continues to describe its original scope.
