# Decision boundary and computation ledger

The experiment is restricted to local public simulation. Each teacher
produced a complete trajectory under a separate simulated conversation.
Archive loading verifies the public input hashes. During selection the
feature extractor receives only the projected action and tool-message
fields needed for local replay. Training labels are read only for
training keys. The caller loads the archive as a whole, so this is a
code-level separation of evaluation logic and not a private test set.
No current held reward, target action, state or communication vocabulary
participates in feature extraction or routing. The equality fields
refer only to the three predictions. The state-confirmed subgroup is
formed after frozen decisions using target replays. Reversing domain
and archive order must produce byte-identical outputs.

Let X contain one row per simulated trajectory, y the binary archive
score, and H = X transpose X + I, b = X transpose y. Minimize half
squared residual plus half squared parameter norm. H is positive
definite since v transpose H v is ||Xv||²+||v||². Every leading
principal minor is positive. The fraction-free elimination computes
successive bordered minors by the determinant identity dividing by
the previous leading minor. Each integer division is checked. Exact
back substitution is verified by H w = b over rational numbers.
All feature products are binary. The explicit row bound keeps each
Gram entry far below 64-bit overflow. Score ordering is by raw output,
ties according to the training-only teacher order. The Brier statistic
is mean squared error after clipping predicted success to [0,1].

The gradient of the same regularized linear readout is H w − b.
Full-batch gradient descent uses the same cached sufficient statistics.
In exact arithmetic its flat-direction contraction factor is at most
1 − 1/trace(H) since the spectrum lies in [1,trace(H)]. At finite
precision report iterations, residual and coefficient distance to
the rational solution. This residual bound alone cannot certify the
ranking of arbitrarily close scores, so evaluate and compare both
policies after freezing their predictions. Count dense shared Gram
and label products separately from integer elimination updates,
rational products and float iteration products. Counts omit data
preparation, allocations, integer digit costs and framework overhead.
This isolates the algebra of one readout. It is not a training
speed measurement or a replacement for deep backpropagation.

Three co-located states can form five partitions. All equal, all
different, or one of three choices of the matched pair. Worst-case
fixed-width identification of a partition needs three bits at an
observer already able to compare the states. It does not allow remote
senders to communicate equality with three bits. For deterministic
independent senders on an arbitrary universe, an exact one-message
sender code must be injective. If two different states mapped to the
same message, fixing the second sender to the first state would give
indistinguishable equal and unequal cases. This lower bound concerns
one-shot exact equality with no side information. Compression with a
known small domain, interaction or approximation has different costs.

The accounting serializes three one-byte metadata fields per sender
for write count, changed records and two error flags. A candidate pair
is comparable on exact equality only with a common pinned database.
Full state messages append a four-byte length and canonical sparse
delta. Digest messages append 32 bytes. Decoding checks equality on
all observed groups and gives no universal equivalence guarantee for
the digest protocol. Each method adds three one-byte decision replies.
The local and parity learners need only the metadata. A preinstalled
leader can omit messages and call one teacher in a separate comparison.
The simulation serializes frames in memory and sends nothing externally.

For G held groups, policy success S and single-leader success L, measure
gain S−L. If each additional candidate costs c in success units and
uplink plus replies cost r per byte, the net change before other
expenses is S−L−2Gc−Br. The zero-byte ceiling for c is (S−L)/(2G).
A nonpositive ceiling precludes a positive net gain at nonnegative
costs under this comparison. Against a matched three-call baseline,
replace 2Gc with zero and B with the byte difference. All these are
conditional cost scenarios, without evidence of revenue or consent.
The offline label oracle provides an upper bound in this fixed
single-trajectory choice class. Each task contributes four dependent
ordinal comparisons. Task contrasts record wins, losses, minimum and
maximum differences and their sum. No independence of trials is used.
