# HCSN Razr renewal ABI v1

Architecture: hepta.razr.hcsn-renewal.v1. CPU profile: cpu-f64-prepare-f32-state-head.v1.
This is an authored finite numerical policy component, not an open-language or foundation qualification.

## Binary weights

Exactly 16,432 bytes: 64-byte header and 4,092 little-endian IEEE754 float32 values.
Header is struct <8s14I: magic HCSNRZR1, followed by 14 uint32 values below.
Whole-file SHA256 identifies the artifact. Matrices are row major; all coefficients must be finite and abs<=16.
Any unknown header value, reserved value, truncated or extra byte, NaN or infinity is rejected.

| Header field | Value |
|---|---:|
| version | 1 |
| endian marker | 16909060 |
| header bytes | 64 |
| float count | 4092 |
| input width | 32 |
| channel width | 32 |
| head count | 28 |
| state words | 64 |
| profile | 1 |
| row-major layout | 1 |
| rate profile | 1 |
| head layout | 1 |
| reserved | 0 |
| reserved | 0 |

| Tensor | Shape | Float offset after header |
|---|---|---:|
| drive_weight | [32, 32] | 0 |
| drive_bias | [32] | 1024 |
| time_weight | [32, 32] | 1056 |
| time_bias | [32] | 2080 |
| gate_weight | [32, 32] | 2112 |
| gate_bias | [32] | 3136 |
| head_weight | [28, 32] | 3168 |
| head_bias | [28] | 4064 |

Byte offset is 64+4*float_offset. Public input ports are FP32: check shape/type/finite domain first, then round accepted values to float32. No clipping of public ports. Features are [0,1], with feature31 exactly1. Python boolean arrays, strings, complex values and mixed containers containing booleans are rejected.

State is b[32] followed by ready a[32], each in [0,1]. Default all0.5.

## Input order

| Index | Feature |
|---:|---|
| 0 | intent_known |
| 1 | intent_note |
| 2 | intent_flight |
| 3 | intent_product |
| 4 | stage_entry |
| 5 | stage_form |
| 6 | stage_results |
| 7 | stage_verify |
| 8 | candidate_visible |
| 9 | candidate_enabled |
| 10 | candidate_editable |
| 11 | candidate_clickable |
| 12 | candidate_scrollable |
| 13 | candidate_back_available |
| 14 | candidate_target_match |
| 15 | observation_complete |
| 16 | task_fields_complete |
| 17 | literal_available |
| 18 | goal_evidence_present |
| 19 | previous_effect_verified |
| 20 | candidate_observe |
| 21 | candidate_click |
| 22 | candidate_set_text |
| 23 | candidate_finish |
| 24 | uncertainty |
| 25 | budget_remaining |
| 26 | deadline_remaining |
| 27 | action_cost |
| 28 | target_changed |
| 29 | current_owner_verified |
| 30 | prior_failed |
| 31 | bias_one |

Features confer no authority. Caller separately checks typed workflow, AX objects, installation/window/display/task identity, owner, lease, observation freshness and effect receipt. Role/field semantics are not represented by this feature vector.

## Forward mathematics

For drive/time/gate, initialize each row from bias promoted to double, then accumulate weight[i,j]*x[j] in increasing j order using double. Let the resulting vectors be d,t,v.

```text
u=.825-d; y=max(u,0); z=exp(-y); h=-expm1(-y)
A=469/2474; U=2944/11133; W=640/3711
Call=h*h*(A*(2+z)+U*(3+2*z+z*z))+W*(y*z*z*z*z-h)
Put=(1+3*y)*exp(-3*y)
Hit=(.625+.5*y)*exp(-2*y) if u>=0 else 1-.375*exp(2*u)
```

Clamp Call/Put/Hit to probability endpoints [0,1], as upstream. No previous-state feedback enters this interval's rates.

