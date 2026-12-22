# R2 global objective and implicit-adjoint scope

The frozen actual evaluator averages the values at eight distinct public root histories. It does not apply a third implicit certainty-equivalent operation across the eight contexts.

Source chain:
- R1 core 9a480465de6b758b134d53975068468d779428ab: assessment_residual delegates to seven.assessment_seven.
- Seven-leaf evaluator 5adbfcbce4319044168a6b88d31a0bca19af472b: assessment_seven requires eight distinct full public roots and calls ndu.recursive for each law/profile.
- Original NDU 496220f29ebef58f818ae9a0331ce38c8f664295: recursive forms root classes, computes the child conditional CEs and one root CE, then adds len(members)/8 times that root interval to global_interval. There is no subsequent call to local or inverse.
- R1 restore_compact_residual independently requires root_class==context and distinct original public root digests, and prohibits a child class from spanning contexts.

Thus for this registered fixed cohort the objective is J=(1/8) sum_c V_c, where V_c already contains its child and root implicit recursion. Therefore grad(value/8) summed over contexts has the correct outer context weights. No additional nonuniform implicit-adjoint context weights should be introduced. If public roots were tied, or if a new ex-ante implicit CE across distinct roots were registered, this reduction would no longer apply.

Within a context, joint.proxy_ce computes h^{-1}(mu-Var/4) for the NDU arm. Its InverseCubic backward divides the adjoint by h'(V)=9/8+3V^2/64; ordinary autograd differentiates the mean/variance and weights. The two conditional levels consequently already receive their nonuniform implicit-adjoint factors. The mean arm uses ordinary conditional means.

R2 remains explicitly a proposal surrogate for the actual finite integer experiment: it uses unrounded numeric payloads, continuously normalized incumbent policy probabilities, frozen incumbent allocation/feedback/public classes, a proposal-only real extension, and no differentiation through Q32, Hamilton rounding, serialization, integer rounding, or newly split histories. The exact actual acceptance still recomputes all three prices, all three physical laws, 96 raw quality inequalities, domain/control gates, original complete parameter ball, a strict fine64 objective improvement, and strict gross-quality/changed-coordinate requirements. The term proxy_objective is appropriate; estimated dual residuals/gaps are not proofs of true feasibility.

This is a source and algebra review. It neither reruns training nor claims a new actual feasible candidate.
