# Conditional hidden-controller compiler protocol

The source module is the new same-Brownian-generator C/R/QVI boundary layer.
Only 24 compact controller/coupling scalars are stored: six per cell under
strict 2+2 paths. Lower cells alone receive two external input features;
upper cells receive own values, own boundary and lower boundaries.

Two complete input/law contexts define retention constraints. Create one
admissible synthetic source program through the retention design's nullspace,
then supply eight new context target-control vectors from that program.
Conditional target acquisition is timed separately. There is no claim that
targets are discovered from task labels or that a pretrained encoder exists.

Compile by four minimum-change linear equality projections. Enforce the fixed
norm weights `[1,1,1.4,1.4]` and contraction budget `.75` after projection;
reject a violating candidate without asserting that no other constrained fit
exists. Both retention and requested target equations must pass the absolute
preactivation tolerance `2e-10`.

Verify the resulting program autonomously, recomputing C/R/b and solving the
joint fixed point. Validation uses the independently implemented oracle from
the coupled-layer study, on the two retention contexts, eight target contexts
and twelve fresh input/law contexts. Limits are `3e-9` for controls/boundaries
and `3e-8` for recovered compact weights. Retention fully spanning a row is
tested against a conflicting new target and must be rejected. Also retain
contraction-domain and edit-size refusals.

Record source-program construction, target acquisition, target-field building,
linear solution and independent replay costs separately. Save the compact
written program. This is conditional hidden-program realization, not an
end-to-end task learning or relative training-time experiment.
