# Execution-only amendment after a completed resource refusal

The original fixed-map job 1a24400f864-e37d-cd29 exited 1 at the initial
free-space gate, before creating its output directory or reading scientific
inputs. It made zero LP, model or entropy calls. Its full request and terminal
receipts are retained in INITIAL_RESOURCE_FAILURE.json. This was a known
completed refusal, not an effect-unknown operation.

A subsequent independent read-only probe 1a24405598b-e37d-cd64 found all
relevant paths on device 66306 with 19,121,471,488 free bytes. The prior output
directory remained absent, and the original plan and source hashes matched.
No deletion was performed by this agent or the runtime peer to explain that
change; its external cause is not inferred.

Use a new create-only output scope. All six original scientific/source files
are copied byte for byte. All 25 targets, reused certificate, 24 one-shot
solvers, ordering/selection, margins, budgets, input pins and resource gates
remain unchanged. The current code still enforces 256 MiB initial headroom.
The new plan differs only in its local source paths, execution metadata and
additional provenance pins. No prior scientific result is overwritten.
