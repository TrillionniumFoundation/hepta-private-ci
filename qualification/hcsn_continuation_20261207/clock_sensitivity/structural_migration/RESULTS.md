# Restricted structural migration: original results and recovered evidence

The implemented 8→9→8 population migration preserves the observed dynamics,
fixed readout, stored eligibility and protected slow owner under its declared
tied-coordinate assumptions. It establishes a migration mechanism. It does not
establish useful additional capacity, a task improvement, a better stem cell,
or recursive self-improvement. HCSN remains **research/HOLD**.

This report was sealed on 2026-12-08 after recovery of the original ROG artifacts.
Recovery executed no model steps, kernels or fits. The original successful source
is `b1a2c5bca3ebd832c37723db110bde41880cde48`; the restored Git baseline is
`a3a815667c206f30037da16428f2eb8fa4db3adb`. They are different source epochs.
The new recovery commit must not be represented as the historical execution.

## Original execution and accounting

The experiment used eight already exposed contexts: HCSN and ordinary linear,
seeds 860201/860203, and dt 0.025/0.0125. It used the first four existing TRAIN
examples from the complete cold capsule; it added no fresh evaluation population.
The numerical populations being split are distinct from the project's seven
functional Cell roles.

| Original stage | State steps | Kernel attempts / completed | Result |
| --- | ---: | ---: | --- |
| N=8 control, t=1 to 1.4/2 | 480 | 1,440 / 1,440 | Archived continuation reproduced byte for byte |
| N=9 split, t=1 to 1.4 | 192 | 576 / 576 | Folded states, outputs and eligibility passed |
| Merged N=8, t=1.4 to 2 | 288 | 864 / 864 | States, outputs and eligibility passed |
| Original nine rejection workers | 0 | 0 / 0 | All rejected before continuation |
| Additional same-clock coordinate rejection | 0 | 0 / 0 | Rejected specifically on coordinates |
| Total numerical work | **960** | **2,880 / 2,880** | **0 fits; 0 new scientific N** |

The main successful durable job is `1a251bc7e90-e37d-19356`. Its launcher recorded
2.8305041159910616 s; the inner run recorded 2.7373045459971763 s. These overlap,
so they must not be added. Split mapping and diagnostics took 0.007809003989677876 s;
merge mapping took 0.002723886980675161 s. These are included in the run. The
separate coordinate-boundary job `1a251be97fa-e37d-19362` took 0.07598940600291826 s.
The archived per-worker records retain kernel, restore, packing, process and wall
times. There are three positive and ten rejected fresh worker PIDs in total.

The initial attempt was a genuine failure, not a numerical pass. Source
`c46dabdf820e58bc9fe9f94deb07412f2b5be080`, job `1a251bbcc44-e37d-19351`, exited 1
after 0.11393389900331385 s with
`ImportError: cannot import name 'variant' from 'faults'`. The frozen codec had
placed the old cold-dynamics directory ahead of the new module on `sys.path`.
Execution stopped during imports, before `run`, model loading, migration or any
step. The repaired source uses the unambiguous module name `migration_faults`.
Original stdout, stderr, SOURCE and EXECUTION are preserved under
`evidence_20261208/initial/`; the first failure is not overwritten.

## What the math and measurements establish

`DERIVATION.md` proves the real-arithmetic commuting relation for the actual
discrete map. Let E duplicate population 0 and C average its children, CE=I.
The mapped parameters are U′=EU, b′=Eb and R′=ER(C⊗I3). Incoming rows and local
geometry stay tied. With common drive, HCSN active transitions, absorbing events,
reset release, refractory-age shifts and half/full polynomial combinations are
linear in full state. Positivity tests only reject: there is no clipping or
normalization. Thus CΦ′(q,x)=Φ(Cq,x), including recomputation of the common
midpoint drive. The affine ordinary-linear map has the same property. The
ordinary-tanh self-state nonlinearity generally fails this averaging relation
and is deliberately outside this experiment.

The children are not merely identical copies. The split adds/subtracts
δ=(p[12]p[13]/8)(e12−e13), preserving each probability mass and nonnegativity in
real arithmetic. Both stored eligibility directions are transported by the
Jacobian of this state-dependent split. Blind duplication would omit its
derivative. The transformed readout and normalizer preserve the original tied
function. The prior extension is positive definite and restricts to the
original quadratic form. These claims concern the existing tied subspace;
optimizer moments and new independent trainable directions were not supplied.

All **448** state, eligibility, feature, fixed-head credit and output comparisons
passed the preregistered elementwise gate
`abs(a-b) <= 2e-12 + 2e-11*max(abs(a),abs(b))`. Their maximum absolute discrepancy
is **1.7217564179938805e-14**. Integer/bool fields, protected slow statistics,
memory parameters and memory outputs remained byte-identical. Readout scale
amplification is recorded separately in each comparison file.

