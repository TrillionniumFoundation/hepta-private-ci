# Native confidence-gauge bridge: 4373-word extension contract

Status: DESIGN_ONLY. The previous four-arm corpus replay is complete, but it did not execute a five-head network. This contract specifies that missing stage and does not report it as already implemented.

## Model identity and immutable base

The authenticated base is the existing F64[4324] network. Its layout is w1[0..4080), b1[4080..4128), Q3 weights[4128..4272), old-B weights[4272..4320), and b2[4320..4324). The original checkpoint JSON and overlay both have independent complete hashes. The new artifact is a separate schema, hepta.fit53.confidence-gauge-overlay.v1, tensor network.gauge.f64 with shape [4373].

Construct a neutral extension deterministically: copy the original 4324 words without changing any bit; append old-B weights at [4324..4372) and old-B bias base[4323] at [4372]. Pin the original checkpoint hash, base overlay hash, expected neutral payload hash, explicit layout/version and control arithmetic profile. A handler must reconstruct the complete expected neutral bytes and required metadata from authenticated inputs and compare them; existence of a caller-supplied file is not authentication.

Reuse the existing policy value kernel rather than copying it. An internal authenticated enum can distinguish ordinary Network from ConfidenceGauge. The gauge node path consumes one base EncodedPrediction hidden/output result, calculates the appended B and common shift, then supplies ordinary before/after scores to the same coupled and independent Delta intersection. The existing four-head path and operation order stay unchanged. The enum is constructed only by native admission, never from caller scores or a boolean PASS.

The first implementation may receive a neutral artifact made by a deterministic external builder, then perform native authentication, edit, forward, validation and inverse. Such a route does not close native artifact creation. A native import/create operation needs its own file-owner creation and recovery contract; do not quietly expand patch permissions or call external creation native.

The proposed separate tool is weight_artifact_confidence_gauge_guard. The proposed semantic profile is hepta.joint-renewal.confidence-gauge.normalized-policy-delta-guard.v1. Register its effect owner, fence, inventory regression and frozen source projection before freezing an executable source version. Do not add optional geometry to the established four-head handler.

## Candidate edit and inverse

A candidate source may be the already sealed B-only checkpoint, but the handler verifies that every body/Q/physical word equals the authenticated base and extracts only its B49. Write that B49 only to the appended 49-word tail. The original 4324-word prefix remains immutable for every candidate.

Construct a patch for only those appended words whose bits actually change, at most 49, using the existing Standard path weight_artifact::apply_with_roots with no special admitted-network scope. Do not increase the generic 1024-word budget. Do not invoke the private typed4324 admission route for this extension. Old/new words, source hashes, destination identities and exact norm accounting are recorded.

A bias-only fixture changes one word, a neutral container changes zero words, and the archived B candidate may change up to 49. Report actual bitwise edit counts rather than calling every operation a 49-word edit.

The canonical inverse restores the appended old-B words, returning the 4373-word neutral container byte for byte. It does not convert the artifact back to the original 4324-word file format. Separately prove the original base file and every copied base word remained unchanged. Verify source identity and descriptor metadata around reads and publication using the existing owner path. Fresh destination collisions, source changes and unavailable recovery remain explicit failures.

## Canonical wire identity

The exact wire contract is now frozen in hepta-runtime source cbe85223bf23493341a116cf60dd6854a0cf8dcb, docs/weight-confidence-gauge.md. Use a compact JSON header with only __metadata__ and network.gauge.f64. The metadata has exactly six string entries: base_overlay_sha256, control_arithmetic_profile, layout_version, original_checkpoint_json, original_checkpoint_sha256 and schema. The control profile is hepta.confidence-gauge.f64-nearest-even.v1; layout is immutable-base4324-appended-belief49.v1; schema is hepta.fit53.confidence-gauge-overlay.v1. The exact original checkpoint string is embedded and independently bound by its UTF-8 SHA256.

The tensor descriptor has dtype=F64, shape=[4373], data_offsets=[0,34984]. Sort keys at every object level, serialize compact UTF-8 JSON, pad with ASCII spaces to an eight-byte multiple, prefix the u64LE header length and append34984 payload bytes. Reject extra keys, unexpected padding/extents and trailing bytes. Candidate provenance belongs to the patch receipt; the header stays immutable.

Use path/expected_sha256 for the neutral container and base_path/expected_base_sha256 for the original overlay. Original/candidate checkpoint strings, public schedules, norm, declared cost and compiled implementation identities are explicit authenticated inputs. This replaces the earlier proposed five-field metadata spelling; do not mix the two formats.

The production MCP response remains within its existing one-MiB bound. A qualification-only Rust exporter takes the same admitted core and writes bounded audit output outside MCP. Its single-world audit exposes semantic State fields and native serde key bytes/SHA, hidden49, base-head4, new B rawlogit, baseline/candidate6 scores, Cold/Cnew/d, old/new belief, legal mask, actions and call indicators emitted only afteractual native calls return. Join archived states by semantic fields and F64 bits; do not assume Python JSON bytes equal serde output. The exporter is source/binary bound separately and never takes caller hidden/scores/PASS.

## One body, five heads, fixed arithmetic

The native encoder calculates the physical input and body hidden vector once. It evaluates the three old Q heads, the old reference B head and the appended new B head with the same dot/sigmoid operation order and arithmetic profile as the base. The caller cannot supply a graph, features, score vector or PASS decision.

