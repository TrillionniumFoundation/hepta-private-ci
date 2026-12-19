# Three-view actual proposal records — version 2

## Scope and identities
This update reads all 32 complete proposal/decision originals from index 7093938fc2ad0f55a92b08121f480d72eeeb919b. Each bytes/SHA256/Git identity was checked independently, each path was compared with actual manifest f26844f45d3bb71e25e04693b90642c4b47cf8ca, and each complete decision equals its corresponding round in actual verification dfdbfe174cc44b538fa16e047dca0415e67734e9.
The earlier primary-only report a07c4036d8d4a97eff0a0f742da53841b7af20b1 and DELIVERY 9b83102c096a91af091801199186dfb02e45da10 remain historical. Their unknown detailed rejection reasons are now resolved by actual originals; the original training, source and reported results are unchanged.
The pure JSON/byte extractor performed 1,798 checks. It did not import a model, execute candidate Python, re-score any tree, infer an unreported checkpoint, or call H.

## What the actual rows establish
All 16 repairs completed the fixed 64 sweeps and were rejected with the exact reason "actual F32 legal margin or decoded target mismatch".
Every proposal records all_parameters_in_box=true, radius_passed_exact_f32=true, ball_rescales=0, and 24 before plus 24 after views.
There are 384 before views and 384 after views. No before view matches its target. In every proposal, only views 21, 22 and 23 match after repair and pass the exact F32 gamma threshold; those are the three innovations (0,-1,+1) of the final train packet P22_105.
Every one of the 384 after payloads is the exact UTF-8 byte string "open fridge", hex 6f70656e20667269646765, SHA256 0738c915ad185936b954ba3b13ebc5a6ffcc6f5ea40e3c868d7e4133137f4d44.
Thus 48 after views match and 336 do not. This concerns the discarded trial, not the retained checkpoints or all counterfactual paths.
The 21 nonmatching views of each trial have a negative saved minimum legal target margin; the three matching views exceed gamma=1/256. The combined rejection is therefore supported by both wrong target bytes and negative target margins for the seven other packets, rather than only a tiny positive margin below gamma.

## Concrete joint_gated round 01
Original proposal: 98140fd9982e0a8be2658f9455e50b796772a026, 19,754 bytes.
Initial full checkpoint SHA256: d82b85c59d506f2f0005e37623a6cafdbea65ffe3b343338f58f3d9465c9a348.
Saved proposed full checkpoint SHA256: 6a22126c0686f6b472b5603f5ddbc48e205543660bba6a208d3d491ae1cccd41.
Because this repair was rejected and returned the unchanged soft candidate, that saved proposed checkpoint contains the soft candidate. The generic field soft_checkpoint_saved=false means the implementation did not create a separate soft checkpoint; it does not negate this specific fallback identity.
Soft combined text-parameter SHA256: d808c92d2592df215d3b76a03364521cfda808eae39596e9d0a5280361dcb37c.
Discarded trial combined text-parameter SHA256: 0dcb7b73ee3863b4b365ab05c7b223110c0689965affc03309802a49880d4c6f.
The trial words were not saved. A future one-shot reconstruction must match this full combined-text hash and the 24 original after-head hashes/bytes before it can be identified with this historical trial.
Its before minimum-margin range is approximately [-0.5117479199543595,-0.5007314021786442]; after it is approximately [-0.009583719074726105,0.007728308439254761].
The original exact integer units of 2^-149 are retained in the extraction. These decimal values only aid interpretation.
The reported F64 generated edit norm is about 2.0915747080623173, while the exact recorded F32 squared norm passes R=8. Neither the recorded ball projection nor the final radius gate caused this rejection.
The solver visited 23,616 groups and 4,225,728 competitor scores, made 17,723 halfspace updates, and completed all 64 sweeps. Its measured solver CPU/wall were about 3.875599 / 3.890657 seconds. These actual times do not promise identical timing on a diagnostic rerun.

## All arms and rounds
All four joint_gated rounds have identical soft/trial parameter hashes and before/after probe rows, apart from timing fields.
The static_gated rounds use the same soft and trial text-parameter hashes as joint_gated in this run. This is a head-scope identity, not a claim that all full model states are identical.
The four factorized_gated rounds repeat their own same soft/trial hashes. Their reported generated edit norm is about 2.091589986669252.
joint_ungated round 01 agrees with joint_gated round 01; its later soft/trial hashes change as the ungated control commits each soft proposal, yet all 24 discarded-trial payloads still equal "open fridge".
Across all 16 proposals, recorded after minimum margins range from approximately -0.009583733975887299 to 0.007728360593318939.
The actual decisions remain 16 CE passes, 16 content-gate failures, 12 gated HOLDs, and 4 ungated commits. This update does not alter those decisions or imply that the discarded trial would pass CE or the other three modality gates.

## What is and is not known per position
The saved solver_slots contain position, active-view count, groups visited, update count, and maximum_projected_deficit_f64_bits.
Source 51e8c4b80df465cacc44ff2edecbdcd6e32762f7 updates that maximum at each visited group before its halfspace update. It is a maximum over the trajectory, not the residual after the final sweep.
The 25 active-view counts in round 01 are:
24,24,24,24,24,24,24,24,24,24,21,18,15,15,9,6,6,6,6,6,6,6,3,3,3.
All are visited exactly 64 times per active view. Position 24 has zero updates in this case; that alone does not certify other positions.
The after records save only each view's minimum across its target prefix, not the position/rival attaining it. They do not save full features, F64 trial weights, F32 trial weights, or logits. We cannot locate a final offending position, measure a condition number, or attribute the failure to parameter casting from these originals alone.

## Source-supported hypothesis and next bounded diagnostic
The fixed visit order is position, packet, then innovation (0,-1,+1); P22_105 is last among the eight packets. Each group updates only the target and current largest-rival rows, then the code proceeds to later groups and sweeps.
That order plus the observed single last-target output is consistent with later updates damaging earlier constraints. It is a hypothesis, not proof that changing order, whitening, more sweeps, or a larger radius would solve the constraints.
The present records do not establish infeasibility of the margin inequalities, optimality of the projection iterate, or that F32 rounding is the cause.
The next candidate should load only the original initial and round-01 soft checkpoints, use the fixed eight train packets, and reconstruct the discarded trial once under the unchanged 64-sweep/4-CPU-second/8-wall-second generator.
It must export actual F32 feature matrices and the full first-25-slot old/soft/reconstructed-trial words, plus generated F64 words and paired F64-before-cast / F64-after-cast / actual F32 logits.
Rank/condition diagnostics and per-position legal target margins can then distinguish finite F64 geometry from parameter and arithmetic rounding. Reconstruction timing or hash failure must remain a failed or unmatched diagnostic; no automatic retry, training round, eval selection, encoder forward, gate relaxation, or update of the old result is authorized by this report.
