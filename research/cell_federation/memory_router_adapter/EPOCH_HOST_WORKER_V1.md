# Synchronous host Cell boundary for the first query owner

This new worker executes the already frozen HCSN exact_integer_step function.
It does not call HIA, a remote service, a child process or an asynchronous
callback. A claimed worker has one continuing private owner token across all
query contexts and retains every attempted request, returned pair and issued
response. Its 512-attempt limit is global to that worker, not per query.

A successful response is the exact private object issued by that worker for
the exact PairRequest object. Its full identity includes the context, fixed
map, origin, input scope, local and global clocks, slot, old state, materialized
value/feature vectors, mixed input and actual local coefficients. Public JSON,
a copied response, an old-context response or matching numbers alone cannot
satisfy ownership. Requests and original returned receipts have create-only
files; original exceptions and any failure-publication exception are retained
separately.

Quiescence is established by this specific synchronous implementation: the
calling thread has returned/unwound from its only governed operation, and its
nonblocking owner lock check sees no outstanding operation. This is not trust
in a boolean from an arbitrary remote backend. The epoch owner will require
the exact worker type and private claim. The worker's failed state is never
cleared by query entry.

The surrounding step acquires both input and model dispatch tokens before
entering the worker. It attempts both completion records independently and
preserves a primary failure if completion recording also fails. Unknown
completion or failed authority recording refuses publication. The actual
pair is checked against the complete Q24 half-up profile and the separately
proved mixed-input physical bound 5/(4Q).

Host integer pair invocation counts, routing/exponential work, repeated
verification arithmetic, SQLite observations, evidence I/O and complete owner
costs are distinct. The worker's receipt measures through return construction;
outer method and process measurements must include final publication and
cleanup. No native-call, parallel-speed or training-quality claim follows from
this worker.

No new worker execution, model call or control is performed by this source
commit. An actual native or process-backed epoch worker needs a separate
reviewed completion/refinement contract and finite execution protocol.
