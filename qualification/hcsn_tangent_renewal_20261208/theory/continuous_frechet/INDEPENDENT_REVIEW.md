# Independent mathematical and implementation review

The root reviewer read and re-derived `THEORY.md`, read the complete
`verify_directional.py`, and checked the protocol and source identities against
the retained first result. This review ran no additional forward calculation,
training or grid selection.

The signed compatible chart avoids treating a nonnegative cone as an open
Banach domain. Its history endpoint derivative agrees with the initial
physical flux derivative. The direct kernel derivative retains h(t)-h(s),
cancelling its nominal nonintegrable factor. The reflected derivative bound
follows by substituting u=r_image^2/(4Dv) and bounding u*exp(-u) and
u^2*exp(-u), with the upper gap fixed. The direct second derivative scales as
v^-2 and is multiplied by two order-v increments.

At the initial corner, varying both the evaluation boundary and initial mass
coordinates gives h(t)-h(0)(1-x). Its order-t and order-x parts combine with
R0(x)=O(x) to give the uniform Gaussian moment bounds. The endpoint coefficient
2D*R0prime(0)*h0/Z0^3 is correct: the half-line integral of G''(t,z)*z^2 is one.
The reset source remains separated from the boundary. These estimates support
operator-norm differentiation and a bounded Volterra inverse, beyond a merely
formal pointwise derivative.

The positive-delay construction is a finite composition of smooth ODE and
Volterra maps. Keeping the global initial potential avoids an unsupported
restart in a strong tangent-density norm. The controller tangent includes
-delta_tau*qprime and both matrix directions. The physical density result
correctly uses C_t L1: there is no initial boundary delta, and the sink remainder
is bounded by an epsilon-squared short-time contribution plus an
epsilon-squared-log contribution. Uniform spatial differentiability is not
claimed. The refractory derivative uses a fixed continuous history shift.

The adjoint is explicitly limited to a prescribed-boundary/source block. Its
boundary difference remains inside the integrable double integral; separating
the two pieces would be wrong. All three numerical epsilon values are kept.
The numerical utility differentiates the initial-shape, reset-renewal and
manufactured-forcing terms on one grid. Its forcing varies with epsilon, so
it is correctly described as a prescribed-boundary graph, not an independently
solved fixed-input closed loop.

No blocking gap was found within the fixed-D, fixed-geometry, fixed-positive-
delay and finite-horizon scope. This is a mathematical review, not a formal
proof-assistant result or external peer review. It supplies no uniform
conditioning as delay vanishes, arbitrary-L1-data derivative, learned-delay
derivative, strong-space density derivative, complete implemented closed-loop
adjoint, or training-speed advantage. Exact reviewed identities and checks
are retained in `INDEPENDENT_REVIEW.json`.
