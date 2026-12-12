# Extension to the continuous finite corridor with an escape state

The half-line theorem can also be proved for the continuous finite-domain
process corresponding to the numerical cap, with an explicit estimate that
distinguishes the two exit sides. A two-sided survival estimate alone is
insufficient; the missing exit-side argument is supplied here.

## 1. Domain and law

An active cell now lives in \((b(t),b(t)+L)\). The lower exit triggers the
same deterministic refractory delay and fixed physical reset \(a\); the
upper exit enters an absorbing escape state. Escape has zero C/R
observation, as in the implementation. Assume

\[
 B_+-B_-<L,\qquad B_+<a<B_-+L.
 \tag{F1}
\]

Thus reset is uniformly inside all candidate corridors and any two
corridors in the boundary box have a nonempty intersection. The original
active law is supported inside its original corridor. The candidate
boundaries have the same initial value, so this physical initial law is
admissible for both. No uniform initial gap is needed for uniqueness.

The current parameters satisfy (F1): boundary span \(.4\), \(L=2\),
lower reset margin at least \(.25\), and upper reset margin at least
\(2-.65=1.35\). The Call and risk remain the declared **half-line
frozen-QVI analytic observations**, restricted to the finite corridor;
they are not identified with values of a new finite-corridor QVI.

## 2. An exit-side stability lemma

Compare candidate walls \(b_1,b_2\) on a cohort interval of duration
\(u\), with speed at most \(M\) and
\(\varepsilon=\|b_1-b_2\|_\infty\). Set
\(b^- =\min(b_1,b_2)\), \(b^+ =\max(b_1,b_2)\). Define

\[
 I_\cap(t)=(b^+(t),b^-(t)+L),\qquad
 I_\cup(t)=(b^-(t),b^+(t)+L).
\]

On the same physical Brownian path, their first exit times obey
\(T_\cap\leq T_i\leq T_\cup\). The two-sided form of
Borovkov–Novikov's Theorem 1 gives

\[
 \mathbb P(T_\cap\leq u<T_\cup)
 \leq\varepsilon k_2(u),\qquad
 k_2(u)=A_2+B_2u^{-1/2},
\]

\[
 A_2=\frac{5(|\mu|+M)}{\sigma^2},\qquad B_2=\frac4\sigma.
 \tag{F2}
\]

This controls survival disagreement. To control exit type, condition at
\(T_\cap\). If the intersection is exited through its lower wall, the
position relative to the union's lower wall is at most \(\varepsilon\).
Any candidate upper wall lies at relative distance at least \(L\) from
that union lower wall. Thus for any candidate to exit through its upper
wall, the relative process must reach \(L\) before reaching zero. Its
drift is bounded above by \(c_-=\max(\mu+M,0)\).

For constant positive drift \(c\), volatility \(\sigma\), and initial
margin \(y\), the probability of reaching \(L\) before zero is

\[
 h_c(y)=\frac{1-e^{-2cy/\sigma^2}}{1-e^{-2cL/\sigma^2}}
 \leq\eta(c,L)y,
 \qquad
 \eta(c,L)=\frac{2c}{\sigma^2(1-e^{-2cL/\sigma^2})}.
\]

At \(c=0\), define \(\eta(0,L)=1/L\). This formula follows directly
from solving \(Dh''+ch'=0\) with endpoints \(0,1\). A time-dependent
drift bounded above by \(c\) is dominated by this constant-drift process
under the same Brownian path, so its probability is no larger.

If the intersection is first exited through its upper wall, use distance
from the union upper wall instead. Its drift is bounded above by
\(c_+=\max(M-\mu,0)\), and reaching any candidate lower wall requires
that distance to reach at least \(L\) before zero. The strong Markov
property at \(T_\cap\) therefore bounds the probability of any candidate
eventually exiting through the opposite side by

\[
 \varepsilon\eta_* ,\qquad
 \eta_* =\max\{\eta(c_-,L),\eta(c_+,L)\}.
 \tag{F3}
\]

This bound does not presume the union and intersection exit through the
same side. It explicitly controls the exceptional side-switching paths.

Let \(F_i^-(u)\) be the CDF of **lower exit before upper exit**, with
mass at infinity when the lower exit never occurs. If these two lower-exit
indicators disagree, either \(T_\cap\leq u<T_\cup\), covered by
(F2), or both candidate exits have happened by \(u\) and a candidate has
exited through the side opposite the intersection's first exit, covered
by (F3). Consequently

\[
 \boxed{|F_1^-(u)-F_2^-(u)|
 \leq\varepsilon k_-(u),\qquad
 k_-(u)=A_2+\eta_*+B_2u^{-1/2}.}
 \tag{F4}
\]

The same coupling bounds the probability that the two lower-exit
indicators disagree. An analogous upper-exit statement follows if needed.
The estimate is uniform in the admissible physical cohort starting
position, including positions close to a wall at a proof restart.

## 3. Bounded field and age estimates

On a finite corridor, the active Call has bound
\(M_C=C(L)/S_C\) and physical boundary Lipschitz constant
\(L_{C,b}=\ell_C\). The normalized active risk has bound one and the
same finite \(L_{R,b}\) used in the half-line proof.

For either active field with constants \((M_F,L_{F,b})\), common
survivors contribute at most \(L_{F,b}\varepsilon\); survival
disagreement contributes at most \(M_F k_2(u)\varepsilon\). The age
contribution is integrated against the lower-exit CDF. Substituting (F4)
into the same Stieltjes calculation gives

\[
 |\Delta\text{cohort observation}|
 \leq\varepsilon\left[
 L_{F,b}+L_{G,b}+M_F k_2(u)+M_G k_-(u)
                   +L_{G,s}\int_0^u k_-(v)\,dv\right].
\]

On a window \(h<\tau\), the common birth measure again has mass at
most one, now reduced by any initially escaped mass. Define

\[
 J_2(h)=A_2h+2B_2\sqrt h,\quad
 J_-(h)=(A_2+\eta_*)h+2B_2\sqrt h,
\]

\[
 K_-(h)=\frac{A_2+\eta_*}{2}h^2
                          +\frac{4B_2}{3}h^{3/2}.
\]

The integrated full observation bound is

\[
 \int_0^h|m_F^1-m_F^2|\,dt
 \leq\varepsilon E_F^{\rm corridor}(h),
\]

\[
 E_F^{\rm corridor}(h)=
 (L_{F,b}+2L_{G,b})h+M_FJ_2(h)+M_GJ_-(h)+L_{G,s}K_-(h).
 \tag{F5}
\]

This is \(O(\sqrt h)\). Replace \(E_C,E_R\) in the half-line
contraction coefficient by (F5); it again tends to zero for every finite
choice of weights. Variation of constants preserves the boundary box and
speed bound exactly as before. Iterating these fixed-length windows gives
global uniqueness and existence for the continuous finite-corridor
regenerative law with escape.

## 4. Event rate, numerical limit, and remaining limits

Strict delay still bounds the number of firing events per path; escape can
only reduce this count. Under a positive-gap original initialization, the
lower-exit firing measure is dominated cohortwise by the half-line
first-lower-hit measure, whose density was bounded in the main proof.
Hence its firing flux is bounded on every finite horizon as well.

This closes the continuous finite-cap forward-law well-posedness question
under (F1), including the actual exit-side distinction. It does not prove
that the specific centered-FV, deterministic age queue, spline deposition,
and time step converge to that continuous law. It also does not erase the
physical difference between a finite corridor with escape and the half-line
model. Those numerical and modeling questions remain separate.