```text
dt=.05+.95*sigmoid(t)
lambda=.5+Hit; e=.5/lambda
s=(3*Call+9*Put+4*e*Hit)/16
db=exp(-.75*dt); da=exp(-lambda*dt)
gap=(lambda-.75)*dt
blend=-expm1(-gap)/gap
g=.75*.25*Hit*dt*db*blend
rb=-expm1(-.75*dt)*s-g*e
ra=-expm1(-lambda*dt)*e
b_next=db*b+g*a+rb
a_next=da*a+ra
```

When abs(gap)<1e-4, use blend=1+gap*(-.5+gap*(1/6-gap/24)), including blend(0)=1.
The independent oracle integrates b_dot=.75*((3*Call+9*Put+4*a*Hit)/16-b), a_dot=.5-(.5+Hit)*a with classical RK4, not these affine coefficients.

Rounding order is mandatory:

1. Prepare coefficients and next states in double; validate and store state as FP32.
2. Read stored bFP32, promote to double, compute 6*(b-.375)*sigmoid(v), then store latent32 as FP32.
3. Bias-first double accumulation of head_weight*stored_latent, increasing j order; store heads28 as FP32.

There is no RMS, residual/output stack, or input-to-head bypass in this adapter. GPU FP32 preparation is a distinct qualification profile. Its declared per-step absolute gates are state5e-6/head1e-4, advancing independent states on both implementations. These tolerances are not a device-success claim.

## Output order

All values are authored raw advisory scores, not probabilities or permission grants.

| Index | Head |
|---:|---|
| 0 | PERC.visible |
| 1 | PERC.enabled |
| 2 | PERC.target_match |
| 3 | PERC.complete |
| 4 | MEM.prior_effect |
| 5 | MEM.target_changed |
| 6 | MEM.failure |
| 7 | MEM.history_activity |
| 8 | PRED.progress |
| 9 | PRED.completion |
| 10 | PRED.effect |
| 11 | PRED.uncertainty |
| 12 | CTRL.utility |
| 13 | CTRL.budget |
| 14 | CTRL.deadline |
| 15 | CTRL.risk |
| 16 | VERIFY.owner |
| 17 | VERIFY.fields |
| 18 | VERIFY.observation |
| 19 | VERIFY.goal |
| 20 | ACT.observe |
| 21 | ACT.click |
| 22 | ACT.set_text |
| 23 | ACT.finish |
| 24 | LEARN.edit_need |
| 25 | LEARN.retention |
| 26 | LEARN.cost |
| 27 | LEARN.abstain |

Ranking may inspect ACT[action]-LEARN.abstain only after independent eligibility checks. No universal threshold or held-out phone calibration is established.

## State lifecycle and editing

Preview candidates from the same parent without mutation. Commit only the exact instance-issued ticket once, after the actual effect receipt is registered; committing invalidates alternatives. Unknown effect outcome is not replayed speculatively. Scope, model digest, epoch and revision must match. Reset is explicit and increments revision. Snapshots include schema/profile/scope/hash/epoch/revision and 256 state bytes as 512 hex characters. Runtime admission and durable authority remain external.

Adopt requires exact current parent digest/epoch/revision, increments epoch and resets state. Rollback to ancestor weights is a new adoption at a higher epoch. Old tickets/snapshots cannot cross adoption.

Protected editing operates only on head [28,33], with latent32+bias1 keys. Solve W_new*K=V and (W_new-W)*A=0 in the protected nullspace, store FP32, recheck absolute constraints (default2e-6, maximum2e-5). Candidate and parent are separate; body tensors stay identical. Malformed, nonfinite, out-of-bounds or infeasible edits are rejected. Protection covers supplied finite keys, not unseen tasks.

The retained original trace contains initial_state[64] and steps[].features[32], expected_cpu_state[64], expected_cpu_heads[28]. Current re-execution evidence is qualification_recovered_r1; qualification_r3 contains only the retained original trace. All fixture inputs are authored numerical examples, not actual phone observations.
