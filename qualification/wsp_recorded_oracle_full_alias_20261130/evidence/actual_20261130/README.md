# Complete recorded-oracle alias audit

## Result

The single authorized audit completed for all five original parents and all 160 original GEN graphs. It checked 72,374 state rows and retained every one of the 9,731 repeated full417 groups, containing 20,276 rows. **No group had an empty intersection of its recorded optimal action sets.** Every group's exact recorded minimax action gap was zero. No chosen-lowest-index-label disagreement was hidden by a compatible tie either. The complete scalar observations are in [RESULT.original.json](RESULT.original.json).

This is a negative obstruction result on the authenticated historical states. It does not prove that a shared linear head, an edit inside the prescribed ball, or any particular optimizer can realize all of those actions. It is not a new-world quality result, an initial-NDU bound, a global optimum certificate, or a claim that unobserved states have no representation conflict.

| Parent | All GEN rows | Distinct full417 groups | Repeated groups | Rows in repeated groups | Empty optimal-set intersections |
| --- | ---: | ---: | ---: | ---: | ---: |
| 11 | 12,839 | 10,480 | 2,186 | 4,545 | 0 |
| 23 | 13,565 | 11,660 | 1,683 | 3,588 | 0 |
| 37 | 16,352 | 13,823 | 2,321 | 4,850 | 0 |
| 53 | 14,413 | 12,871 | 1,488 | 3,030 | 0 |
| 71 | 15,205 | 12,995 | 2,053 | 4,263 | 0 |
| Total | 72,374 | 61,829 | 9,731 | 20,276 | 0 |

The H49-only census and the full417 census have the same counts in this audit. The fixed terminal words and legal mask did not further split these particular H49 groups. This is an observation about the complete retained data, not a claim about every possible representation or future state.

## Why this was a distinct audit

The previous [PR7484 result at 0234243f](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/0234243f86f5088d0b6fd038661c2dca0369c785/qualification/wsp_renewal_alias_actual_20261129) counted all original H49/full417 duplicates, but its action-compatibility test was restricted to 1,350 necessary-support rows. Its oracle was an exact recomputation in the fixed-terminal restricted Bellman family. In particular, the old fit53 compatibility statement concerned 251 necessary-support rows, not all 14,413 recorded rows.

Before the new audit, the old implementation and original summary were read completely. [PRIOR_SCOPE_AUDIT.json](PRIOR_SCOPE_AUDIT.json) records their exact source/result commits and byte hashes. The new question uses every original state, including states without positive initial occupancy, and the already stored graph `qstar`, `masks`, and `optimal_values`. It does not rerun the old exact Bellman calculations or reinterpret the necessary-support result as an all-state result.

## Exact question and arithmetic

For a row s, let L_s be its nonempty legal action set. The stored finite binary64 values are interpreted as exact dyadic rational numbers. The entry first verifies

    V_s = max_{a in L_s} Q_s,a.

It then retains the entire optimal set

    O_s = {a in L_s : Q_s,a = V_s}.

No tolerance and no single chosen argmax label replaces this set. Within each parent, the grouping key is the complete concatenation of:

1. 49 little-endian binary64 hidden/bias words: 392 bytes.
2. The original KEEP terminal score words for actions 0, 4, and 5: 24 bytes.
3. The six-bit legal action mask: one byte.

The result is a 417-byte key. The dictionary groups by those actual bytes. SHA256 is a retained identity label, not the equality predicate. Signed-zero and subnormal representations remain distinct where their words differ.

For each repeated group G, the audit calculates

    I_G = intersection_{s in G} O_s,
    delta_G = min_{a in L_G} max_{s in G} (V_s - Q_s,a).

There are at most six actions, so this is finite enumeration of exact rational gaps, not an optimizer. Because every row's recorded gap is nonnegative, delta_G is positive exactly when I_G is empty. A zero gap states that at least one shared legal action is recorded-optimal for every row in that group. The actual run found delta_G = 0 for all 9,731 repeated groups.

For a deterministic row-local policy with fixed terminal scores, equal full417 keys force the same action, including the same declared tie rule. An empty intersection would therefore obstruct matching this recorded all-state oracle at every row. The converse is much weaker: nonempty intersections establish compatibility of the recorded action sets, but do not establish simultaneous linear-head inequalities, radius feasibility, or numerical attainability after serialization.

