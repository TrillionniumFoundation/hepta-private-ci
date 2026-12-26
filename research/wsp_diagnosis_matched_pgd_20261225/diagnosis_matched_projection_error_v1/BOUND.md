# Inward-projection perturbation: what is and is not covered

Write P for the ideal Euclidean ball projection. For an outside computed
proposal p, the actual frozen code uses a nonnegative dyadic scale a with
a||p||<=R, then z=RN64(a p). It verifies z's norm exactly. Let e_mult bound
||z-a p||. Under IEEE RNE multiplication with finite range,

e_mult <= 2^-53 R + ceil(sqrt(m))*2^-1074,

where m is the number of editable entries. Since a p is collinear with p,

||z-P(p)|| <= (R-||z||)+2e_mult.

The source's exact lower norm guard gives the uniform bound
R*2^-34+2e_mult. A tighter retrospective bound uses the retained minimum of
the exact post-projection squared norms: replace ||z|| by a rigorous lower
square-root enclosure of that minimum. This does not assume that the
floating square-root proposal was perfectly rounded. Its certified upper
norm and downward scale are enough. Inside the ball the source returns a
byte-preserving copy, so this projector perturbation is zero.

For the exact original-data update T and the computed proposal p, put
e_proposal=||p-(D-eta*g_exact(D))||. Nonexpansiveness of P yields

||z-T(D)|| <= e_proposal + e_projection.

The existing contraction then implies

||D_next-D*|| <= q||D-D*|| + e_proposal + e_projection.

The displayed e_projection/(1-q) is ONLY the projection contribution to a
uniform accumulated-error bound. It is not the total F64 error floor.
The proposal term includes rounded G/N, matrix multiplication, subtraction
and scalar-multiplication errors; those were not logged per step. One can
separate exact data-cast error eta*(R||G64-G||F+||N64-N||F), but the remaining
kernel errors still need a stated, verified arithmetic model or recordings.
No total F64 trajectory contraction is claimed here.

The final projected-residual distance proof avoids this missing history. It
evaluates the ideal T at the actual saved feasible D; any method that produces
that D can use the a posteriori bound. It does not pretend that the inward
floating projector equals P, or that the rounded working Gram is exactly PSD.

Finally, the strict F32 cell result means quantization of the unique continuous
ball optimum. It does not solve a global discrete F32-constrained optimization
problem, prove a forward kernel, or establish task quality or deployment
authority.
