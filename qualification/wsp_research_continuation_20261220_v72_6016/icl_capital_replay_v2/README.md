# Fixed public ICL patch replay — V2

This package contains one actual Colab T4 replay of a published sparse patch for a pinned Qwen2.5-0.5B checkpoint, all 31 collected public scientific artifacts and two logs, and one independent offline review of saved outputs. The model was restored byte-for-byte according to the saved full-parameter hash manifests and locally reviewed raw slice buffers.

Read [the full Chinese report](ICL_V2_ACTUAL_REPLAY_AND_SCORING_REVIEW_ZH.md) for the four-format results, permissive author scorer, two explicit strict secondary descriptions, costs, rollback evidence, and limits. This is an exposed fixed-patch replay; no editor search, gradient fit, or Hepta trading performance improvement is claimed.

The original scientific files are unmodified. `analysis/` contains derived checks, never replacement primary outcomes. Running the reviewer locally uses only saved files and the Python standard library; the completed one-run receipt is already included, so publication does not rerun it.

[PUBLIC_SCOPE_AND_EXCLUSIONS.json](PUBLIC_SCOPE_AND_EXCLUSIONS.json) documents retained temporary cloud work paths and excluded private controller/account evidence. Source and model licenses are retained in `review_sources/`. Full model weights are identified but not redistributed.

The successor eight-subset/one-fixed-gradient comparison is separate and was not executed as part of this evidence package.
