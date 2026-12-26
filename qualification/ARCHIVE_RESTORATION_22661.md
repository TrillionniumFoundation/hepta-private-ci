# Historical archive restoration

This change preserves the original custody and HCSN branch history and research data. It does not claim new numerical or native test results.

## Original histories

- Custody: `cfbf49ed8a306359ed2c9d3eb517f07d86098b16`. The 52 evidence and source materials retain their original bytes. The two obsolete automatic publishing workflows were removed after the ordinary history merge; neither publisher was executed.
- HCSN: `efba60cdf5e2fb1ed41c0597e023381f349b017a`. Research scripts and records retain their original bytes. The 17 larger data files are represented by the existing `hepta.blob-parts.v1` format, with 500,000-byte pieces.

## Restore original data

In an independent research checkout, run the following command for each row. The destination must not already exist. The repository helper verifies ordered piece hashes, complete length, SHA-256 and the original Git blob before publishing the exact original bytes.

```sh
python3 scripts/restore_blob_parts.py <manifest-path> --output <original-path>
```

| Original path | Manifest path | Original Git blob |
| --- | --- | --- |
| `qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/all_caps.npz` | `qualification/hcsn_continuation_20261207/raw_norm_repair/artifacts/all_caps.npz.parts/manifest.json` | `20f018838b852274f0ac3f8c83a420842e397482` |
| `qualification/hcsn_rollover_audit_20261206/robustness_results/EVALUATION.json` | `qualification/hcsn_rollover_audit_20261206/robustness_results/EVALUATION.json.parts/manifest.json` | `2073f953234e93a9d631fb80af2b684b7d7d4b58` |
| `qualification/hcsn_validation_20261207_99105/audit/main_blob_manifest.tsv` | `qualification/hcsn_validation_20261207_99105/audit/main_blob_manifest.tsv.parts/manifest.json` | `9746e85d33bd97770e1d9a9659d6aa635567dbec` |
| `qualification/hcsn_validation_20261207_99105/audit/remote_branch_catalog.tsv` | `qualification/hcsn_validation_20261207_99105/audit/remote_branch_catalog.tsv.parts/manifest.json` | `adf1eb3be04ed4b6189b04b501d60be2dfb52038` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/EVALUATION.json` | `qualification/hcsn_validation_20261207_99105/context_evaluation/EVALUATION.json.parts/manifest.json` | `129281fcd1930d00dfd118f97799da289a9ff5b4` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860201.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860201.npz.parts/manifest.json` | `a1c83b6a7e33bd5bff7f37a0e3d5bc4c8f629e00` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860203.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860203.npz.parts/manifest.json` | `d3a7e5059a90abf135eeee00807ccc68df329772` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860209.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860209.npz.parts/manifest.json` | `59676fb9638ae06e887987a30eb8abb9aabcab18` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860213.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860213.npz.parts/manifest.json` | `427b95dcf8a56822d84e516eaca05a212e662287` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860221.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860221.npz.parts/manifest.json` | `223e01a47e3777822ccb5055d0e7dcb3e0471a54` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860239.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890701_860239.npz.parts/manifest.json` | `d748adca33afcf55fafff5273ccac8bfe162a52b` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860201.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860201.npz.parts/manifest.json` | `97f6c9d5bd2c104b0c6acf544fec27fbb13fd303` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860203.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860203.npz.parts/manifest.json` | `c141d50eed76673c00721405112e944967dc6179` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860209.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860209.npz.parts/manifest.json` | `4d768b346885c6af41a8fe5e8fe464107300f233` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860213.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860213.npz.parts/manifest.json` | `81a3dee5b4056a2959f394c45adcdf8ae74271d4` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860221.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860221.npz.parts/manifest.json` | `597bd0636ab1732794be93193f9d3a3f74e3bcad` |
| `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860239.npz` | `qualification/hcsn_validation_20261207_99105/context_evaluation/predictions_890703_860239.npz.parts/manifest.json` | `17a9c25974908c40af9792f8666b831b534f2d4a` |

## Historical execution inputs

The four cloud launchers retain their explicit historical commit `a08686e0fe104df0f1007c0802e4932c4e32eca1` and input SHA-256 checks. All 51 unique paths (135 consumer bindings) were checked at that exact commit. The 21 paths absent from the integration baseline are intentionally obtained from that historical commit; current-tree absence does not imply that those fixed downloads fail.

Other local research entry points require their documented historical checkout or supplied source roots. This archive merge does not replace those inputs with unrelated current implementations, run the launchers, or establish a new experiment result. Before local execution, restore the data and provision the original documented dependencies.

The 125 NPZ files were inspected only for bounded ZIP integrity, NPY headers and non-object payload structure. No pickle was deserialized, array values evaluated, model executed, or scientific conclusion revalidated.
