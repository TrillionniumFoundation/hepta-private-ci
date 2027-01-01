# Exact rational values to the native unsigned fee gate

Let L be a justified candidate lower value, U a justified baseline upper value,
and C >= 0 the upper bound on the candidate's incremental fee. All three must
use the same utility unit and payment clock. Require exact Fractions, positive
exact scale S, and common exact shift M.

The pre-setup use is L = G_root, U = 0, C = E_upper. For the same strictly
increasing H and common setup invoice/rate, G_root > E_upper implies positive
net utility difference. Other selector costs still need their actual operator.
A unit string and phase label do not establish these external premises.

Define l=floor(S(L+M)), u=ceil(S(U+M)), c=ceil(SC). All exact scaled values and
resulting words must lie in [0,2^64-1]. Out-of-range values are refused; there is
no saturation, modular conversion of utility, or floating JSON conversion.

Set e_l=S(L+M)-l, e_u=u-S(U+M), e_c=c-SC. Each lies in [0,1), and
l-u-c = S(L-U-C) - (e_l+e_u+e_c).
Thus l>u+c implies L-U-C>0. If S(L-U-C)>=3 the gate must pass.
The sufficient constant 3 is sharp uniformly: S=1, M=0, L=3-epsilon,
U=C=epsilon, 0<epsilon<1/3 gives (l,u,c)=(2,1,1), refusal and exact surplus
3-3*epsilon. Refusal does not prove a nonpositive real surplus.

The existing HIA body returns (l>u) and ((l-u modulo 2^64)>c).
If l<=u, l>u+c is false because c>=0. If l>u, subtraction cannot wrap and
the second comparison is exactly l-u>c. The native expression therefore
equals the unbounded-integer predicate for every u64 triple, including when
u+c exceeds 2^64-1. The program never needs to add u+c.

This algebra joins the native artifact's separately checked encoding and
lowering-refinement evidence. The adapter performs no native execution,
artifact validation, model admission or deployment.

Before serialization and return checking, every packet is rederived from its
exact inputs. Words must be exact int, never bool or float; rational fields
must be exact Fraction. Inconsistent packets are rejected even when ordinary
Python numeric equality would equate a float with an integer.

Workloads retain exact JSON integer decimal tokens and obey the 65,536-byte
complete UTF-8 cap. Evidence also stores decimal strings. Consumers must
preserve integer precision; a JavaScript Number round trip above 2^53 violates
the contract. Return checking requires one actual Boolean and equality to
the integer reference; native execution identity and actual tariffs remain
separate obligations.

The fixed qualification menu contains 16 ordinary conversions, 12 input
refusals and 9 packet/return/workload refusals. Manually declared words and
Booleans cover u64 boundaries, 2^53+1, negative shifted values, fee reversal,
the sharp rounding example, inconsistent packets and complete byte limits.
There are no H, model, provider or native-executor calls in this qualifier.
