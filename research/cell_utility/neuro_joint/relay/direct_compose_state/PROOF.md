# Full state equality via touched rows

Fix the pinned default domain database D. Each table maps distinct
string keys to independently decoded typed records. Start two runs on
this same D and serialize complete records from model_dump with keys
sorted. Define a delta as every (table, key, serialized value) whose
key is new or whose value differs from D. None of the pinned write
methods deletes a table key. Thus equal deltas imply equal serialized
state. Each absent tuple refers to the identical initial record or,
for absent initial keys, absence. Conversely a differing tuple implies
a different final record because the delta omits unchanged records.
Order inside lists matters. No row selection by task label is used.

The overlay maintains insertion order, clones a record at first use
and returns that same object during subsequent uses. New assignments
persist locally. By induction each method observes the same records
as in an independent copy. This reasoning assumes no alias across
initial rows and no hidden writes outside the supplied database.
The pinned source and default decoded JSON have this form. The
program checks a full-copy replay of one deterministic candidate
path per represented write method, comparing all keys including
untouched ones and the ordered error names. It also compares initial
state digests before and after all runs. Rollback snapshots all local
records jointly so even aliases newly introduced by a write among
those records are preserved.

The adapter imports verified public code in an isolated namespace.
It retains the typed models, helper methods and all thirteen decorated
writes. It removes framework registration, regional overrides, logging,
read-only calls, calculator and generic handlers. Typed models use
the same extra-forbid root configuration. Structured arguments are
passed directly to the write methods in recorded order. Only tool
calls paired with the next corresponding response IDs are accepted.
An explicit rejection remains a no-op. Other executed errors can
change state and are included. Compare separately with restoring
each failed call's prior state. An uncaught unexpected error stops
the experiment. No claims about identical tool response strings,
customer policy compliance or the original library's execution
semantics follow from matching database bits.

Use only default initialization tasks with explicit state criteria
and no environment assertions. Exclude unrecognized calls,
non-assistant tools, malformed request/response order and failed
target writes. A valid empty target write sequence tests for an
unchanged state. Candidate exceptions do not invalidate an otherwise
supported primary run. A clean triple additionally requires both
observed and replayed writes free of errors and each archived state
bit reproduced. The archived fact and total checks must match first.
Every confusion suffix has the stored bit followed by the new bit.
The same communication masks are carried across both state variants.
No outcome is used to improve a policy.
