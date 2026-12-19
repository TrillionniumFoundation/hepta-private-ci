# Shared-audio single-sweep actual: independent saved-data review

## Outcome

**The complete saved output is internally consistent.** Run 50551487672 / job 155981375364 finished with scientific status `INTEGER_RESIDUAL_PROPOSED`, exit 0 and complete publication. The finite analytic integer-residual objective improves. Actual F32 weight realization and full new model acceptance remain unperformed.

The independent verifier passed **43,112 assertions**. It verified the full outer artifact, both inner transports, all 16 scientific originals, the 152-observation / 584-leaf finite-law arithmetic, the complete saved search and exact 32-floor evaluation. A second reviewer reproduced the final gradient and continuous-gap arithmetic in **215 checks**. Neither review executed or imported the original science program, recomputed exp/log, ran a solver/model/codec, or generated a candidate.

Event: `dbc6afd4c4e85ff8fa9b5f51512f8da4f3a73672`. Immutable data checkout: `fe66932432d7967e2e50e3b19487f3f2a215a502`. No ref was changed by this auditor.

## Complete preservation

| Object | Bytes | SHA-256 | Git blob |
|---|---:|---|---|
| Full outer artifact, 32 members | 3710303 | `e035c1757cb048adcffbba279ad98b3836d4ca529d180b457b3b1dfb9b97d42f` | `600b67424f02cb69ea4faaf2c5dbb264ea6da66c` |
| Inner STORED ZIP, 16 members | 1641486 | `d3f4c9cad5b72676a0ad250d09d23ab6f0d5aa8017b793032af3523f66524031` | `855c348615f04ff5e688dde86bcca4d330489eb7` |
| Inner XZ | 199040 | `501d92e5376278eebefb2b024e900bf35aef260372b48b1295ab925ceedf28b9` | `ee74d458ac647ccae2ec76be4ea8fa827cd0754a` |

The two requested binary uploads—the outer artifact and inner XZ—were created through the normal Git blob API, which returned the exact locally computed Git hashes. The inner ZIP is completely bound by the XZ roundtrip; its separate upload is not claimed.

The outer ZIP expands to 3,705,763 bytes. Every STORED local header, data descriptor, central-directory entry, path, offset, size and CRC is verified, with no hidden members or trailing data. The bounded XZ decoder verifies one CRC64 stream, the actual 16 MiB LZMA2 dictionary and indexed size, and exact equality to the inner ZIP.

All 16 scientific files equal their outer `run_01/` copies and total 1,639,784 bytes. The manifest binds 15 files totaling 1,636,682 bytes and is itself 3,102 bytes. All files fit their unchanged caps, whose sum is 5,192,960 bytes. The publisher's 25 XZ chunk identities match the actual bytes. This artifact audit does not claim reception of job-log chunk streams.

## Source, input and runtime

The saved science source is 64,913 bytes, SHA-256 `899d9846f08d4567555041645998d637cca4c1b46c9163321528f1174f8d13e5`, Git `20f6af48c18023a217e21295a8c2afdf7fb49d98`. INPUT is 108,962 bytes, SHA-256 `f1bfe225d0865208cd74af501bf087e623a6c54b5fc7efaa6864f014bb416390`, Git `b64842a68329ca3e812ad7af015af834c085955c`. Both copies equal their engineering originals. Workflow, RUN, PROCESS and publisher hashes also agree.

Recorded runtime is CPython 3.12.16, one standard-library process, nice 15, RLIMIT_AS 1 GiB, CPU 550/551 seconds, FSIZE 4 MiB and NOFILE 64. Actual receipt: **24.060192186999984 wall seconds, 24.045726077999998 CPU seconds**, reported peak RSS **90832896 bytes**. These fit the frozen work/process limits. Neither cgroup limits nor desktop Torch equivalence are established.

All 43 logical roles (12,002,377 bytes), 10 physical-input identities and six verbatim embedded originals agree across input, admission, problem and receipt. Physical before/after stat versions remain producer observations; they were not re-observed here.

The output artifact lacks the original 152 WAV bodies and eight target WAVs. Therefore this audit checks saved SSE/G arithmetic and bindings, without a second raw-sample target rescoring. The scientific builder reported completing that 2,432,000-sample check; it was not rerun.

## Search and integer residual

SEARCH contains exactly 2,502 records: 950 partition starts and completions, 474 adjacent comparisons, 64 feasibility records and 64 completions. The audit verifies all **131,136 recorded grid rows**, **1,049,088 floor differences** and their hashes/bitmaps; every saved query's SSE hash; all neighboring vectors, strict interval signs, brackets, overlap rules and stable selections.

All **64 lines** finish with `ADJACENT_SIGNS_RESOLVED`; each strictly improves its incoming point according to saved disjoint partition intervals. The final full residual matches the final incumbent. There is no partial or UNKNOWN status in this actual result. One coordinate sweep with resolved one-dimensional comparisons does not imply joint optimality.

