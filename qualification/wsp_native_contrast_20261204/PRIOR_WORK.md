# Prior work and novelty boundary

Checked on 4 December 2026 before materializing this experiment's candidates.

The class-logit contrast construction is standard linear algebra. A K-class
affine softmax model is invariant to subtracting one shared affine scalar
from every logit. Its class contrasts therefore occupy at most K-1 output
coordinates. This is not a newly discovered learning algorithm.

A pre-existing, public example of task-aligned K-1 dimensional reduction
is the official scikit-learn 1.4.2 LDA documentation (2024):
https://scikit-learn.org/1.4/modules/lda_qda.html#mathematical-formulation-of-lda-dimensionality-reduction
It derives dimensionality reduction to the K-1 dimensional subspace of
class means. That is related prior knowledge, not an assertion that its
implementation is the exact arbitrary-affine-head compiler used here.

The current internal frozen-encoder comparison and root readout report
use a label-free, fixed orthogonal random projection to 32 dimensions.
Bounded GitHub searches of main for `logit contrast projection` found no
matching prior qualification; `readout projection class dimension` only
found an unrelated HNMF technical document. These searches are not an
exhaustive repository history audit and establish no priority claim.

This qualification adds source-bound materialization and observed F64/F32
trace checks for the 108 native heads already sealed by the current
readout comparison and its CE convergence continuation. It asks whether
fixed random32 degradation implies a need for more than 32 dimensions in
the final classification interface. It does not compress the recurrent
encoder state, remove its computation, save the native feature work, or
establish sufficiency of these contrasts for absolute Q or NDU values.
