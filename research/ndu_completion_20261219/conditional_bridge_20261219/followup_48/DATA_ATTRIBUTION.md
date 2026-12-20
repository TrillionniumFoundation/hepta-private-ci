# Selected annotation data attribution

The public input masks and scoring-only target text derive from the official
[EPIC-KITCHENS-100 annotations](https://github.com/epic-kitchens/epic-kitchens-100-annotations)
at revision `ea8b40457a400c3fffa1c7f406ef3dc169cc2522`.
Credit remains with the EPIC-KITCHENS dataset creators and contributors.

The annotation data retains [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/),
separately from code in this repository. The upstream
[license](https://github.com/epic-kitchens/epic-kitchens-100-annotations/blob/ea8b40457a400c3fffa1c7f406ef3dc169cc2522/license.txt)
applies to these selected and transformed annotations.

The transformations are fixed participant-based sampling, historical participant
and caption/input exclusions, deterministic global deduplication and masking:
keep even zero-based positions and every whitespace character; replace each
other position with an underscore. Target narration text is preserved exactly.
The full rules are in PLAN.json and EXCLUSIONS.json; source byte identities and
selected participant IDs are in selection/SELECTION_MANIFEST.json.

The 48 scoring targets were published after the generation outputs were sealed
and scored, for reproducibility. They are not generation inputs. No accompanying
media were accessed or used to independently validate the captions in this study.
