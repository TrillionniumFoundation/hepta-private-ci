# HIA source and reader qualification

The science input basis is commit `47054355a2590f50ec247c13a787afa886d7c58c`.
The workflow checks out the actual PR head, records its commit and tree, and
verifies the complete frozen dependency list before executing either group.

This is one non-required qualification entry for PR 8951, a synchronize event
whose previous head is `703718b8808df99c9e36f888d806ea12d1e6aa20`, and run attempt 1.
It does not change required CI, move refs, dispatch jobs or retry a previous run.

## Two independent result groups

- `source_controls`: 81 exact source methods. The frozen selector counts are
  7, 3, 4, 2, 20, 30, 5, 8, 1 and 1.
- `reader_parser`: the five new explicit frame/forecast reader methods.
  This is its first planned qualification, not a repetition of a local run.

Both groups run once, using the original unittest commands in PROTOCOL.json.
Each requires the exact positive test count, unique verbose case records,
all case statuses equal to ok, an unqualified OK summary, and exit code zero.
A zero count, skip, expected failure, error, assertion failure or changed source
fails qualification. The second independent group is still collected if the
first returns a failing test result; there is no automatic retry.

## Inputs and evidence

The runner requires Linux Python 3.12 or newer and Git, already provided by the
selected Ubuntu runner. No package installation or native compiler is scheduled.
The parser objects are newly constructed bytes and are never loaded or executed.
The Matrix methods use temporary Git and data fixtures, not Cargo or HIA builds.

Evidence includes both complete stdout/stderr streams, commands, actual counts,
per-case statuses, exits, elapsed times, Python/Git/image identities, the protocol
and dependency lock. Before and after snapshots bind every tracked Git entry to
its index blob and actual byte identity; compressed manifests, Git status and
the final worktree diff remain available even when a group fails.

Artifacts are uploaded with always(). Runtime results are not claimed by this
source-only submission. Source controls and parser contracts do not establish
the 193-module native production qualification, ownership adoption, performance
or a complete RSI cutover.