All 64 coefficients are nonzero, with 128 PCM support positions, squared PCM norm **6,247,648**, and exact zero sums in all 15 feedback bins. This is an output-space norm, not a head-weight or R8 claim.

The whole-box branch checks reproduce exactly. The smallest quality-minus-bottleneck margin is `32784095856037/824608555200000` > 0. Hence the fixed reward branch is justified on the declared box, conditional on the saved problem coefficients.

## Floors versus local losses

All 32 fixed context-by-modality floors pass exactly under the same fixed finite law. The 24 non-audio values are unchanged; all eight audio values exceed their original thresholds.

The thresholds come from older checkpoint `95899eacdca58162927aa969033c0f032a55a12ec72583678ccc5df7b20a9ce2`. The current baseline is `677ddee8fdf8751826202bf153a4b5ddf69e395777c13c0f4832d80aef360cb8`. Passing the former thresholds does not require every current-baseline mean to improve.

| Training context | Audio mean change from current 677d (decimal display) | Exact slack above original audio floor | Negative-SSE-gain occurrences |
|---|---:|---|---:|
| P06_02 | -8.5425529172e-9 | 9252211/8795824588800000 | 19 |
| P09_01 | 1.1664074262e-7 | 432909959/2931941529600000 | 0 |
| P14_03 | 3.6308068309e-8 | 27399817/488656921600000 | 0 |
| P08_25 | 1.4020594267e-7 | 740108743/4397912294400000 | 0 |
| P15_11 | 3.5953527950e-7 | 3697148611/8795824588800000 | 0 |
| P16_02 | 4.1804396596e-7 | 1408751/2874452480000 | 0 |
| P12_05 | 3.0148383170e-7 | 3199313921/8795824588800000 | 0 |
| P22_105 | 1.5507143273e-7 | 402565447/2198956147200000 | 0 |

**All 19 degraded occurrences are P06_02.** Its conditional audio mean changes by `-75138797/8795824588800000`, while retaining positive original-floor slack `9252211/8795824588800000`. The worst SSE gain is **−1,897,038**, at occurrences 15 and 17, payloads 63 and 72. The other 133 occurrences improve. The complete 19-row data remains in AUDIT.json; nothing was dropped or reweighted.

A per-occurrence improvement claim would therefore be false. Uniform-canonical quality is separate; the historical strict-all-B gate is explicitly false. The probability law is fixed in this analytic problem; future F32 realization still requires actual full-tree checking.

## Analytic gain and conditional continuous bound

The exact gain interval is obtained by opposite-endpoint subtraction of saved new-J and old-J intervals. Its two distinct rational endpoints both display as **2.3676238723370147 × 10⁻⁸**, with a strictly positive lower bound.

Complementary independent review `e207f70839dadad89e6d228ff1fe32d4fbd53adb` and complete rational record `9f3a0a13b8cdc34c8cb199423ef60ee5d8f2dfcb` verify 9,728 weighted-G terms, 64 gradient intervals, 128 quadratic endpoint maximizers and the sum. The revised peer corrects only the wording of the 19 losses: their quality decreases and SSE increases. The conditional upper bound is:

`J* − J(current) ≤ 1.8199565534088339127 × 10⁻⁸`.

It covers the declared 64-dimensional continuous box and its feasible integer/exactly realizable subsets. The eight balls are relaxed only for this upper bound. It neither proves the bound is attained nor covers the whole neural class.

The future new-Q32 interval-width budget is the exact positive fraction `36423788975808569473290038790487896701352696708907/1569275433846670190958947355801916604025588861116008628224`, approximately **2.3210577436062408 × 10⁻⁸**. The future width must be strictly less and the actual full gate must pass. A true ideal-zero-width preflight is not actual acceptance.

## What remains unclaimed

Actual bias realization, actual full-tree acceptance, actual new Q32 width and sufficient actual-width preflight remain null. Adoption, natural-population guarantees and whole-network optimality remain false. No dev inference or new selection was added. Saved exp/log endpoint envelopes were not independently re-evaluated in this data audit.

The final verifier is pass_03. Its first two readers had correctable assumptions: pass_01 rejected valid streamed ZIP descriptors, and pass_02 expected nested workflow steps instead of the actual top-level mapping. Both failure reports and reader versions are retained. An earlier exploratory print treated the roles object as a list. None altered the science or represents a scientific failure. The complementary GAP audit separately preserves its initial mistaken equality check.

## Files and handoff

- `audit_saved_shared_audio.py`: independent saved-data verifier; source hash is in AUDIT.json.
- `AUDIT.json`: 32 outer and 16 inner identities, 43,112 checks, exact context/slack/negative rows and scope.
- `REPORT.md`: this report.
- Two failed audit reports and reader versions: preserved reader history.
- Binary originals: normal Git creations above; ref publication belongs to ROOT.

