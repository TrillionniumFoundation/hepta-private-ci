# Four-domain open-set skill routing

The source is Larson et al., [An Evaluation Dataset for Intent Classification and Out-of-Scope Prediction](https://aclanthology.org/D19-1131/), EMNLP-IJCNLP 2019. The [authors’ repository](https://github.com/clinc/oos-eval/tree/828f8093932c8fe6ca7936c3d2e52903b1c523de) carries a [CC BY 3.0 license](https://github.com/clinc/oos-eval/blob/828f8093932c8fe6ca7936c3d2e52903b1c523de/LICENSE). Attribution does not imply endorsement. The present protocol groups the original intent labels into four supported domains plus abstention, preserving the original English text and the official test split. This is a new evaluation task using CLINC150. It is not the original 150-intent leaderboard metric.

Use `data/data_full.json` at Git blob `7a7b26c5f2dfbbf213f3e67d2dd0727e1af545aa` and `data/domains.json` at Git blob `60a74358e52060e60b6128ae4efe679e9d6ba69c`. No test text, predictions or score feedback enters the knowledge program before its source freeze. The menu and official groupings are public. The underlying corpus is public and may have been exposed to a model previously. This test measures generalization to held-out requests in the current experiment only.

| Action | Official domain or block | Scope |
|---:|---|---|
| 0 | All remaining domains and oos_test | Abstain. Keep unused official domains and original out-of-scope items separate for diagnostics |
| 1 | banking | Routine banking and payments |
| 2 | kitchen_and_dining | Food preparation, nutrition and dining |
| 3 | auto_and_commute | Vehicles, transport, local navigation |
| 4 | travel | Travel planning and travel services |

All 15 intent classes per supported domain are included. The six unsupported domains are credit_cards, home, utility, work, small_talk and meta. Use all test then all oos_test records, preserving original split and row order. Include exact duplicate texts if present, without relabeling. No sampling by model performance or keywords. The primary panel contains 4,500 intent rows plus 1,000 out-of-scope rows. If full dense inference is constrained, a secondary subset may be used for the dense pass, comprising the first five rows per original intent and the first 150 out-of-scope rows in file order. Report its 900 rows separately.

One request per independent state. The predictor receives only the request text. Keep IDs, labels, neighboring requests, source split and domain metadata outside the predictor. Freeze the program before making test text available. Keep all edits and controls under the same scoring standard. Report macro recall across the five output classes including abstention, accuracy on supported domains, rejection of the six remaining domains and original out-of-scope requests separately, and a 5-by-5 confusion matrix with actual class on rows and prediction on columns. Always abstaining gives macro recall 0.2. Report constant and lexical controls separately. Preserve all outcomes. A post-test derived rule or threshold requires a separate fresh validation setting.
