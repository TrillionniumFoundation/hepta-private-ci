# One-dimensional conflict is a local first-order statement

At the frozen aligned HCSN model with hidden seed 860201, the verified analytic
profiled VAL derivatives in the original recurrent-gain coordinate were

    d L_linear / d theta = +2.0945988793986617e-5,
    d L_nonlinear / d theta = -4.224055096223155e-5.

These include the TRAIN-optimal head motion W'(theta); they do not hold the
head fixed while claiming to assess the profiled model.

For differentiable losses at theta0, let these exact derivative signs hold.
For a scalar first-order displacement d, simultaneous strict descent requires

    (+a) d < 0 and (-b) d < 0, with a>0 and b>0.

The first inequality requires d<0 and the second requires d>0. Hence there is
no nonzero common strict first-order descent direction. Simultaneous weak
nonincrease requires d=0. This is a statement about the tangent cone at that
point, not about every finite move, other parameter directions, other initial
states, another seed, or the global expressivity of HCSN.

If both derivatives are continuous and nonzero in a neighborhood, each
sufficiently small nonzero one-sided scalar displacement increases one loss.
Floating-point derivative validation is not an interval certificate for that
neighborhood's radius or the exact signs. The measured values and the strong
training derivative checks support the local diagnosis; this next study adds
independent finite-difference checks of the profiled VAL derivatives themselves.

The next two-dimensional basis is specified from the existing source layout,
before inspecting its gradients. It is not chosen to make the cone nonempty.