From the actual finite terminal pairs, verify numerical antisymmetry and compute Cold=max(old4,old5), Cnew=max(new4,new5). Then execute exactly two binary64 stages: d=RN(Cnew-Cold); each of STOP, WAIT, READ and REPAIR receives RN(old_score+d). Replace terminal4/5 by the actual appended B pair. Retain the original legal-action mask and strict > first-index selection.

For a neutral extension the two B results are bit-identical, so d=+0 under the bound arithmetic environment. Every finite score has the same numeric value; adding +0 may convert a Q word -0 to +0. Thus neutral action/value equality is a general semantic statement under the stated primitives, but all-score word equality is a separate check that may fail only on signed zero. Report both, not one in place of the other.

For a nonneutral tail, two rounds of F64 arithmetic can merge or reverse close comparisons. The real-arithmetic translation theorem does not certify the actual implementation. Its selected actions and complete policy values must be checked.

## Required evidence before any use

First compare actual four-head base and actual five-head neutral forwards on all original 128 worlds and 59256 states. Pin source, compiler, binary, all inputs and the arithmetic environment. Check original body and old-head word equality, new neutral B equality, action equality and exact value equality, and count signed-zero differences separately.

Then run the actual fixed all-correct B49 tail candidate on that same disclosed corpus. Compare every new B word and transformed score/action to the already frozen GAUGE_F64 replay. Recompute complete raw graph values and normalized-model interval policy differences using the selected native actions. No caller-supplied expected PASS enters the gate. Exact, actual-native and archived-reference results remain separately labeled.

Add small isolated arithmetic controls for old STOP, Cold=0, Cnew=0, first-index terminal ties, signed-zero Q, finite cancellation near a tie and nonfinite rejection. Such synthetic controls test implementation boundaries and are not extra scientific worlds or quality evidence. The already recorded corpus has no zero-confidence or old-STOP instance, so it cannot cover these boundaries alone.

The neutral tail has zero changed words. Permit neutral Plan/reader comparison, or run it through the authenticated core reader; Roundtrip keeps its empty-patch rejection. Never create a same-bit patch to label this a 49-word edit. Evaluate the 128-world cohort in one candidate/inverse roundtrip so it creates two artifacts rather than two per world and stays within the existing owner MAX_ARTIFACTS=128. IID64 has zero mean gain and should return no-strict-gain while still reporting all-state noninferiority; OOD64 or pooled128 can satisfy the strict aggregate gain gate. Zero-support transitions are not added.

For a controlled positive and negative implementation fixture, use the predeclared B-bias sign flip from +0.1 to -0.1, paired with opposite endpoint beliefs. Compute the actual terminal words, both confidences and d; sigmoid rounding is not assumed to be bitwise odd-symmetric, so d=0 is not prespecified. Qualify the whole graphs rather than merely the terminal sign. Do not assume the previously bad B-only example remains negative after gauge; the gauge may repair its stopping drift. These are synthetic implementation fixtures, not extra scientific evidence.

Exercise fresh candidate publication and canonical inverse; reject an attempted base-word mutation, a candidate with changed non-B words, stale source identities and destination collisions. A negative full-policy example must be refused by the complete value gate. Any post-write failure must preserve its recovery receipt; do not claim crash compensation or transactional adoption without separately testing that owner contract.

## NDU and scope

The normalized guard evaluates full coupled Delta, not a blanket rule rejecting all negative one-step advantages. It can assess future compensation. Require every state noninferior, no unresolved interval and a positive aggregate gain under the declared edit cost. Cost zero is only gross model-law improvement.

Measure the extra head and confidence transform with the real body/head implementation and separately record validation/serialization/inverse overhead. Independently calibrated amortized inference/edit cost remains a blocker until measured and incorporated; the previous 0.049-second kernel replay is not five-head online cost.

Keep all-state gross noninferiority, pooled net gain and all-state net noninferiority as distinct gates. For this disclosed corpus the gauge preserves every nonterminal action and changes only terminal direction, hence it has the same stopping times as KEEP. Let c_call(s) be the indicator or count of added-head evaluations at the actual native online call boundary. It must come from the implementation/trace: an already absorbing state may require no new forward, while a state at which the network chooses a terminal action may require one. Define N(s)=c_call(s) for a terminal action and N(s)=c_call(s)+sum p_e N(child_e) for continuation. If each counted evaluation incurs positive extra utility cost kappa, Delta_net(s)=Delta_gross(s)-kappa*N(s), before any additional edit/validation cost allocation. In the normalized probability model N is an expected evaluation count; under the raw non-normalized graph it is only a weighted occupation sum. Validation-time enumeration calls and online decision calls are separate counters.

The 64 IID root gross differences are exactly zero. For every such root where the adopted gauge actually performs at least one added-head evaluation (N>0), every positive kappa makes its net difference negative. A positive pooled net mean cannot establish all-state net noninferiority. The minimum ratio Delta_gross(s)/N(s), over states with N>0, is zero whenever a gross-tie evaluated state exists; never divide by N=0. The pooled break-even constant is mean(Delta_gross(root))/mean(N(root)); it can be derived from the old graph and actual actions without a new model forward. It is measured in utility per decision. Turning seconds into utility requires an independently declared utility/time coefficient.

For a future candidate that changes timing, the extra-head cost alone is insufficient: include the difference in common body/base-head call counts as well as the new-head calls. Timing invariance must be verified, not assumed from the real-arithmetic translation theorem.

The extension uses 4373 words and a different profile. A successful result cannot be described as a pure edit within the original 4324-word architecture. It is a minimal explicit control extension that makes an already evaluated safe finite-domain policy executable. It is not market calibration, fresh holdout success or proof that First-Passage/Reset, pricing channels and every HCSN cell are globally repaired.
