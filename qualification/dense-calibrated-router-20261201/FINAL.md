# Separate final-only stage

This command is defined before any final scoring. It implements the existing frozen protocol from #7756 and depends on the calibrated native command plus the development-selection runner. Publishing these files is not an execution result.

The final invocation requires an explicit publication commit, exact SELECTED.json SHA256, the complete unchanged calibration execution, the same source commit and the same native executable. It reads SELECTED.json and the calibration manifest directly from the named Git object, verifies every local calibration file, checks the frozen protocol and four model artifacts, and verifies the top-ranked distinct decision interval. The coordinator must first publish and independently read back that selected evidence. A local uncommitted selection is insufficient.

Only after those checks does an exclusive local consumption marker permit reading the frozen 3,823-row pool. The source is authenticated by the earlier input-freeze SHA256; row order, pixel domains, duplicates, class counts and row commitments are also checked. The compact native input contains only the original index, label and 64 pixels under the existing one-MiB cap. It uses the native evaluation schema; no cap, model, route threshold or final row is changed.

The same selected candidate runs intact, cut-parent, cut-child and the frozen half-period mismatch. Each diagnostic is compared row for row with an independent projection of the intact predictions, preserving original parent/child outputs. A fifth native call changes only labels and must preserve every other prediction field. The primary intact gate remains zero formerly correct old-class regressions and at least 1,522/1,902 new-class correct. Diagnostics cannot rescue a failed primary result.

A completed experiment can have primary_gate_passed=false. That is a final negative result to retain, not a reason to reselect or retry. Input or execution failures also preserve the attempt and its access/score state. The local marker prevents accidental repetition from the same selection directory; it is not a distributed single-use capability or physical execution attestation. No candidate change, refit, threshold adjustment, payment, activation or useful-work claim is authorized by this runner.

The source qualification and final evaluation are separate recorded epochs. Original native crate/example controls precede any tooling in each applicable epoch. The selected executable identity must still match; all post-tool source changes are reported. The final-only command itself performs no fitting.

final_controls.py uses 3,823 generated synthetic images with the frozen class counts solely to check the existing byte bound and malformed-input refusal. It reads no public final image, opens no native model, and provides no accuracy evidence.

Every native call also checks the original selected model digests and its own frozen input digest before and after execution. Native result identities are compared with those fixed values. Replacing a model or input path between calls cannot redefine the experiment. The qualification wrapper pins the formatted native Git blobs from af4784cdbdc057e9664c48dc3033f961f758d154, runs the original controls before tools, and exposes separate development and final invocations. It never accepts a final path in development mode.
