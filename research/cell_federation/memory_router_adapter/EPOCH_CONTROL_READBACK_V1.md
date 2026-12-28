# Query control readback and failure accounting, V1

These additions implement the already frozen nine-control V2 protocol. They
do not execute its cases, replace the old owner, or change any model, query,
trajectory schedule, gain condition, stopping threshold or call ceiling.

The reader checks every original owned-worker REQUEST/RETURN file, its
canonical request identity and unchanged receipt, the complete context/map
binding, registered independent read ages, and all retained materialized
outputs against those originals. This is file/data verification, with zero
operator replay. Original Rust API journals are read by the previously frozen
inspector; each exact owned PID finish is additionally matched to its retained
builder attempt, including wait4 usage and confirmed completion.

Four bounded raw streams retain the actual owner, model-authority,
input-authority and risk observations. The separate control stream has a
frozen record/byte count. An empty stream is now written as zero bytes;
it is not represented by one blank JSON line. This is needed for the registered
zero-dispatch controls Q03–Q05. The prior support commit remains available;
neither representation has been used in a new actual case.

Setup ledger create requests and returns are recorded separately from fixture
reservations and read-only query observations. Failed observer validation does
not erase a returned actual SQLite snapshot: Q04 has two actual snapshot
returns but only one successful observer return. An unmatched observation or
unread worker status leaves a null remainder, not a zero-computation claim.

For each completed case, fixed actual Rust methods are checked independently
of variable host trajectory work. Q01/Q02 stop at the first registered passing
checkpoint. The actual whole-state publication count determines the matching
worker denominator; Q07 additionally has one real new pair and one genuine old
response replay, and Q08 has one returned pair without any state publication.
The finite record/history checks do not claim learning, useful work, reward
admission, native execution, or parallel speed.

The only existing-source changes in this commit are setup-count observation
and empty-stream representation in epoch_control_support.py. The original
57 model-control files and all new owner/worker/scientific files are unchanged.
