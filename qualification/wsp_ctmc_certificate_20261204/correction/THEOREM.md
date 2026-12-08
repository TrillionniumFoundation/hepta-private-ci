# Exact fee bound: arithmetic-only successor

Independent review found that the original uniformization run's matrix proof
and its final policy-transfer constant have different validity status. The
matrix enclosure remains unchanged. The text assumed every fee was at most
the rational 24/100, whereas a recorded fee F64 word is slightly larger than
that rational. The original plan, program, interval archive, and result are
preserved; the old transfer constant must not be cited as a strict bound.

This successor performs no exponential computation, policy evaluation, fit,
candidate selection, or native invocation. It binds the original certificate
and native state graph, decodes every fee as an exact F64 dyadic, checks all
fees are nonnegative and at most 1/4, and checks strict increasing integer
ticks within 0..6. It also explicitly checks every stored T row has positive
sum and independently reconstructs every recorded row-normalized error bound
from the unchanged integer interval archive.

For the same frozen observation-history policy, unchanged initial latent and
decoder law, and environment transitions changed only from row-normalized
stored T to the certified conservative finite generator exponential, use

    payoff span <= 2 + 6/4 = 7/2,
    trajectory total-variation distance <= 6 epsilon / 2,
    policy-value error <= 21 epsilon / 2,
    policy-improvement error <= 21 epsilon.

Here epsilon is the certified maximum row-L1 transition error. The policy's
raw-table feature constructor and action mapping remain frozen in both
environments. Replacing its internal T and recomputing actions would be a
different claim. Six ticks include all latent propagation to the endpoint;
they are not six action transitions plus a further endpoint horizon.

This is a root-value transfer between two representations of the same learned
finite-grid law. It does not transfer every counterfactual state posterior or
all-state retention, reconstruct physical parameters, prove a continuum limit,
authenticate the independent benchmark truth, or establish market returns.
