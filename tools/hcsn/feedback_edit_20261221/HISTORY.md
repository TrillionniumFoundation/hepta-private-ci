# v4 adaptive continuation history

V3 made all four fit trajectories reachable, but all four realized free-forward candidates increased average fit CE and reduced correct count. None was accepted. Complete v3 results SHA256: `f603c43fc9ba102dba7add4e27a7cb80ec8ec4b3a2574c4235fee5ecaeaaff73`.

After observing those fit results, v4 fixes a single inherited effective32 direction: sealed v3 candidate3 (trajectory scale0.125) minus the original raw effective coefficients. The only new points are factors [-1,-0.5,-0.25,-0.125]. It reuses saved raw fit data and the already observed positive-one point. No direction is refit and no positive factor is rerun.

This is adaptive model-development work, not an independent original preregistered experiment. This protocol is fixed before any v4 scientific execution. V2, v3 and their failed build artifacts remain unchanged. All new costs and inherited costs remain visible, including the incompletely recorded second v3 build failure.

Initial state of this entry: protocol and source preparation only; no v4 model/candidate execution.
