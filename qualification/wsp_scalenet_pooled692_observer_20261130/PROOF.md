# Observing the original pooled representation

## Purpose and source boundary

The existing model computes a real pooled vector \(u\in\mathbb R^{692}\), then
returns \(H=uP\), with \(P\in\mathbb R^{692\times64}\). Recovering the original
\(u\) from \(H\) is not justified: the nullspace of the fixed projection can
contain distinctions needed by a different affine readout. This helper observes
the original function while it executes. It does not invert the projection,
replace the function, or invoke the encoder a second time.

The actual owner must authenticate the full original class, checkpoint,
preprocessed input arrays, masks, index sets, numerical profile and source
namespace. The helper authenticates only object/code identity within that
already trusted process. Manufactured CPU results are not authentication of
private inputs or qualification of a GPU implementation.

## Observation contract

Python's return profiling event exposes the original frame's local variable
'w' and its returned tensor. The observer requires that the frame's code object
is exactly the declared original 'feat' code, 'self' is the fixed model, 'j'
and every index word match the frozen view-major chunks of at most 32, and the
return shapes are respectively (batch,692) and (batch,64). It copies both finite
F32 arrays and the index words, hashes them, and calls a synchronous
owner-authenticated serialization sink before the original call returns to
the qualified feature-cache helper.

The cache helper still calls the original collect twice. Its first pass calls
the original encoder and stock head. Its second pass supplies the captured H
words to the same stock head. Consequently the observer should see only the
first-pass original encoder frames. A missing/extra/recursive/out-of-order
source call prevents successful qualification.

The observer owns no model invocation. This statement covers its source, not
arbitrary Python supplied as a sink. A callback is not sandboxed; the execution
owner must bind the actual sink source and count all its work.

## Restoration and incomplete work

The current thread must have no profiler, and the default thread profiler must
also be absent. A foreign profiler is refused without replacement. The original
'feat' method is not changed by the observer; the separately qualified cache
helper temporarily taps it and restores the original instance attribute state.

On exit the observer restores the prior profiler, records attempted source
calls, return events, copied records and sink acknowledgements, and refuses a
nominally successful incomplete plan. CPython may disable a profile callback
after its exception; this is retained as an observed fact and is not treated
as a completed qualification. A failing sink can leave a complete copied record
without an acknowledgement. An acknowledgement is not durability proof; the
actual sink must synchronously create and fsync its artifact.

SIGKILL, device failure, or a failure during array copying/serialization may
lose the current incomplete chunk. Already sealed chunks and the original
attempt remain evidence; none is silently rerun or replaced.

## Required actual qualification before use

Use the original fixed TRAIN, DEV and previously examined held indices, in
the same chunk32 order and numerical profile. Compare every newly returned H
and normalized embedding word against the prior sealed original cache. Replay
each captured U through the same fixed P with the same chunk shape; count every
projection matmul separately and compare every result word to the actual
original H. This is an empirical equality qualification for the frozen inputs
and runtime, not a theorem of arbitrary library scheduling.

Two parents require 1,268 original encoder calls and 40,288 encoder rows across
these three splits, plus 1,268 capture heads, 1,268 cached replay heads, and
1,268 separate projection matmuls. No gradient, fitting, candidate construction,
ranking, or new random world is part of that capture protocol. This document
does not launch that actual qualification.

## Manufactured controls

One CPU execution covers: the original return observer composed with the
qualified cache helper and an unobserved comparison; a failure after the second
copied pooled return with retained prefix and full restoration; refusal of
wrong indices before the toy body, a foreign profiler, and an unrelated
function. The toy uses matching tensor dimensions and unequal view lengths,
with no actual checkpoint or data. Its deterministic toy forwards are counted
separately and must not be reported as zero computational work.