The arithmetic is exact for the **recorded** binary64 Q and V words. It is not an exact recomputation of the Bellman recurrence that originally produced those words. The audit uses neither occupancy nor transition-probability normalization, and does not add row-local gaps into an initial-value bound. Its groups may include unreachable states.

## Input and execution closure

The protocol was frozen at [49477337](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/49477337533eb975611c97ff63554f340decd6db/qualification/wsp_recorded_oracle_full_alias_20261130) after the root reviewer read all three new operational sources and the theory without finding a P0/P1 blocker. All eleven public files were fetched back byte-for-byte before the sole actual request was started.

The entry authenticated the complete original protocol and all 170 original objects: five model containers, five hidden NPZ files, and 160 graphs. The model containers were hashed but not decoded or executed. It authenticated the original completed calibration owner, the entire thirteen-member calibration archive, and all 2,445 retained frame headers and payload hashes. It decoded only the 160 original KEEP score frames. Original graph state order and every selected H row interval were checked before grouping. The fixed original numerical reader and the actual Python/NumPy binary identities were recorded; the census itself performs no BLAS or neural evaluation.

Seven new manufactured controls passed once. They cover compatible ties, a three-set empty intersection despite pairwise intersections, exact word distinctions, a smallest-subnormal gap, invalid recorded maxima, inclusion of unreachable rows, a complete manufactured 2,445-header/160-frame reader contract, and bounded archive/corruption rejection. Existing owner and numerical controls were not repeated. One surplus newline in three evidence transcriptions was corrected against the retained exact Git/tool text before the freeze; the correction changed no operational source or executed test. The correction record preserves both byte identities.

The actual request used the already qualified, unchanged single-science-process owner `9bc0f7b6`. The original formal session ended with exit code zero. The owner reported SUCCEEDED, scientific COMPLETE, the child reaped, ECHILD observed, no unexpected descendant, and certain cleanup. The complete scientific archive has 16 members and passed the owner's byte checks. [OWNED_FINAL.original.json](OWNED_FINAL.original.json), [PROCESS_RESULT.original.json](PROCESS_RESULT.original.json), and [EXTERNAL_RESULT.original.json](EXTERNAL_RESULT.original.json) retain those facts separately.

## Independent artifact verification

An independent standard-library verifier subsequently read the complete original result archive, checked every member's CRC, byte length, SHA256, and equality with the local original, and checked the complete source/request identity. It did not import the audit implementation or NumPy.

For all 20,276 retained member rows, it reconstructed the exact full417 key from the authenticated original H words, original calibration score frame, and original graph mask. It checked equality within each group and uniqueness between retained keys. It bound the retained Q/V words directly to each original graph, recomputed every optimal action set and exact gap with `Fraction.from_float`, and verified all 9,731 intersections and minimax records. All 160 original H/score/graph world bindings and the retained key-order commitments matched. [INDEPENDENT_READBACK.json](INDEPENDENT_READBACK.json) records the scope and cost. This is artifact/certificate verification, not a second model, DP, or full-census experiment.

The full group records and original arrays remain in the private original package. Public evidence contains scalar results and commitments only.

## Cost and limits

| Phase | CPU seconds | Wall seconds | Boundary |
| --- | ---: | ---: | --- |
| Sole actual owner, externally waited | 5.159409 | 5.2296034040045924 | Includes owner and waited science through owner exit |
| Nested owner measurement | 5.152990 | 5.173285006007063 | Diagnostic subset of the previous row; do not add it again |
| Independent readback | 2.162074518 | 2.172915957009536 | Before verifier receipt write and exit |

The fixed owner allowance was 120 CPU seconds and 150 wall seconds. The seven manufactured tests reported 0.135 seconds in unittest; their total CPU was not measured. Preparation, final documentation, and artifact packaging are separate from the actual-science measurement, and the report does not disguise unmeasured work as zero.

All scientific counters were zero for model/hidden forwards, Bellman DP, gradients, optimizers, parameter edits, new worlds, and entropy. The audit scanned authenticated recorded values only. This closes the proposed full-recorded-oracle alias check with a negative result; it gives no reason to repeat the same census or to claim that the remaining weight-space feasibility question has been solved.
