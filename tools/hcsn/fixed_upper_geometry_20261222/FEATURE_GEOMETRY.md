# Why fixed-boundary Call/Risk features become nearly redundant

Let s=x-b approach zero from the continuation side at a fixed admissible boundary. Write k=V_xx(b+;b)>0, ell=-h_x(b+;b)>0, CH=C_b(H)>0 and M=M(b). Taylor expansion on the analytic continuation side gives

$$
c(b+s;b)=\frac{k}{2CH}s^2+O(s^3),\qquad
P(b+s;b)=M-M\ell^2s^2+O(s^3).
$$

The second identity follows from P=M[1-(1-h)^2] and h=1-ell s+O(s^2). Eliminating the leading quadratic term yields

$$
P=M-\frac{2M\ell^2CH}{k}\,c+O(s^3).
$$

For fixed b, near-contact Call/Risk observations are approximately affine and negatively related. Both spatial derivatives vanish as O(s). In the stopped region x<=b, Call is zero and Risk is the constant M, so both derivatives with respect to x vanish exactly.

Sample variation concentrated near a contact or in the stopped region can consequently produce almost collinear or constant features. This calculation does not imply that every distribution or finite network is ill-conditioned.

The saved phase-pilot diagnostic reports correlations near -0.999 for several nonconstant Call/Risk pairs, substantial stopped fractions, and deficient design rank in some seeds. The [column addendum](../fixed_upper_phase_pilot_20261222/results/COLUMN_DIAGNOSTIC_ADDENDUM.json) identifies exact constant columns using range rather than a floating-point zero-variance comparison. These observations agree with the local expansion without identifying every cause of poor task quality.

With moving b, the amplitude M(b) varies too. At the contact the Call/Risk Jacobian still has rank one, while the [margin/Risk map](THEORY.md) has determinant J=M_b>0. Its positive global lower bound on a declared boundary box gives a nondegenerate position-boundary communication pair.

Call/Risk can therefore define internal forces while margin/Risk transmit geometric information. This does not make temporal credit assignment uniformly conditioned or reconstruct recovery v from two instantaneous numbers. The next fixed-feature comparison retains both readout choices on identical moving-network trajectories.

The expansion follows from the scalar field definitions and smooth-pasting conditions already proved here; it is not an assumed empirical activation law.
