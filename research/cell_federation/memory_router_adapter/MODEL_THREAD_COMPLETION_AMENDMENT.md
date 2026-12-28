# Thread completion and M11 interpretation amendment

No control or model call was executed using the earlier finish implementation.
The c0cb027 version remains in Git and in its frozen source diff.

Independent review found that the unknown-completion branch wrote through the
shared Control event journal after its finite join budget. An unfinished thread
could still hold that journal mutex, preventing the caller from reaching its
unknown-result path. The amendment marks unresolved threads and publishes only
a separate create-only THREAD_COMPLETION_UNKNOWN.json on that branch. It does
not take the shared journal, owner, builder or registry locks and does not read
the still-changing worker result/error dictionaries as complete observations.
It retains the main-thread enclosing exception, join observations and thread
names, leaves the journal unsealed, and raises to stop later cases. Regular
shared-journal completion is used only after all started threads have finished.
Filesystem publication remains an I/O operation; no hard real-time I/O promise
is made by the finite thread join budget.

M11 deliberately selects the old source-A parameter version after its
revocation. The combined authority guard also retains source A through the
already-used state lineage, so this is not an independently isolated test of
the old-parameter check. The explicit M11 result now records that overlap.
M12 separately demonstrates that source A remains required after it leaves the
parameter-age window. Neither test erases state or reopens source authority.

The original scientific functions, sixteen-case order, thresholds and maximum
66 Rust children / 297 public methods / 50 predictions / 42 host pairs remain
unchanged. This source amendment adds no numerical sample or execution.
