# Full-network derivative qualification

## What was checked

`full_network_adjoint.py` implements an independent NumPy reverse derivative
of the actual 166-parameter `qvi` network. It covers the 76 hidden
coordinates, the 90 direct readout coordinates, and amplitudes of fixed
physical input intervals. The forward law uses the actual centered FV
flux, endpoint kill rate, B3 initial and reset deposition, and exact FIFO.

The age observations have two exact sufficient statistics: refractory
mass and its exponential remaining-time sum. The implementation updates
these statistics while retaining every historical hit needed for the
exact m-step release. This is an algebraic evaluation of the same FIFO,
not an exponential-delay approximation. A separate inherited dense oracle
retains every age bin and provides an independent forward comparison.

All results are in `FULL_NETWORK_RESULTS.json`, with the deterministic
fixture in `FULL_NETWORK_FIXTURE.npz`. The fixture uses three physical
intervals of length 0.4, total horizon 1.2, and five input channels. Every
grid repeats the same input amplitudes over the same physical intervals.
There are 15 input-amplitude directions. No labels or task training were
used in this numerical derivative qualification.

## Exact finite-grid derivative and forward comparisons

At the canonical coarse grid h=0.05, Delta=0.0125, central differences
with epsilon=1e-5 re-executed the entire model for each coordinate:

| Check | Largest absolute difference |
|---|---:|
| All 76 hidden adjoints versus coordinate finite differences | 9.6818e-11 |
| All 15 fixed-ZOH amplitude adjoints versus finite differences | 1.1961e-10 |
| Features versus independent dense full-age oracle | 1.1102e-15 |
| Logits versus independent dense full-age oracle | 5.5511e-16 |
| Final boundaries versus independent dense full-age oracle | 8.3267e-17 |
| Repeated event counts versus independent dense full-age oracle | 2.4425e-15 |

The 80 readout weights and ten offsets are differentiated directly from
the same features and squared-logit loss; the numerical finite-difference
enumeration above concerns the more difficult 76 hidden coordinates and
15 input amplitudes.

Every one of the eight cells has expected **released** mass greater than
1.21 on the coarse grid and greater than 1.25 on the finest grid. Therefore
this experiment really includes repeated release; it is not a first-window
case with an unused reset derivative. The physical upper escape ledger is
retained, although escape is extremely rare for these canonical constants.
The separate prescribed-wall cohort qualification exercises substantial
upper escape with different, explicitly identified volatility parameters.

## Fixed-physical-time refinement

The table gives maximum absolute gradient differences relative to the
finest finite grid, h=0.003125, Delta=0.000048828125. These are **not**
certified errors relative to an exact continuum solution. The mathematical
continuum-consistency theorem is separately proved in
`FULL_FEEDBACK_ADJOINT.md`.

| h | Delta | 76 hidden coordinates | Initial-boundary subset of 8 | 15 ZOH amplitudes |
|---:|---:|---:|---:|---:|
| 0.05 | 0.0125 | 2.67883e-3 | 2.00272e-3 | 4.39365e-5 |
| 0.025 | 0.003125 | 6.60325e-4 | 4.93759e-4 | 1.07373e-5 |
| 0.0125 | 0.00078125 | 1.57132e-4 | 1.17503e-4 | 2.54966e-6 |
| 0.00625 | 0.0001953125 | 3.14219e-5 | 2.34972e-5 | 5.09592e-7 |
| 0.003125 | 0.000048828125 | Reference | Reference | Reference |

This pattern is consistent with second order in h when Delta is
proportional to h squared. The theorem does not assert that rate for
arbitrary admissible inputs, parameter points, or phase fields. Maximum
total-probability error over all five refinements was 1.9984e-15.

The full run took 80.38 seconds on the available CPU. The finest reverse
pass stored about 1 GB of active history; peak process resident memory was
1,061,488 KiB. These timings describe this qualification only. They are not
a network-training benchmark or an advantage claim against another model.

## Negative controls preserve the forward result but break its derivative

Three independent omissions were made only in reverse propagation. Their
forward losses remained exactly equal to the correct forward loss. At
h=0.0125:

| Omitted derivative path | Maximum hidden-gradient discrepancy |
|---|---:|
| Dependence of reset deposition on the new physical boundary | 2.79942e-4 |
| Dependence of later releases on their historical hit mass | 3.66583e-4 |
| Dependence of the initial B3 law on the initial boundary | 7.76996e-4 |

Corresponding discrepancies at h=0.05 were 2.83064e-4, 3.57203e-4, and
8.04514e-4. These omissions do not become correct merely because forward
mass is conserved or the forward loss agrees. The complete transition
product in the theorem accounts for each path without double counting the
changing birth measure.

## Independent proof checks and assumptions

The parent mathematical audit and the independent weight-training agent
both examined the interior-cutoff, release-matching, full-transition
insertion, and compact-integration steps. Neither found a blocking error
in those steps, conditional on the cited forward and cohort results. This
is an internal independent check, not journal peer review or machine proof.

Their clarifications have been incorporated: the argument does not use
the lower-wall payoff's time regularity to prove the interior estimate;
only release, not firing, has value matching; grid observation times tend
to the same physical time; the limiting release measure has no atoms at
deterministic cutoff times; the L2 response is the bounded extension of
the existing bounded-direction derivative; and bounded coefficient
convergence in measure suffices for strong multiplier convergence.

Inherited prerequisites and the actual Torch source are stored unchanged
under `prerequisites/`, with byte-level source hashes. The local dense
NumPy oracle is likewise an unchanged snapshot. These files make the
dependency and implementation provenance inspectable.

## Reproduction

Run `python qualify_full_network.py` from this directory, with NumPy and
SciPy installed. It rewrites its own fixture and result files and prints
each refinement as it completes. No Torch or GPU is needed for this small
deterministic qualification. Larger experiments should continue to use
the user's designated runtime resources.
