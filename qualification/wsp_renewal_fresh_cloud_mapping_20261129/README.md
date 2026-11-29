# Four-job private input and complete-world retention mapping

Status: capacity and retention design only. No entropy, world, model evaluation,
Colab allocation, provision deployment, or scientific execution is performed here.
The builder refuses to emit an executable frozen-study input.

## Complete input

The four fixed jobs are fit 11 IID, fit 11 OOD, fit 23 IID and fit 23 OOD.
Each receives one complete original parent gzip, two complete 196-word F64
readouts, and one complete 512-by-32-byte seed table. The parent files are
172526 and 172558 bytes; each readout is 1568 bytes. Standard base64 therefore
uses 256068 or 256112 characters for the four complete objects. These are whole
files embedded in the official private code input, not chunks uploaded through
the 64 KiB control-file route. The complete code remains subject to the original
262144 UTF-8-byte submit limit; the builder checks the final serialized bytes.

The capacity test substitutes zero-filled files of exactly those lengths.
It does not inspect the private models or generate random seeds. Actual file
identity, cohort, all 2048 schedules, and scientific source closure must still
be sealed. One OS draw of 65536 bytes is planned before any model evaluation;
all schedules and their collision checks are sealed before job 1. Each job
receives its exact 16384-byte subset. A master PRNG seed is not substituted.
Schedule verification replay, transport, setup and dependency checking count
toward the fixed job budget.

The compact bootstrap stages complete private inputs and downloads a complete,
SHA-pinned public dependency bundle no larger than 1 MiB. It authenticates the
full bundle, each source/binary member and the entry before invocation. The
future batch entry, runtime numerical preflight and bundle remain unqualified
until independently sealed; this capacity result does not prove those steps
already exist. Draft metadata causes refusal before staging or network.
The real template and exact UTF-8 size must be sealed before the sole entropy
draw; there is no permission to shave seeds or split a parent to fit.

## Exactly 32 declared output files

Declare GROUP_00.zip through GROUP_28.zip, CURRENT_WORLD.bin, MANIFEST.json,
and LEDGER.json from submission. All groups initially contain valid empty ZIPs.
One completed world is indivisible. Group ZIPs use stored entries, ASCII names,
known sizes/CRC, no descriptors/extras/comments/ZIP64 and a fixed timestamp.
The arithmetic kernel matches the actual stdlib ZIP headers independently.

Each world file is at most 32 MiB; each complete group is at most 64 MiB.
Ordered greedy packing uses the fixed world order and exact ZIP byte lengths.
All 29 group files together, including empty ZIP headers, have a 448 MiB cap.
CURRENT has a 32 MiB cap; MANIFEST and LEDGER each have 4 MiB. Thus the declared
retained scientific files have a 488 MiB cap. Another 24 MiB is reserved for
actual stdout/stderr and controller receipts, giving a 512 MiB whole-job bound
below the official explicit 1 GiB collection limit. The default 64 MiB is
insufficient and cannot be silently used. The four-job retained cap is 2 GiB,
with no result-dependent transfer of
unused allowance. Each job also has a fixed 312500-state cap.

A closed greedy group is larger than 64 MiB minus the maximum 32 MiB member
plus its exact header cost. Under the 448 MiB aggregate cap, the conservative
bound produced by the kernel is at most 17 nonempty groups, below 29 available.
Therefore group-slot exhaustion is not a hidden reason to truncate admissible
complete files. Each original file and full archive hash is retained.

## Atomic replacement and failures

CURRENT holds the sole newly serialized world, including a partially written
file if serialization fails. Build a replacement group in a separate owned
temporary file, verify all member bytes/hashes, fsync it, atomically rename it,
and fsync the directory. Durably update the manifest and ledger before clearing
CURRENT. A failed replacement leaves the original group and CURRENT; the
temporary file is only a duplicate and may be removed after that is proved.
Never clear CURRENT solely because a process reports success.

The 512 MiB retained cap is not a working-directory peak. During replacement
another complete group of at most 64 MiB coexists: named scientific data can
reach 552 MiB, or 576 MiB with the full log/receipt reservation. The planned owned-workspace reservation is at least 640 MiB,
also covering bounded source/input/code/log overhead. Runtime installation
and pre-existing platform files are outside that figure and require separate
free-space qualification. Any additional temporary file must be accounted for
before execution, or rejected; the future writer has not yet been implemented
or crash-tested. No guarantee is made for bytes never durably written.

The official runner checks each output stream against 8 MiB by polling, so
arbitrary failed processes can overshoot; that is not a hard truncation proof.
The scientific writer must bound its own log production, and the collector
must charge actual retained bytes. Any overrun remains a study failure and
cannot be hidden by discarding raw logs. In source 30ec7cd, retained verification
iterates artifacts and logs but sums only entries with a name; Colab log entries
do not have that field. This design therefore reserves log space independently
of the adapter artifact-limit check.

## Formal resource and execution identity

The independently qualified new closed profile source is HeptaRuntime
30ec7cd96657644d10e25d3169537df2b2299594, PR 219. Its selector is
research-3600s-128m-v1: maximum artifact 128 MiB, output 8 MiB, wall 3600 s.
Existing legacy-600s-32m-v1 provisions and fingerprints stay unchanged.
These independent private fresh jobs use the general research selector,
not a public-paper identity. The intended per-job scientific CPU/wall limits
are 480/540 seconds and formal wall 600 seconds. No allocation is authorized
by this document alone, and the new release is not claimed deployed.

Official collect releases a job's provision after successful collection.
Therefore this mapping uses four distinct predeclared provisions, not four
runs pretending to share a retained instance. Each job is submitted once.
Unknown, failed or partially completed jobs are not replaced; fixed prefixes
and all actual work remain charged. The whole study is not complete if the
required 2048 worlds or full raw retention fail. It cannot be rescued by
relabeling a smaller completed subset as the original confirmation.

Source contracts: tools/cloud-compute/router/hepta_compute.py,
tools/cloud-compute/colab/{hepta_colab.py,manage_colab.py,remote_runner.py,
account_launcher.py,resource_profiles.py}, at the exact source above.
This draft must be joined with the separately frozen cohort/history,
paired-world kernel, statistical rule and authenticated collection receipts.
