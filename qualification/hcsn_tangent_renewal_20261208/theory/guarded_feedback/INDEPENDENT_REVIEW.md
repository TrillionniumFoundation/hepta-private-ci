# Independent review of the guarded controller

The review covers `README.md`, `guarded_controller.py` and `verify_guarded.py`
at the identities recorded in `INDEPENDENT_REVIEW.json`. It does not modify
the implementation or rerun the sealed regenerative spectral experiment.

No blocking mathematical or implementation issue was found in the stated
scope. The following distinctions were checked directly.

- A locally finite nondecreasing event measure is not assumed absolutely
  continuous. Subtracting its additive logit term leaves a Caratheodory ODE
  with bounded globally Lipschitz drift. The count-gap bounds are conditional
  on the declared cycle rule and do not bound the instantaneous event rate.
- The logit jump is the declared measure-driven update. Multiplying an atomic
  count by the old physical mobility would be a different update and can
  leave the guard interval.
- The implicit-step derivatives follow by differentiating its scalar
  residual, whose q derivative is `1+h*m/tau`. In particular the reported
  time-constant derivative is `-(q_next-q0)/(tau*(1+h*m/tau))`. These are
  partial derivatives with a given count increment; the implementation and
  documentation do not claim that endogenous population feedback has already
  been differentiated.
- Finite q and log gaps remain the authoritative representation. Physical
  binary64 endpoint rounding is marked explicitly, and the strict boundary
  accessor rejects that arithmetic state instead of silently clipping it.
- The least-cascade primitive includes refractory/inactive particle slots in
  population normalization. It starts from actual threshold triggers and
  returns the least monotone fixed set, rather than choosing an arbitrary
  larger self-consistent cascade.
- The finite-particle nonaccumulation proof uses a positive refractory delay
  and a specified cascade rule. It does not prove an infinite-population
  limit or absolute continuity of its count measure. The definition of
  admissible initial activity and refractory ages now removes the t=0
  boundary/cascade ambiguity.
- Linearization correctly gives `tau_effective=tau/m(b*)`. The flux-variable
  row factor and boundary-variable column factor yield the same characteristic
  determinant by the AB/BA identity without assuming nonzero susceptibilities.
  The rate-network baselines, factor `229/225` and exact small-gain bound
  `11923801/12500000 = 0.95390408` were independently checked algebraically.
- With strictly lower-triangular direct-boundary coupling and diagonal rate
  feedback, the local characteristic matrix is triangular. The stated
  operating-point baselines and DC inverse are consistent; this does not
  imply bounded nonnormal transient amplification or nonlinear global
  stability.
- Inherited spectral manifests and their files are read and hashed before
  reusing the old response. Bytecode writes are disabled, and the verification
  does not rerun or overwrite the old frequency certificates.

Two additional small checks were performed independently: a one-active,
three-inactive population gives a normalized count jump of 1/4; and a
network with no threshold trigger returns the empty least cascade even
though a larger nonempty fixed set exists. Both extreme logit signs were
also confirmed to reject a rounded physical endpoint. Results and reviewed
source identities are in the accompanying JSON.

The finite-closure counterexamples in `../no_finite_closure/` are compatible
with these guarantees. Keeping the boundary and reset gap legal does not
make the population density or refractory age history a finite exact state.
