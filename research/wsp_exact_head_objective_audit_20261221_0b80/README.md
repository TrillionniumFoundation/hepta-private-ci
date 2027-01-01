# Exact audit of the stored four-head quadratic objective

This package contains a derivation and an independent integer/rational checker for already sealed head-edit objectives. It does not fit a model, run a network, choose an edit or execute the real 305-world study.

The actual own-C head196 v1 event failed at parent forward word identity before producing A/g or candidates. Therefore the real objective audit is PENDING_INPUTS. Twelve small synthetic functional checks completed once and passed; their original measurements are retained in SYNTHETIC_QUALIFICATION.json. CPU time was 0.0 at the observed clock resolution, not evidence of zero computational cost.

The checker treats each stored binary64 word as an exact dyadic rational. It verifies a fixed lower spectral bound 1/2048 by fraction-free Bareiss elimination and positive leading principal minors; it then checks the actual serialized parameter difference, exact ball feasibility, and a strong-convexity primal/dual gap bound. PGD checkpoints are compared with the same joint objective and dual lower bound. No numerical eigensolver or gradient is invoked by this checker.

See Hepta_Head_Objective_and_Return_Bounds_20261221_0b80_ZH.md for the proof, finite-row versus stored-objective distinction, belief sensitivity, occupancy-weighted return identity and limitations for NDU.

A future real-input event must separately freeze its source hash, twelve input byte/hash identities, input_root and unused output_root. Invoke exact_qp_audit.py with --protocol and --protocol-sha only after that event is authorized. The --qualify option reruns the same synthetic checks; packaging did not rerun them. Limits are 60 CPU seconds, 90 wall seconds, 256 MiB address space, 4 MiB file size, 64 descriptors and one CPU affinity. Actual event success also requires the caller to observe the exit status and complete output.

Scope: stored quadratic optimality and functional correctness. This package supplies no new Hepta quality, risk, training speedup or production adoption result.
