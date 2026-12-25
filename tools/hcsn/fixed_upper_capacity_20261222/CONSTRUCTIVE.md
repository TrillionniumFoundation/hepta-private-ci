# Explicit finite-sample weight construction

This result applies the bounded-remainder argument in [THEORY.md](THEORY.md) to construct an interpolating finite network from distinct supervised input points. It addresses a concrete BP-free subproblem. It gives no statistical generalization or scalable foundation-model training guarantee.

## 1. An exact finite-step remainder bound

For a constant boundary b0 and common initial w0, let G,Q_j and s_h be the exact RK4 matrices from the static-capacity proof. For M substeps put

$$
a_M=e_1^T\sum_{k=0}^{M-1}G^k s_h,
$$

and assume a_M>0. Since every nonlinear forcing g_kj is bounded in absolute value by A+B, the scalar position remainder satisfies

$$
|x_M(u)-a_Mu|\le R_M:=
|e_1^TG^Mw_0|+
(A+B)\sum_{k=0}^{M-1}\sum_{j=1}^4
|e_1^TG^kQ_je_1|.
$$

The bound holds for all real drives u. This finite sum does not require a Lyapunov norm or contraction of the nonlinear map. For rational parameter values and w0, a_M and R_M are rational quantities which can be evaluated exactly. The underlying Call/Risk bounds are mathematical field properties; this does not turn floating-point field evaluation into exact arithmetic.

## 2. Separating the samples

Let input points p_1,...,p_n in R^d be distinct, with prescribed finite vector targets y_i. Choose a projection vector a such that z_i=a^T p_i are distinct, and reorder them so z_1<...<z_n. Such vectors exist because the forbidden choices are a finite union of proper hyperplanes.

A deterministic existence construction can use a(t)=(1,t,...,t^(d-1)): each nonzero difference defines a nonzero polynomial with at most d-1 real roots, so at most (d-1)n(n-1)/2 integer candidates can fail. This observation is an existence algorithm, not a numerical conditioning or practical complexity guarantee. The reference constructor instead accepts a supplied projection and rejects collisions exactly.

Let Delta=min_i(z_(i+1)-z_i)>0 and t_j=(z_j+z_(j+1))/2. Define K=max(R_M-b0,H+R_M). Select a finite positive slope s with

$$
a_M s\Delta/2>K.
$$

A positive slack is retained in the implementation. For drive u_j(p)=s(a^T p-t_j), each sample left of threshold t_j has x_M(u_j)<=b0, and each sample right of it has x_M(u_j)>=H.

Thus the normalized Risk output

$$
q_j(p)=\frac{M_b-P(x_M(u_j(p));b0)}{M_b-P_H}
$$

is exactly 0 or 1 on the designated sample points, with q_j(p_i)=1 precisely when i>j. The cell and the response between these sample points remain continuous. This construction uses constant tails of the continuous operator, not a substituted hard-threshold activation.

## 3. Explicit target and edit weights

The interpolant

$$
F(p)=y_1+\sum_{j=1}^{n-1}(y_(j+1)-y_j)q_j(p)
$$

satisfies F(p_i)=y_i. Every drive and boundary parameter is explicit: U_j=s a, drive bias -s t_j, boundary weights V_j=0, and the constant-target offset from the main theorem. The Risk head coefficient is -(y_(j+1)-y_j)/(M_b-P_H); the intercept absorbs the amplitude terms, and margin head weights are zero.

For new targets at the same anchors, only the differences y_(j+1)-y_j and intercept change. No neuron forward, neuron reverse, optimization iterations, or covariance solve is needed for that algebraic head edit once the geometry and sample ordering have been stored. Evaluation and retention checks still have a cost.

This demonstrates an exact finite supervised construction in real arithmetic, including arbitrary vector outputs, using n-1 cells. It does not discover useful compressed features. All target information has been supplied explicitly.

## 4. Resource and generalization implications

For a supplied separating direction, sorting and weight construction require O(nd+n log n) scalar operations plus output-head construction. Exact rational arithmetic has bit costs not represented by that count. Width grows linearly with the number of distinct anchors; evaluating this one-layer network therefore retains an O(n) cell cost per new input. A small projected gap may require large weights. The supplied projection can discard task-relevant geometry on unseen inputs.

These limitations are directly relevant to replacing BP: interpolation can avoid gradient training while shifting work into model width, weight magnitudes and inference. Perfect training interpolation alone establishes no time-to-quality benefit, multimodal alignment or independent-test accuracy.

The reference finite-precision qualification checks the realized full network and a subsequent head edit at declared synthetic anchors. It is separate from the real-arithmetic proof and rejects duplicate projected points rather than silently merging their targets.
