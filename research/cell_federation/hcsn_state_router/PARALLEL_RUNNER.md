# Running the registered two-process HCSN qualification

## Frozen scope

This runner belongs to PARALLEL_PROTOCOL.json (SHA256
`4caea7f7c96a62e85cc5db92c133fd1df6286ae4f1039f15b32892462dc83646`).
It preserves the original fixed N=4/B=2 circuit, 128 transitions, H=2,
D=P=2, Q24 arithmetic, alpha=27/32, the registered manual bias edits,
finite envelope and 1/16 terminal target.

The source package contains all 44 original continuation source files
byte-for-byte, all new process modules, focused controls, and the three
PARALLEL documents. The existing source_package verifier requires every
imported repository Python module to be present. The process qualifier
also explicitly requires the new wire, worker, pool, owner, reference,
identity, trajectory, checks, qualifier and suite modules in the manifest.

A supplied source commit is checked against FROZEN_SOURCE.json. Package
assembly binds every file to its Git bytes and writes a package receipt.
The exact resolved command and package digests are recorded before the
native run. They are reviewed independently before the one finite run.

## One finite invocation

Use a fresh source installation at:

`/home/qian/hepta-f83-state-router-process-20261227-v1/source`

The original reference archive is copied without changing its bytes to
`/home/qian/hepta-f83-state-router-process-20261227-v1/REFERENCE.zip`.
Its SHA256 is
`e064d3b7498271350920fef1d8dadc8add9831a1b54431b42d58bf389dfbfb1a`;
its size is 6,898,702 bytes. It contains the full passing original batch
reference. The earlier five-case suite keeps its failed status.

From the frozen source directory, the following launcher obtains the exact
registered source commit from the independently checked package:

```python
import json
import os
import sys
from pathlib import Path

root = Path("/home/qian/hepta-f83-state-router-process-20261227-v1/source")
manifest = json.loads((root / "FROZEN_SOURCE.json").read_text())
os.chdir(root)
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
os.execv(sys.executable, [
    sys.executable, "-m",
    "tools.hcsn.direct_stem_20261227.hia_renewal.run_state_router_process_suite",
    "--output", str(root.parent / "registered-v1"),
    "--source-commit", manifest["source_commit"],
    "--reference-archive", str(root.parent / "REFERENCE.zip"),
])
```

Run this launcher with `/usr/bin/python3` on x230. There is no retry or
old-reference/Picard recomputation. The resolved command in the execution
receipt, not a guessed Git revision, identifies the actual run.

The order is main, missing response, duplicate identity, response timeout.
The main performs 512 native scalar calls and 256 independent host integer
checks. The three separate failure cases perform two actual scalar calls
each, only in worker 0, for a planned total of 518. Worker 1 does no native
work in these probes. A failed case leaves the remaining cases unattempted.

## Process, clock and storage boundaries

Each case creates two persistent native workers in a fresh case process
session. Each worker has its own native-return prefix. Both workers consume
identified immutable inputs. The owner checks both results and publishes once.

The startup/transition/shutdown boundaries remain 30/2/5 seconds. Every
transition rechecks its deadline when consuming pending frames, after full
validation and retention, and at the final lock-held publication guard.
The fault deadline cannot extend the main transition deadline. These are
checked logical boundaries; operating-system scheduling and storage are
not a hard real-time guarantee.

The outer runner waits at most 600 seconds per case. On failure or timeout
it signals only the fresh session registered as owned for that case, first
TERM and then KILL for any remaining group members, with bounded leader
waits. A missing response or an interrupted native request never means
zero work. Retained prefixes remain authoritative, including unresolved
requests.

Separate bounded files retain the complete semantic shards, parent EVENTS,
IPC events, child COMMANDS/stdout/stderr, NativeReturnPrefix files and
worker/pool result controls. The one-MiB control limit is unchanged.
QUALIFICATION.json references the complete POOL_RESULT.json by bytes and
digest instead of repeating every worker interval in the control record.

## Qualification and accounting

The old 388-entry trace is compared in full under the explicit 65+2
function-identity bijection. Only typed identity fields are normalized.
The old fixed-point enclosures are read with source/parameter/provenance
checks and exact residual arithmetic; no new Cell or exponential is
evaluated by loading them.

The main also requires at least one natural intersection of the two
worker NativeRenewal.step intervals. These intervals include guards and
native-prefix serialization/fsync. Zero observed overlap is a qualification
failure without a retry. Interval overlap does not establish overlapping
native instructions, CPU execution, training acceleration or learned utility.

Case costs include parent phases, worker lifetimes, raw journal work,
source/reference validation and full readbacks. The suite records whole
case-process/log wall time and OS-reaped child CPU. Nested CPU and wall
measurements are not added together. Final publication and process exit
remain covered by the outer durable job receipt.

Development controls, transformed semantic fixtures and readbacks of old
native returns are labelled separately from the new native qualification.
The real cleanup control uses two ordinary waiting Python processes and
does not execute a Cell or contribute an overlap observation.
