# A global contraction bound for the frozen ideal PGD map

This note is a result of static mathematical analysis after the protocol was frozen. It does not alter the solver, steps, radius or selection rule. It makes no claim about completed PGD training. The exact-arithmetic map below must be distinguished from the numerical inward projector and rounded gradients in the actual implementation.

Let the feasible set be the Frobenius ball C = {D: ||D|| ≤ R}. The fixed-feature objective is J(D)=C0+<D,DG>/2−<D,N>, with G positive semidefinite. For the frozen positive-radius problems, n=||N|| ≥ 2R g and g=||G||F>0. The optimum is unique and on the boundary; its multiplier obeys ∇J(D*)=−μD*, with μ≥n/R−||G||op≥g>0.

Let η>0 satisfy η||G||op≤1, and define the exact map T(D)=P_C(D−η∇J(D)). This statement holds even if the initial point is strictly inside the ball. Set y=D−η∇J(D), y*=(1+ημ)D*, p=P_C(y), and p*=D*=P_C(y*).

Projection optimality gives <y−p,p−p*>≥0. Since ||p||≤R=||p*||,

−<y*−p*,p−p*> = ημ(R²−<p*,p>)

= (ημ/2)(||p−p*||²+R²−||p||²) ≥ (ημ/2)||p−p*||².

Combining these two inequalities yields

<y−y*,p−p*> ≥ (1+ημ/2)||p−p*||².

Cauchy–Schwarz then gives ||p−p*|| ≤ [2/(2+ημ)]||y−y*||. The fixed quadratic gives y−y*=(D−D*)(I−ηG). Positive semidefiniteness and η||G||op≤1 imply ||I−ηG||op≤1. Therefore

**||T(D)−D*|| ≤ [2/(2+ηg)]||D−D*||.**

No positive minimum eigenvalue of G is required. The positive normal multiplier and curvature of the ball supply the contraction even for singular hidden-feature Gram matrices. This is why extending unconstrained optimizer intuition to arbitrary sphere-normalized Adam was unnecessary.

For any feasible initial point, ||D0−D*||≤2R. The frozen 1024 exact iterations obey

||D1024−D*|| ≤ 2R [2/(2+ηg)]^1024.

`contraction_audit.py` uses only the existing exact sufficient statistics, shared R, and the frozen step-size rule. It replaces g with a downward-rounded dyadic lower bound and verifies powers by exact Fraction arithmetic; it does not call a direct solver, run PGD, open test labels or query a model. Its reported binary-distance threshold is an ideal-map bound. It is not a claim of sub-machine-precision numerical accuracy. Roundoff, the 2^-40 inward guard, objective monitor tolerance and final serialized F32 acceptance remain separate duties of the actual experiment.
