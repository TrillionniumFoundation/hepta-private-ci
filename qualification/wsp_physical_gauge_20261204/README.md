# Diagnose physical scale ambiguity and Reset-law mismatch in actual fit53

The recovered training-final checkpoint contains a nearly correct normalized
diffusion coefficient but substantially different reset locations, reset width
and recovery rate from the fixed synthetic benchmark. A correct finite CTMC
exponential therefore does not imply that the learned process is the benchmark
process, or that a first-hit objective matches the deadline endpoint objective.

This archive contains a mathematical separation, one frozen numerical
diagnosis and an independently implemented numerical audit. There is no neural
forward, fitted coefficient, new candidate, new random draw or deployment.

## Identities and scope

- Actual training-final model JSON: 384,440 bytes,
  SHA-256 `608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937`.
- Fixed independent benchmark-reference packet: 435,016 bytes,
  SHA-256 `776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7`.
- The historical derived d64 model differs in its three Q heads; its physical
  parameters, generators and tables equal this training-final model. This
  diagnosis is not affected by renaming the old Q-head baseline.
- Original kernel/law source: private-ci commit
  `36e9ddd099e09688593bccf2c32d1dfabc39ac99`,
  `tools/hcsn/digital_joint_20261102/`.

The reference is a finite 31-active-state plus two-refractory-state synthetic
CTMC, not a measured market law or an exact continuum Brownian model. The
reference packet's decoder is TRAIN calibrated; this experiment compares
physical dynamics and does not resolve decoder uncertainty.

## Exact-real structure

Simultaneously scaling boundary, diffusion, drift bias/gain, both reset means
and reset width by a positive c, with recovery rate unchanged, leaves the
generator and normalized features invariant. The source's sigmoid/tanh raw
parameterization has an explicit local lift of this curve. Consequently the
eight raw physical numbers have a non-identifiable direction when only this
normalized generator is observed. Seven sufficient invariant coordinates are
diffusion/boundary, gain/boundary, drift-bias/boundary, the two reset means divided
by boundary, reset-width/boundary and recovery rate. This proves rank at most
seven, not complete identifiability of the remaining coordinates from signs.

For an active initial state, the first boundary-hit time and direction depend
only on the killed active block and its two exit vectors. Reset locations,
reset width and recovery rate do not enter that first-event law. They do affect
returns, repeated boundary events and endpoint signs. Sensor REPAIR and policy
CALL/PUT are distinct from these two physical refractory/reset channels.

Full derivations and exclusions are in `primary/THEOREM.md` and
`independent/REVIEW.md`.

## Actual invariant discrepancies

| Invariant | Learned | Benchmark reference | Relative difference |
| --- | ---: | ---: | ---: |
| diffusion / boundary | 0.5526424248552783 | 0.5526348220642195 | +0.001376% |
| gain / boundary | 0.21067416929764538 | 0.21824615154889937 | -3.4695% |
| drift bias / boundary | 0.0150483084562024 | 0.0197363992382981 | -23.7535% |
| upper reset / boundary | 0.13240363079169015 | 0.2531394031500047 | -47.6954% |
| lower reset / boundary | -0.11119543437243411 | -0.2531394031500047 | magnitude -56.0734% |
| reset width / boundary | 0.11168891038348486 | 0.09299003983874868 | +20.1085% |
| recovery rate | 0.9769351608211666 | 1.037790504703164 | -5.8639% |

Because these are invariant coordinates, their differences cannot be explained
by the common physical-scale ambiguity. Raw reset differences alone would not
have established that distinction.

The original raw-to-physical reconstruction matches all stored learned
physical values. The stable Gaussian reconstruction matches stored generators
within 1.666e-16 per entry; expm of the stored generators matches their saved T
tables within 2.465e-14. Thus the large cross-law differences below are not an
artifact of a failed parameter-to-generator reconstruction in this audit.

## Fixed active/reset block interventions

Before execution, four combinations were fixed: learned/reference active rows
crossed with learned/reference refractory rows. All twelve saved drive/time
pairs and all three existing normalized prior distances are retained.

| Active rows | Reset rows | Maximum normalized row TV from reference | Maximum endpoint-sign probability error over starting states |
| --- | --- | ---: | ---: |
| learned | learned | 0.09068483203123448 | 0.0685801856666426 |
| learned | reference | 0.01024055662853656 | 0.010190596083818322 |
| reference | learned | 0.0929238754758721 | 0.07075087854970041 |
| reference | reference | 0 | 0 |

These are maxima across the same predefined twelve cases. They are not averaged
policy gains, confidence intervals or a selected checkpoint. Replacing only
the active rows can worsen the maximum table discrepancy; smaller errors in
one physical block do not compose into monotone end-to-end improvement.

For hybrids with the same active rows, both absorbing first-hit matrices are
identical in the primary computation. Repeated event counts change when reset
rows change, as the separation predicts. All 48 hybrid cases and 144 prior
outcome records are included in the result, including unfavorable effects.

The six predefined gauge samples (c=0.90,1.05,1.10 in each law) preserve the
seven invariants within 1.111e-16, generators within 4.264e-14 and transitions
within 4.275e-15 in the primary numerical calculation. The mathematical
equivalence is exact over reals; these F64 diagnostics do not claim identical
serialized artifacts.

## Independent verification and an explicit precision qualification

Primary: **139/139 checks**, 0.054857 s wall, 0.055882 s CPU.
Independent: **238/238 checks**, 1.199934 s wall, 1.196099 s CPU.
The independent implementation imports neither the producer audit nor either
original law, SciPy or Torch. It uses 80-digit mpmath Gaussian/physical
reconstruction and its own 32-term Taylor scaling-and-squaring exponential.
All corresponding intervention scalars differ by at most 7.269e-13.

This independent floating calculation is not an outward machine-error proof.
The separate outward CTMC certificate is
[PR 8011](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8011).
Its generator and objective-transfer assumptions must still be respected.

The independent reviewer identified a necessary reading of one sentence in
the frozen theorem: the four hybrids are legal conservative generators for
the **ideal real parameter construction**. Their literal archived F64 arrays
do not automatically have exact zero row sums. The learned stored arrays have
maximum exact dyadic row-sum defect 2.7692842398749065e-17. Neither implementation
silently repairs their diagonals. Normalized transition comparisons are stated
as such. The original theorem/source/result remain unchanged; the reviewer
qualification and exact row-sum calculations are retained alongside them.

## Reproduction and limits

`python verify_archive.py` verifies every archived byte identity, the two plan
and result bindings, all check counts, intervention coverage and the published
summary calculations. It does not pretend to reconstruct missing private
model arrays from their hashes. Full replay sources and original input pins
are included; the raw model and fixed reference packet remain in the separate
private evidence deliverable and their original Git provenance records.

This experiment diagnoses the physical mismatch. It does not prove that a
fixed network improves if those physical parameters are edited. That requires
rebuilding all dependent G/T/features consistently and evaluating policy value
under an independent environment and the intended utility. The fixed eight-model
fresh-schedule study is unchanged. No production pointer, live service, trading
guard or order was touched. Repository CI is separate from these actual runs.
