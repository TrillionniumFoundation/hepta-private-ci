# Annotation source and experimental reuse

The proposed new text cohort uses the official EPIC-KITCHENS-100 annotations:

- Repository: https://github.com/epic-kitchens/epic-kitchens-100-annotations
- Frozen revision: `ea8b40457a400c3fffa1c7f406ef3dc169cc2522`
- Train CSV Git blob: `a7c4d226126f60bf1a15a7524092f7c731beeea9`, 8,415,872 bytes.
- Validation CSV Git blob: `5683790a9b2e22834e3932849f9a8e40b4d273a3`, 1,184,998 bytes.
- Source license: Creative Commons Attribution-NonCommercial 4.0 International.
  https://creativecommons.org/licenses/by-nc/4.0/
- Source license file at the frozen revision:
  https://github.com/epic-kitchens/epic-kitchens-100-annotations/blob/ea8b40457a400c3fffa1c7f406ef3dc169cc2522/license.txt

Credit: EPIC-KITCHENS dataset creators and the contributors to the official
EPIC-KITCHENS-100 annotation repository. The annotation data retains its source
license, separately from any code license in this repository.

Planned modifications are deterministic participant-based sampling, preservation
of original narration text, and a declared missing-character transformation.
The resulting task concerns recovery of the annotation text. It does not assert
that the caption has been independently validated against an accompanying video.
The cohort has not been downloaded or frozen by this document; a later selection
manifest must record the actual fetched byte identities and selected row keys.

Any redistributed selected annotations must include this attribution, the source
link, the license link, the exact transformation, and the resulting selection
manifest. No commercial permission beyond the source license is asserted.
