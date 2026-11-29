# Revision 2 before any real-model execution

The original protocol at commit 3a3655e8 was not executed.
Its SHA256 is 8bcae4f02be5a6f8626728de4329cd78b67431ffe5b758e9f8b7d8d61c741ed6.
Revision 2 supersedes that unexecuted protocol; the original remains in Git.

Independent static review found that the exception handler could append
FAILURE.json to a pre-existing successful output directory after mkdir
refused it. Revision 2 records exclusive creation and the directory inode,
then writes failure records only for the directory owned by that invocation.
A preflight error or refused existing directory must leave older evidence
byte-identical.

The revision also counts geometry calls and scalar iterations, promotion
construction, exact radius checks, hidden SVD work, old-policy Q sweeps and
input-loader calls alongside the original forward/DP counters.
Owned failures retain partial work and elapsed CPU/wall time. The CPU clock
now includes preflight; checks occur inside the occupied-node loop and
before/after SVD. This remains a cooperative cap; external process limits
are required to interrupt an in-flight NumPy operation.

The candidate families, target ranking, margins, radius, parent identities,
GEN slices, full-DAG payoff, and no-adoption scope do not change.
No real checkpoint experiment had run when this amendment was created.
Bounded CI controls are separate from five-parent evaluation.
