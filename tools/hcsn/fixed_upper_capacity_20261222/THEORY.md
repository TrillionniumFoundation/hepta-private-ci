# Static approximation capacity of the phase-network family

## Statement and scope

The moving-phase architecture contains a one-layer subfamily whose finite linear readouts are dense in continuous functions on compact subsets of R^d, when width, affine drive weights and readout weights may vary. This holds for the continuous phase flow, and separately for the declared finite RK4 map when its constant-drive gain is nonzero.

This applies classical sigmoidal approximation theory to the actual cell map. It does not assert a new general approximation theorem, a finite-width efficiency bound, a learning algorithm, or universality of constant-memory temporal filters.

The phase position uses C1 endpoint extensions and may pass below b or above H. This argument is not a theorem for the finite-volume probability model.

## 1. A realizable fixed-boundary subfamily

Fix an admissible interior boundary b0, fixed initial w0=(x0,v0), and macro duration T>0. Set all boundary-control weights V to zero and choose the finite offset

$$
e=\log\frac{b_0-b_{\rm lo}}{b_{\rm hi}-b_0}.
$$

The target is b0 in real arithmetic. Starting actual b at b0 makes the boundary constant. A cell receives held affine drive u=w^T a+d. This subfamily is contained in the moving network; target learning is not needed for this existence proof.

Write

$$
\dot w=A_0w+e_1u+e_1g(w),\quad
A_0=\begin{pmatrix}-\kappa&-1\\\epsilon&-\epsilon\gamma\end{pmatrix},
\quad g=-Ac(x;b_0)-BP(x;b_0).
$$

Because 0<=c,P<=1, |g|<=A+B independently of u and the state. Let M=P(b0;b0), PH=P(H;b0). Positive finite discount/delay and b0<H give 0<PH<M.

## 2. Constant-drive gain of the continuous flow

Variation of constants gives

$$
x_T(u)=a_Tu+r_T(u),\quad
a_T=e_1^T\int_0^T e^{A_0s}e_1\,ds.
$$

The remainder contains the fixed initial state and bounded nonlinear forcing. Hence sup_u |r_T(u)| is finite for every finite T. Since a_T=T+O(T^2), it is positive for all sufficiently small T.

For kappa=epsilon gamma, put omega=sqrt(epsilon). Then

$$
a_T=\frac{\kappa+e^{-\kappa T}
 [-\kappa\cos(\omega T)+\omega\sin(\omega T)]}{\kappa^2+\omega^2}.
$$

In particular, 0<T<pi/(2 omega) makes the defining integral positive. Default T=0.1, kappa=epsilon=0.1, gamma=1 satisfies this condition.

The bounded remainder makes x_T(u) tend to opposite infinities as u tends to opposite infinities whenever a_T is nonzero.

## 3. The finite RK4 map has its own gain

For M substeps of h=T/M, the exact stage expansion in the moving-cell theory is

$$
w_{k+1}=G w_k+u s_h+\sum_{j=1}^4 Q_j e_1g_{kj},
\quad G=R_4(hA_0),\quad s_h=\sum_jQ_je_1.
$$

Here

$$
s_h=h[I+\tfrac h2 A_0+\tfrac{h^2}{6}A_0^2+
\tfrac{h^3}{24}A_0^3]e_1.
$$

Iterating the algebraic identity gives

$$
x_M(u)=a_Mu+r_M(u),\qquad
a_M=e_1^T\sum_{k=0}^{M-1}G^k s_h .
$$

Every nonlinear g_kj remains bounded independently of u. A finite sum of matrix norms therefore bounds r_M uniformly in u, even though the individual stages depend on u.

If P is positive definite, q=||G||_P<1 and S=sum_j||Q_je1||_P, a convenient bound is

$$
|r_M(u)|\le\sqrt{(P^{-1})_{11}}
 [q^M||w_0||_P+(A+B)S(1-q^M)/(1-q)].
$$

This bound uses the bounded forcing at all stages; it does not assume that stages stay in the endpoint ellipse.

For one substep, writing a=epsilon gamma,

$$
a_1=h-\frac{\kappa h^2}{2}
 +\frac{(\kappa^2-\epsilon)h^3}{6}
 +\frac{(-\kappa^3+2\kappa\epsilon+\epsilon a)h^4}{24}.
$$

At h=0.1, kappa=epsilon=0.1, gamma=1 it is 0.0994851208333...>0. The gain for other M is the finite matrix sum above, not a claim that every possible macro duration has positive gain.

## 4. Sigmoidal response and density

For either flow, write X(u)=a u+r(u), with a>0 and r uniformly bounded. The output maps

$$
\sigma_C(u)=c(X(u);b_0),\qquad
\sigma_R(u)=\frac{M-P(X(u);b_0)}{M-P_H}
$$

are continuous, bounded and sigmoidal: both tend to zero at negative infinity and one at positive infinity. In fact the constant endpoint extensions make both tails exactly constant beyond finite drive values. Monotonicity in the intermediate region is not required. For a<0, reversing u supplies the same construction.

Cybenko's published Theorem 2 states density on the unit cube for finite affine superpositions of a continuous sigmoidal activation. The nonpolynomial criterion of Leshno, Lin, Pinkus and Schocken gives another route. Applying the former to sigma_R yields, for every continuous f on a compact K and every tolerance eta>0, finite coefficients with

$$
\sup_{a\in K}\left|f(a)-\sum_{j=1}^n
 \beta_j\sigma_R(w_j^Ta+d_j)\right|<\eta.
$$

A continuous function on compact K can be extended to an enclosing cube before applying that theorem. Input rescaling is absorbed into w_j,d_j.

These sums belong to the actual one-layer moving-network readout family: choose V=0, the constant target offset above, arbitrary affine drive weights w_j,d_j, zero readout weights for the margin coordinates, Risk weight -beta_j/(M-PH), and an intercept absorbing sum_j beta_j M/(M-PH). Thus the classical theorem applies to a concrete subfamily, not to an assumed surrogate activation.

A vector-valued continuous target follows by taking the union of the finitely many hidden units used for its coordinate functions. No temporal-memory or finite-width rate is inferred.

## 5. Consequences and limits

The result establishes static representational capacity when width and affine/readout weights may vary. It does not apply to three fixed random cells with only a trained head, promise that a particular regularized objective finds the approximating weights, or bound the required parameter magnitudes.

A stable linear RK4 decomposition can coexist with this capacity and regenerative nonlinear dynamics. Static density says nothing by itself about competitive sample efficiency, full-modal pretraining, long-horizon conditioning or time-to-quality.

The result concerns the real-arithmetic architecture. Numerical qualification of a finite input set and finite precision is separate; neither supplies arbitrarily small floating-point approximation error.

## References

G. Cybenko (1989), Approximation by superpositions of a sigmoidal function, Mathematics of Control, Signals, and Systems 2, 303-314. [Published source](https://link.springer.com/article/10.1007/BF02551274), DOI 10.1007/BF02551274.

M. Leshno, V. Y. Lin, A. Pinkus and S. Schocken (1993), Multilayer feedforward networks with a nonpolynomial activation function can approximate any function, Neural Networks 6(6), 861-867. [Published source](https://www.sciencedirect.com/science/article/pii/S0893608005801315), DOI 10.1016/S0893-6080(05)80131-5.
