# Independent review of the T6 observation / interval interface

This review covers the supplied immutable interval module and the experiment's data/control interfaces. It is a source and mathematical review, not a scientific experiment or production authorization.

## Frozen mathematical source

`interval_credit.py` remains byte-identical to the qualified source: SHA-256 `61bf13084006a9ed57968b5d7ff221101e329dce8ae4456159b24f7cf4a8b66e`. Its source commit is `8074d0fc9b659b0a64096e5bc29493cde674f388`; its qualification result is at `3e60315015b8b28614e95f4b5a8fe803ab1e9627`. The earlier 23,409 multiplication, 1,125 complementary-mixture, 306 exact model/path and 918 dual-value/gradient checks are existing results; they were not rerun for this handoff.

The independent review checked the following chain:

1. Dyadic addition/subtraction, all four multiplication endpoints and rational scaling round lower endpoints down and upper endpoints up. Mixture endpoints retain the relationship between p and 1-p.
2. With reward in [-1/4,1/4], beta=3/5 and |gamma|<=3/20, the value domain [-1,1] is invariant. The continuation map is increasing because its derivative is at least3/10. The intersection with this invariant domain preserves every admissible value.
3. The recursive sensitivity includes both the local derivative of expected reward and continuation, and the propagated term k*P_pi*G. Stationary parameters shared across all10 stages are differentiated throughout the recursion. This is not a local-only or broadcast scalar credit rule.
4. The smallest coordinate rectangle containing the actual integer endpoints contains their entire segment. The sum of the correct signed derivative endpoints times the actual coordinate deltas, divided by S², bounds the integrated finite-step gain. The guard is applied after both genuine native deltas, not to an ideal unexecuted direction.
5. There are11 observed Bernoulli sequences per environment:4 transitions,4 rewards,2 conditional terminal observations and1 initial-state observation. Under the stationary, conditionally fresh sampling model, each sequence's fixed visit-prefix has the Hoeffding tail bound. A union over24*11 sequences and at most327680 visit-prefix lengths admits random visits and later adaptive selection. No cross-sequence independence is required for the union bound. The existing exact positive-series qualification establishes exp(22)>2*24*11*327680/(1/20).

The fixed-PRNG experiment's observed truth coverage is a diagnostic for these simulated records. It is not a certificate of real-world data provenance or a demonstration that stationarity/freshness holds outside the stated simulator.

## Interfaces and scope

The existing `observed_model.py` and its structural-check sources are unchanged. Its count consistency API is designed for records produced by `Counts`/trajectory replay; it does not grant provenance or owner authority to arbitrary external dictionaries. T6 additionally validates the complete frozen confidence/configuration fields using canonical JSON equality, which rejects bool/int and float/int substitutions that ordinary Python value equality would equate.

The observed fit signature receives point model, confidence box and exact gamma plus run/control/transport data. The runner passes the count-derived objects only. The oracle entry explicitly receives the true point model. Both entries are in the same source/operator domain; this is an auditable information flow, not a security sandbox or independent custody arrangement.

The reused T5 native wrapper, journal, numerical oracle/image, optimizer-control helpers and NDU model remain unchanged, with identities in REUSED_SOURCE_IDENTITIES.json. T6 selects one read-only mapping containing the fixed eta and scalar bounds, creates one native instance, and records each proposal's source identities and native sequence numbers before calling it. Each candidate, including later rejections, consumes two native operations.

Negative scientific outcomes do not trigger replacement seeds, deleted families or altered thresholds. Coverage failure and empirical no-benefit/false-acceptance diagnostics are retained outcomes. A malformed contract, numerical mismatch, clipped/projected step, partial fit or incomplete native journal is an execution failure and retains its partial artifacts.

A second agent independently read the unchanged observation/interval modules and the actual endpoint/native ordering and found no blocking mathematical or connection defect within this finite experiment. Its review emphasized the same conditional-freshness and non-production provenance limits.
