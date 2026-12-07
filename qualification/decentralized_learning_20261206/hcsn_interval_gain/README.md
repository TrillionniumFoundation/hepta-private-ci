# HCSN fixed-table interval qualification, attempt 01

**The exact-arithmetic run completed, and all 12 predeclared conservative M2 matrices were rejected. No positive stability certificate was produced.** The 12 records contain six distinct coupling matrices: frozen and program16_11 share the same recurrent parameters within each original seed. Duplicate matrices are not independent evidence.

This is a qualification of a real-arithmetic reference using exact values of the pinned binary32 tables. It does not prove actual FP32 stochasticity, mass conservation, bounded runtime error, arbitrary asynchronous scheduling, or stability/instability of the nonlinear deployed network.

## Frozen input and procedure

The source was frozen and independently reviewed before its unique Phase B execution. Both phases bind source manifest SHA256 `162cff4d122cabac9cb8635c7e4c79a7cde4287b6d35eccbdd3a758344b4006d`.

Phase A constructed the fixed HCSN geometry once under the declared Python/NumPy/SciPy runtime, exported its exact little-endian binary32 bits, and read all 12 already sealed recurrent parameter arrays. This is a new reconstruction of the old public fixed tables, not a claim to recover an earlier process's RAM.

- TABLES.json: `536c3e2b41e06e343e5eb0afd28a5dda042bee7aa08afc9686e230d076fb1c79`.
- EXPORT_RECEIPT.json: `0018b4f357f8256f091fbfc8b9d1fd21459c77b2732018694846a92efed740cd`.
- Phase A job: `1a24c5fb78e-e37d-147de`, terminal exit 0.
- Phase B job: `1a24c6c038b-e37d-1486d`, terminal exit 0.
- Phase B execution record: `ddbeeb830b2bd56ae9671ceed739234a4e2f06085f183d06df5eb426ffba2c7d`.

Phase B used only standard-library exact rational arithmetic. The predeclared exponential enclosure uses degree 24, 512 outward dyadic fractional bits, scaling to at most 1/2, a proved Taylor-tail bound, reciprocal enclosures for negative arguments, and outward rounding at each squaring. The precision and thresholds were not changed after results. No extra eigensolver, optimized vector search, new model forward, training head, BP, fit, or fresh episode ran.

The source, protocol, pins, syntax-only receipt and independent static review are retained as they existed. The complete raw bundle contains 32 files, including every case and every exponential-stage record; all 32 copies were checked against native full-file SHA256 before packaging and every tar member was verified after decompression.

## Actual result

The strict lower bound satisfies

`2^-1065 <= epsilon < 2^-1064`.

It is retained as a rational, not replaced by floating zero. The exact drive coefficient is

`beta = 0x1a36e3 / 0x2147ae00 ≈ 0.0030769233359299562`.

This coefficient is **not exactly 1/325**; that expression corresponds to ideal decimal-source constants, not the exported binary32 values.

The table below gives rounded display values. Decisions use the exact hexadecimal numerator/denominator pairs in the original case records.

| Seed | max diagonal C | max row sum C | 2 beta d + beta² d² | Witness cell |
|---|---:|---:|---:|---:|
| 65201 | 5.514361526373 | 9.869265454062 | 0.034222423498 | 7 |
| 65203 | 3.618210480903 | 10.398351522442 | 0.022389855241 | 5 |
| 65209 | 7.154337745112 | 7.154337745112 | 0.044511285046 | 2 |
| 65311 | 3.221303036149 | 5.639468245035 | 0.019921646814 | 2 |
| 65317 | 7.096369814992 | 7.096369814992 | 0.044146738377 | 2 |
| 65323 | 2.673385892051 | 4.708230799477 | 0.016519270717 | 0 |

Every diagonal witness satisfies `2 beta d + beta² d² >= epsilon`. Therefore the particular nonnegative comparison matrix

`M2 = (1-epsilon) I + 2 beta C + beta² C²`

is not Schur for every case. No q, positive vector v, or v condition number was manufactured; all such certificate fields remain null. The rejected bound is an over-approximation. Its rejection does not establish actual nonlinear or FP32 instability.

The separately derived common-norm criterion M* was not computed or certified. Even a successful M2 condition must not be silently substituted for M*: for example, epsilon=1/2 and beta*c=0.21 give q2=0.9641, whereas the explicit rho=1-epsilon/2 construction gives q*=0.75+0.21/0.75=1.03.

## Costs and scope

Phase A outer wall was **1.496705701 seconds**, user CPU 0.676789 and system CPU 0.149277. It reconstructed one fixed geometry and read 12 existing parents. It ran zero neural forwards, fits and fresh episodes.

Phase B outer wall was **1.607271394 seconds**, user CPU 0.630676 and system CPU 0.020149. Inner wall was 1.348466213 and inner CPU 0.568268995 seconds. These scopes and exclusions are explicit in their outer receipts.

Phase B counted 104 Bernoulli requests, 156 exponential requests, 104 unique exponential arguments, 1,248 Taylor terms, 171 squarings, 64,512 exact C products and 64,512 corresponding accumulations. The largest exact integer was 54,244 bits, within the frozen 262,144-bit cap. Both Python runs recorded optimize=0/debug=true where applicable.

Cloud-side packaging is separately recorded and is not part of the interval calculation. It performed no model, fit, prediction, or task generation. The complete 32-member archive is 122,816 bytes, SHA256 `21a2c516279685586d51e3caa92c7ab374155518d855b001668071af1cec65aa`.

## What this resolves and what remains

The previous symbolic conditions now have concrete, auditable values for the declared tables and all 12 existing settings. This closes the missing-value/evaluation step and records a negative qualification result. It does not close the desired useful circuit stability guarantee.

A separate post-result mathematical note proves a structural ceiling for this shortest-path minorization formula. Tightening only the drive interval or exponential precision, while retaining the same formula and feedback C, cannot rescue these cases. Any later tighter certificate must change the bound, retain signed self-feedback, use another rigorously justified metric, or prove a narrower invariant state set. That note is a deduction about the formula and these stored rational witnesses; it is not a retuned experiment and does not overwrite the negative result.
