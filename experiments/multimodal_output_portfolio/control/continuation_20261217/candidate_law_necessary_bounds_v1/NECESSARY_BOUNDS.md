# Additional necessary own-law floor bounds (static; no new training)
Sources: T ae8ae423f7811f6b896e9da2039fe07a426b9b0f; codec1e6ede5207f0a41ab642e5d551460e025e1b5f97; W97481871a5e3907985dc8bc9cbfa88364450a4d8; frozen32-floor table9f25a11a0e0d1a8afb095de0cc92a9ab815aa225.
Condition: one complete H2 candidate context has all nine full five-action legal menus, each count positive and summing16, all73 leaves retained, and the same persistent-memory text route. Check these conditions on actual saved records; a process-abort prefix is not a complete tree.
Let k_a be root counts, text a=0, STOP a=4, and x_as the second node's text count after first action a and innovation s. Thus1<=k_a,x_as<=12.
Let q0,q-,q+ be the three fixed memory-text qualities. Directly grouping the original leaf counts gives
A0=64*k4+sum_(a=1..3,s=±)2*k_a*(16-x_as),
B=sum_(a=0..3,s=±)k_a*x_as,
A_s=2*k0*(16-x_0s)+B,
Q_text=(A0*q0+A-*q-+A+*q+)/1024, and A0+A-+A+=1024.
A0 counts root STOP and no-text paths. A_s combines first text s retained through STOP/nontext with final text s after any first branch. No chance probability is dropped.
Since16-x_as>=4, A0>=64*k4+16*(k1+k2+k3)>=112.
Also A_s=32*k0-k0*x_0s+k0*x_0,-s+sum_(a=1..3,t=±)k_a*x_at
>=21*k0+2*(k1+k2+k3)>=27.
These are bounds over positive D16 tables, not a claim that a particular shared network can attain the extremal tables.
Thus Q_text>=1 iff q0=q-=q+=1. This closes a necessary as well as sufficient text condition; the other24 floors and CE remain separate.
Current emitted/target texts have at most63 bytes. A valid unequal string has integer edit distance>=1 and hence1-q>=1/63. A wrong root text forces1-Q_text>=1/576; a wrong ± text forces1-Q_text>=3/7168. These are exact quality gaps, not logit/weight-error bounds.
If STOP is excluded, a mask changes, text is erased on failure, or a different route is used, redo the grouping instead of importing these constants. The current component-quality convention retains valid text on a joint FAIL; its joint reward is separately -1.

For any modality, n_l>=1, sum n_l=1024 and q_l in[0,1] imply
Q>=kappa => mu_canonical>=max(0,1-(1024/73)*(1-kappa)).
Proof:1024*(1-Q)=sum n_l*(1-q_l)>=sum(1-q_l)=73*(1-mu).
An initial payload is retained with probability>=112/1024=7/64; a first-step payload retained without overwrite has probability>=8/1024=1/128; each last-step payload has probability>=1/1024.
The respective necessary payload-quality bounds are max(0,1-(64/7)*(1-kappa)), max(0,1-128*(1-kappa)), max(0,1-1024*(1-kappa)).
Combine identical-payload masses only without double-counting. The accompanying table is an exact rational transform of the already frozen32 thresholds, not a candidate evaluation.

An additional objective ceiling needs only all four modalities requested: a legal STOP count is at most12/16, or zero when STOP is illegal. Therefore P(depth>=1)>=1/4 and P(depth=2)>=1/16.
Fee=10/64+(5/64)*1{depth>=1}+(4/64)*1{depth=2}, so Efee>=23/128. Gross quality<=1 and FAIL reward<=1-fee give eta1 CE<=E[R]<=105/128. The Q32 CE ceiling adds at most2^-33. No exponential or solver evaluation is needed.
The feasible set is nonempty because the accepted baseline attains its own32 floors, and W checks fresh equality before propose. These bounds can reject a particular saved candidate; they do not show that strict improvement or an R8 edit is impossible.
No new model/codec/Core/solver/AST/H/CI/ref operation, parameter choice or acceptance change. Final parent resource/execution review remains separate.