The prior quadratic calculation has its own scale-aware gate and an absolute
discrepancy up to approximately **3.6646e-12**. It must not be hidden by describing
1.72e-14 as the maximum over all computations. Floating-point summation changed
with the number of columns; the exact commuting proof does not imply bitwise
equality after splitting. Fixed-drive Markov nonexpansion is not a proof of
contraction of the full feedback system.

Actual array/state storage grows by 9/8 for population-sized state. The recurrent
matrix grows from 192 to 243 scalars and head storage from 104 to 116. Free
feedback coordinates remain two and tied head coefficients remain 104. The
single-run split/control kernel-time ratios were 1.0253373 for HCSN and
1.0281355 for ordinary linear. They describe overhead in this run; there are no
speed confidence intervals or speed-gain claims.

## Coordinate qualification is a separate boundary

Missing matched state, untied input, untied feedback basis, untied readout,
inconsistent clone scales, halved HCSN clone mass and changed common geometry
were rejected with internally rehashed artifact files. Therefore file hashes
alone do not explain their rejection. The archived original old-split-anchor
test on the merged artifact rejected on clock, since its anchor still named
t=1. It did **not** isolate coordinate qualification.

The necessary extra test instead used the split t=1.4 anchor against the merged
t=1.4 artifact. Both clock component digests were exactly
`4f30d52c91e2eb8f0052679b1a827bdfbef4d90f0d51a4d7bbd1ae7b9beec70b`.
The worker rejected with `qualification_identity_changed:coordinates`, before
any step or kernel attempt. The full receipt and source are in
`evidence_20261208/coordinate_boundary/`. A valid digest demonstrates integrity
against a named external reference; it does not by itself prove that a reference
is the current authoritative owner state or confer deployment authority.

## Complete cold state and recovery provenance

The parent cold-dynamics commit is
`4ca44006982c45b0c716da1e898c8c5f9e9aaa3a`. Its capsule contains 408 named arrays
over twelve HCSN/tanh/ordinary contexts. The original completed cold continuation
compared 296 components byte for byte, including fast/reference state, two
eligibility directions, slow accumulators, learned recurrence, readouts, scales,
prior and clock. The initial cold output-read-whitelist failure and its actual
720-step/2,400-kernel cost remain failures in that experiment's records.
Neither those completed calculations nor the structural calculations were rerun
to replace missing workspace files.

| Original artifact | Bytes | SHA256 |
| --- | ---: | --- |
| `cold_dynamics_complete_v1.tar.gz` | 2,718,841 | `9ba674a71afddc185bb6e75305aff025e6d58f57d31e6b562c0d1a8c655ec715` |
| `structural_migration_complete_v1.tar.gz` | 4,748,815 | `b2d9955a949fd85dabc94d602bd7b80459dc0151c94cefffee2be0b69eabed26` |
| Additional original seven fault-array payloads | 2,553,062 | `cf11251737ac86ffc071ac300bc3ea32421a7108808c24867994995c1fef4e1e` |

Recovery pinned remote immutable versions on every 64 KiB read, verified every
chunk, then verified full sizes/SHA256 before safe extraction. The original
migration archive contained 79 of the 86 result-manifest payloads; seven fault
`arrays.npz` files were excluded while their manifests and rejection receipts
were included. Recovery copied those seven original files from their existing
ROG paths, verified each against the original result manifest, and preserved the
supplement separately. The resulting local recovery verifies **90/90 source pins
and 86/86 result files**. Cold source pins verify 78/78. `RECOVERY.json` records
exact remote paths, versions, local originals and the zero-compute recovery cost.

## Utility and architecture blockers remain explicit

The prior fresh two-dimensional state-learning confirmation did not meet any of
the four practical 10% HCSN self-improvement gates. Mean learned/base NMSE ratios
were 0.9992273, 0.9997251, 0.9991703 and 0.9996137. Ordinary linear passed its two
linear-family quality gates and failed its two nonlinear-family gates. HCSN
specific task advantage was not established. Those qualification fields are
carried inside every state capsule and were not promoted by migration integrity.
The earlier six-seed study still has **5 observed + 1 UNKNOWN**; its all-six gate
is unavailable, and the uncertain provider job has not been resubmitted.

Inspection of the restored `hepta-neuron` V1 implementation identifies a concrete
integration blocker. `CellOwnerSnapshotV1`, `CellEncodingRequestV1` and
`CellStateProposalV1` hold `SparseCheckpoint` directly; proposals also bind
`SparseTick`, and receipts bind Q24 model representations. The complete FP64
capsule cannot be represented by substituting a digest or compressing 408 arrays
into a fabricated Q24 vector. A versioned typed backend needs to preserve all
array bytes and expose typed consumable readouts while reusing exact owner
snapshot, writer/frontier, pending operation, immutable receipt and readback
semantics. The forthcoming adapter is a separately sealed source epoch. Its
mechanism tests cannot close current-source admission, agentd integration,
system-level net benefit, additional useful capacity, or recursive-improvement
blockers merely by passing continuation tests.
