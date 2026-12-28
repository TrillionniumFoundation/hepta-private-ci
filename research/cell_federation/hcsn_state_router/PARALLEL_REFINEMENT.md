# Two-process batch refinement of the finite HCSN circuit

## Scope and immutable reference

This is a separate execution protocol for the already registered N=4, B=2
state-dependent circuit. It preserves H=2, D=P=2, 128 transitions, the original
initial state, 64 updates per Cell, the manual bias schedule, all old-state
read indices and complete old parameter versions. Local functions, Q24
rounding, alpha=27/32, epsilon=5/(4Q) and the 1/16 terminal target are unchanged.

The reference is the **passing atomic-batch integer reference** inside the
Linux continuation archive whose SHA256 is
`e064d3b7498271350920fef1d8dadc8add9831a1b54431b42d58bf389dfbfb1a`.
Its 388-entry logical trace has 631,847 canonical bytes and SHA256
`79d4d164e5ee36ef2630b9503ac0337cdb2722f27498a12e1ed13bfa5d6e5a00`.
It is not the earlier failed serial run. The earlier five-case suite keeps
its failed status. No old reference trajectory or Picard iteration is rerun.

All 44 files of the reference's source package remain byte-identical.
The process path is implemented in new files. Main numerical evaluation
uses the same recorded endpoint functions and the existing HIA renewal ELF.
New native lowering, learned weights and semantic utility are outside this
qualification.

## Why the batch's numerical map is unchanged

At completed transition k, freeze the owner's prestate x^k, staged-or-active
logical version, executed complete old version, and separate value/feature
read vectors. The two updated Cell indices are the same ordered pair as in
the reference. Let the prepared mixed inputs and coefficient words be
`(m_0, theta_0)` and `(m_1, theta_1)`.

Each native renewal is a pure two-coordinate map of its supplied words.
Neither worker can read a newly published coordinate or change the owner's
parameters. Both calls therefore compute the same pair of outputs regardless
of arrival order. After successful verification, placing them at the two
disjoint output coordinates and holding all other coordinates gives exactly
the reference batch result.

This argument depends on freezing the **whole** old parameter version and
both separately stale read vectors. Independently mixing parameter fields,
using a first worker's new result as the second input, or publishing a first
coordinate early would violate the refinement.

The parent independently checks each returned integer domain, the complete
nearest-half-up numerator rule, the separate rounding bound and the existing
physical error interval. Preparation and checking retain the original cell
order. The two child computations can overlap without changing those values.

By induction from the unchanged initial state, every successful batch has
the same state trajectory as the reference, after the explicit version-ID
correspondence below. The existing H/D/P recurrence and finite envelope
therefore apply with exactly the original constants. A failed batch advances
no state clock; termination after poison does not assert further scheduler
coverage or convergence.

## Execution identity and complete comparison

The original HybridContract identity includes `computation="sequential"`.
The new path must use a distinct execution contract rather than describe a
two-process implementation as physically sequential. All mathematical
contract fields stay unchanged.

The new execution identity binds the reference contract and the explicit
process protocol. Functional version identities consequently differ even
when their full parameters are identical. The comparison validates the
old and new identity calculations, complete parameter objects, generation
numbers and parent links, then constructs a unique correspondence.

There are 65 realized main versions, plus the two distinct candidates in the
separate active-anchored admission probe. The latter are also validated
from their complete frozen candidate parameters; they are not silently
dropped because they are absent from the main version registry.

Only explicitly typed identity fields may be normalized by that bijection.
Every state word, old read index, probability word, mixed input, output,
stage verdict, numeric budget and tracking interval remains compared.
An unknown identity, extra field, missing entry or changed parent fails.
The claim is complete logical equality under this declared identity mapping;
raw JSON bytes and raw process-arrival event order are not equal.

## Reusing the independent fixed-point enclosures

The old main reference already retained both endpoint parameter objects,
all 128-step request/return chains and independent continuous residual
enclosures. Reference loading checks the frozen archive/inventory, complete
EVENTS chain, passing qualifier, exact source bytes and parameter identities.

The reused boxes must retain valid Q24 centers, interval domains, the
original 128-step provenance, residual r, radius r/(1-alpha) and the original
1/65536 radius limit. The current parameter identity must equal the box's
identity. Because the numerical functions and parameters are byte-bound to
the same definition, changing only process scheduling does not invalidate
those enclosures.

Loading performs data validation and residual arithmetic only. It does not
evaluate the old reference, recompute an exponential interval, invoke a Cell
or rerun Picard. New main independent expected-value checks are counted
separately: 256 local pair evaluations and 256 independent probability
checks. The original finite-envelope and terminal checks remain active at
every required clock.

## Owner and worker transaction

The parent retains its in-process owner lock throughout preparation,
dispatch, response checking and one publication. Snapshot object identity
remains a local CAS token; serialized snapshots do not grant remote authority.

Each of two persistent child processes has its own native prefix. Requests
bind execution nonce, slot, task clock, logical/executed version identities,
the exact input words and source identity. Both workers acknowledge readiness
before the main batch is dispatched. A result and task-sealed response are
accepted only in the expected per-slot sequence.

Two messages from one worker cannot fill a two-worker quorum. Missing,
duplicated, stale, foreign or oversized responses fail before a partial
batch can publish. After both distinct results pass all numerical checks,
the parent publishes exactly one new immutable state/history record.

Any failure retains the original state, clock, active/staged versions and
histories, publishes poison, and prevents a backend retry. Already performed
native calls are real work and remain in their prefixes. They are not undone.
If termination leaves a request without a returned record, the actual
invocation status remains explicitly uncertain.

There is no claim that a trusted local worker protocol provides Byzantine
remote security. Unsolicited later messages are rejected at the next protocol
boundary; a prior valid two-slot publication is not retroactively rolled back.
The actual implementation must retain and bound every frame and prove that
the registered duplicate control cannot produce a half batch.

## Actual parallel observation and costs

Use the same host's monotonic clock. Each child records the interval from
immediately before NativeRenewal.step to immediately after it returns, and
its process CPU delta. Parent dispatch/receive bounds and clock metadata
are retained. Startup and source verification are excluded from this work
interval but included in complete process/case costs.

For a main batch, observed overlap is

`max(start_0, start_1) < min(end_0, end_1)`.

Qualification requires at least one naturally observed main overlap as
well as every numerical, identity and trace check. Zero observed overlap is
a retained failure of this parallel-observation qualification, with no
retry, padding, sleep or busy work to manufacture a positive result.

The interval includes native guards and native-prefix serialization/fsync.
Its overlap demonstrates overlapping real worker work intervals. It does
not by itself prove overlap of native instructions or CPU execution, and
is not evidence of a training speed advantage.

The main plan performs 512 native scalar calls. Three separate fault probes
perform two genuine scalar returns each, for a planned total of 518.
The probes deliberately inject missing, duplicate-identity and timeout
responses only after worker 0's returned pair. Worker 1 performs no native
call in these probes. Their controlled ordering is excluded from all main
parallel observations. Timeout uses an actually withheld protocol response,
not a sleep or a computation loop.

Every probe must show zero state publications, exact old state/clock/version/
history retention plus poison, no accepted retry, and the actual [2,0]
native prefix counts. Unexpected partial failures are kept with their true
prefixes and unknown work where appropriate. The main and probes are run
once after independent review, in the fixed protocol order.
