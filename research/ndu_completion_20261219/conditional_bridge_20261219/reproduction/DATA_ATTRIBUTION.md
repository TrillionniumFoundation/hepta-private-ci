# Selected EPIC-KITCHENS annotations: attribution and reuse

The three files in `scoring_only/` contain 96 selected public narration annotations from the official [EPIC-KITCHENS-100 annotation repository](https://github.com/epic-kitchens/epic-kitchens-100-annotations). Credit belongs to the EPIC-KITCHENS dataset creators and contributors to that repository. These annotation-derived data retain their [Creative Commons Attribution-NonCommercial 4.0 International license](https://creativecommons.org/licenses/by-nc/4.0/), separately from the repository's code license. The [source license at the pinned revision](https://github.com/epic-kitchens/epic-kitchens-100-annotations/blob/ea8b40457a400c3fffa1c7f406ef3dc169cc2522/license.txt) is the controlling source; no additional commercial permission is asserted.

Pinned source revision: `ea8b40457a400c3fffa1c7f406ef3dc169cc2522`.

| Source | Bytes | Git blob | SHA-256 |
|---|---:|---|---|
| `EPIC_100_train.csv` | 8,415,872 | `a7c4d226126f60bf1a15a7524092f7c731beeea9` | `a3a7ef2e397bd8af12bd0496b09d61b1f2c1f3f6e1726fa86af50a27f4855e87` |
| `EPIC_100_validation.csv` | 1,184,998 | `5683790a9b2e22834e3932849f9a8e40b4d273a3` | `35f7932ba0a1127a96cac215a98d35398946f343e3cea9ad6688ed17eee9d75d` |

Modifications: deterministic participant-disjoint selection; preserve the selected original narration text as the reference; keep even zero-based character positions and every whitespace character, replacing remaining positions with `_` for the public damaged input. The declared source split is not the experimental split. No underlying video, audio, face image or private user input is included in this reproduction bundle. Public source identifiers (`participant_id`, `video_id`, `narration_id`) are retained to identify the selected annotation rows.

`SELECTION_MANIFEST.json` is an exact copy of the original selection manifest. `REPRODUCTION_MANIFEST.json` records exact byte identities of the three reproduced target files. They were copied only after all development-run models and predictions, and the original scores, were fixed. They are held in a separate scoring directory and have not been inserted into `run/INPUTS.json` or any actor input. This release covers the already scored development cohort, not any prospective follow-up targets.

The experiment measures restoration of annotation text. No claim is made that these narrations were independently checked against their source audiovisual media. Earlier source and transformation context is retained in `../../generative_controller/DATA_ATTRIBUTION.md`.
