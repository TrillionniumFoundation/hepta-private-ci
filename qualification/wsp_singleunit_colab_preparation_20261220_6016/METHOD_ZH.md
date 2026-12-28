# Frozen read-only X85 and single-hidden-unit diagnostics

Scientific key: wsp601614-singleunit-necessary-colab-20261220-v1

## Scope and identity

Consume all 2288 saved rows in their original order: 1387 design161 followed by 901 fresh128. Inputs bind X85, original LP H49/Q6/masks/labels/identities, actual BP4 F32 checkpoint, and current saved H48/Z48 plus its real readback result/profile. Never overwrite original LP H or change any label, checkpoint, state, or runtime.

The 21 rows are [703,1390,1469,1672,1679,1698,1739,1780,1819,1820,2065,2116,2117,2176,2203,2242,2253,2260,2263,2277,2283]. They are checked against first-argmax of the old saved Q6 among legal actions. Old Q is not current-H actual head output. Screening retains all legal actions; fixed labels are metadata, not an inferred NDU allowed-action set.

## Descriptive statistics and exact aliases

Report scale/zero/raw-F64-word summaries for all 85 feature columns. Floating mean/RMS are descriptive, not certificates. Summarize original and current hidden values by all/design/fresh domains and 48 units, including named binary64 saturation thresholds. Summarize saved Z without recomputing tanh or derivatives.

Group only byte-identical complete 680-byte X85 rows. Fixed winner a requires score(a)>score(b) if legal b<a, and >= otherwise, following first-argmax. A directed comparison cycle necessarily includes a strict descending-index edge and excludes these fixed labels for one shared deterministic score vector. It does not exclude other NDU actions or all policies.

## Necessary single-unit relaxation

Use exact rational values of saved current F64 H and stored F32 W2/b2. Form four exact affine outputs per target (84 total). Hold the other 47 saved hidden values fixed and let the examined unit take independent t in closed [-1,1] per state.

Continuation score c is alpha_c+beta_c*t. Belief logit is gamma+delta*t. Ideal terminal scores are -T(z),+T(z), where T(z)=tanh(z/2); STOP=0. Global |z| is bounded by |b_B|+sum|w_Bj|=8165863721/1073741824<64<700. No ideal clipping occurs.

For each z interval endpoint, the reviewed rigorous_tanh helper encloses T using integer outward rounding, internal128/output96 bits, degree32 Taylor terms with strict tail, and positive interval squaring. |z|<8 requires at most six squarings. No float transcendental function is called.

Continuation/STOP difference upper bound is exactly alpha_a-alpha_b+|beta_a-beta_b|. Terminal-to-terminal differences use -2*T_lo or 2*T_hi; mixed differences use U_a-L_b. A strict comparison is excluded if its upper<=0, and a weak comparison if upper<0. Every legal action and exclusion witness is retained; no unit, action, policy, or weights are selected.

Fixed work: 48*21=1008 unit/target pairs, exactly2016 rigorous endpoint calls, at most30240 ordered action-pair bounds. No grid, search, solver, gradient, or parameter update. Independent per-state t ignores shared86D first-layer edit coupling and all parameter-radius constraints. Not excluded is not feasible.

## Floating-point boundary

All exclusions concern the ideal real head on the current saved H surrogate. The actual NumPy/BLAS/exp/sigmoid/tanh rounding contract is NOT certified. A dot-product gamma100 bound does not imply an exp error bound. Do not promote ideal exclusions to actual Actor impossibility.

Current saved H matches fresh rows bitwise and differs on design by at most3/2^53. Dec17 original FIXED_HIDDEN49 selected by global_state is bitwise current H; later LP H traces to desktop migration. The old LP remains unchanged. No actual current head/terminal has been computed. A saved-H+BP4 head-only readback would need a separately frozen and reviewed execution; this diagnostic does not perform it.

## Ordinary v14 Colab inputs and process limits

Root alone submits and collects through normal --colab-private-inputs-v1. Fifteen flat inputs: 11 data files (4562623 bytes) plus worker/helper/METHOD/protocol. Each<=4MiB, total<8MiB. Source/method/data pins are checked before and after use; protocol SHA is the sole worker argument. No self-referential protocol hash.

Before scientific import, v14 imposes wall60s, CPU soft45/hard46s, AS1GiB, FSIZE4MiB, NOFILE64, one affinity CPU, nice15. These are process limits, NOT cgroup or aggregate limits. Worker verifies them and never changes limits. Python stdlib/Fraction only; record runtime identity without requiring old NumPy/BLAS.

Math checkpoints enforce CPU39s/wall49s. Allocation target is CPU<=40s including small final metadata, with external limits as independent hard stops. Checkpoints do not prove worst-case execution time. No performance dry run occurred. Fixed operation counts plus hard limits are the resource contract; an unknown/failed run is never retried or moved to local science.

Scale work is85 columns; hidden summaries are288 domain/source/unit combinations plus corresponding saved-Z summaries. Alias work visits2288 rows. Normal cwd outputs: claim, feature, hidden, alias, gzip screen, result (at most6 files); each output<=4MiB and worker-accounted total<=8MiB. Gzip is ordinary result storage, not splitting to bypass a contract. Failure retains completed outputs and true counters.

## Zero model extension and resource-history correction

Actual H/head/Actor/represent/DP/backward/optimizer/new world/new label/parameter candidate/parameter search/policy selection are all zero. The2016 rational endpoint calculations are NEW mathematical computation and must be counted. The2288 saved-score argmax checks only bind scope.

The completed H local decision cited recovered v13 inline limits. Current v14 has the ordinary private-input route and can carry full data. Do not claim Colab unavailable or no private inputs. Do not rerun H to correct this route history. Current remote preparation is create-only storage/static review with zero scientific execution. Data remain in immutable Library archives until ordinary transfer is available; source preparation is not successful cloud execution.
