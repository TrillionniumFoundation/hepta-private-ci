# Frozen single-run interface

The existing owner accepts exactly five request fields: `schema`, `source_root`, `protocol_sha256`, `inputs`, `output`. The schema is `hepta-single-python-owned-request-v1`; `inputs` names the fixed 57-byte public manifest and `output` must be a new directory.

Invocation: the admitted primary Python with `-B`, `owned_process.py`, the exact request path and its whole SHA-256. The launcher is bound to CPU 5; the owner limits each numerical pool to one thread and selects the only admitted CPU. The inherited CPU hard limit must permit the unchanged owner's 120/125 child setup; the scientific entry immediately establishes the stricter 5/7 limit. This does not change the protocol's 5 CPU / 8 cooperative wall body acceptance or 10 CPU / 15 whole wall owner acceptance.

The launcher first creates a durable one-run claim, then waits for this owner with `wait4`. It never relaunches an unknown invocation. The owner reports reaping, ECHILD cleanup, complete archive hashes and its final status. A scientific COMPLETE result alone does not replace these gates.

All operational paths and the exact request/launcher are retained in the private actual package, not supplied by a caller as scientific data. No execution has started at source freeze. The final request and launcher require the parent's explicit final GO.
