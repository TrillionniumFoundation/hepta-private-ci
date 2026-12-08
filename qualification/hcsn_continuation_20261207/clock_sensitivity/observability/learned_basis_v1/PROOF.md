# Reconstruction optimum does not guarantee task accuracy

Let Z have singular values s1 >= ... >= sd and let P have k orthonormal columns.
The reconstruction residual is Z(I-PP^T). Its squared Frobenius norm is

||Z||_F^2 - tr(P^T Z^T Z P).

Writing Z^T Z = V diag(s_i^2) V^T, the trace is at most the sum of the first k
squared singular values: the diagonal weights of V^T PP^T V lie in [0,1],
sum to k, and assigning those weights to the largest ordered eigenvalues is
optimal. Choosing P=V[:,1:k] achieves this bound. Therefore the learned basis
minimizes unlabelled raw-state reconstruction error at the fixed k and metric.
This proof does not treat the correlated rows as independent statistical draws.

For a particular linear target Y=ZB, the error if the same ambient coefficients
are restricted to that subspace is Z(I-PP^T)B. Hence

||Z(I-PP^T)B||_F <= ||Z(I-PP^T)||_2 ||B||_F.

The coefficient norm matters. For Z=diag(1, epsilon), k=1, Y=(0,1)^T and
B=(0,1/epsilon)^T, PCA picks the first coordinate. Its squared reconstruction
error is only epsilon^2, yet every linear predictor using the retained state
has target residual norm at least 1. Making epsilon small does not repair it.
For the k=3 experiment the same counterexample extends to
Z=diag(3,2,1,epsilon), Y=e4, with the useful direction discarded.

Thus variance capture, state reconstruction, predictive TRAIN fit and future
risk are four different statements. The PCA basis does not consume labels;
the subsequent head fit and target projection do. Only the separately frozen
fresh future can test generalization of this particular procedure.
No retention guarantee follows from freezing P during future inference:
the newly fitted head may still sacrifice earlier capabilities.

H and ordinary PCA use identical dimensions and fitting policy; their actual
dynamic compute differs. Neither the reconstruction proof nor equal labels
establishes equal total resource consumption or a net-benefit result.
