# Out-of-prefix consequence of grouping by past usefulness

Study the already exposed telecom panels from three teacher implementations.
Each has four archived trials of each of the 114 tasks. Include all actions
that can be projected with the same visible-prefix rule; never use target
reward for training. These are 12 replay streams with shared tasks and
different action policies. They are not 12 users.

Keep the previous 12 graph candidates and two exponential layers, learning
rate 1/2. Stream order is scrambled once using a deterministic order of
opaque keys, with no teacher name supplied to the optimization. Use the first
57 sorted task identities to select a single fixed partition of the 12
endpoints into three disjoint groups of four. Enumerate all 5,775 unlabeled
partitions and maximize the sum of off-diagonal weights pointing inside each
group in the 8-task sync model at that time. Tie break by canonical stream index.
This constrains the group count and sizes. Only their membership is learned.
Record the rank of the known teacher partition on this weight sum, pairwise
same-group agreement, adjusted Rand index, and the gap to the second partition.
The rank is descriptive. The labeled streams are not presumed exchangeable.

For the final 57 tasks compare the local distribution, the mean of all
distributions, the previously defined learned soft mixture, the mean over the
four group members, the known teacher membership (diagnostic only), and random
balanced partitions. Give exact random-partition mean squared loss by enumerating
possible triples per receiver. Local and communication clocks keep advancing,
membership does not. The receiver always uses current self and most recent
permitted remote snapshot. Count point-to-point bytes in the second half,
same full graph scoring budget. Include first-half grouping plus second-half
peer scoring in the communication account. Primary requirement: discovered
groups beat local, random and whole-network means on second-half Brier loss
with strictly negative 95% paired task bootstrap differences on each
teacher, without lower average task hit rate than local. No oracle-based
promotion. Give explicit failure conditions. No foundation-model inference.
