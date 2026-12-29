# Exact arithmetic runner

This is the current-phase finite verifier in PROTOCOL.json. It performs
the nine registered integer/rational cases A01--A09 in order, once. It
imports no Rust bridge, Memory model, HCSN owner, Cell, or HIA backend.
A04/A05 use hand integer expressions for the explicitly declared four-head
fixtures; they do not count as MemoryCellArtifactV1::predict_q12 calls.
A07 checks ten hand mixture coordinates and cites the separate universal
algebraic proof. A08 checks the registered prepared coefficients; it does
not regenerate a local profile or rerun an old trajectory.

Frozen inputs are the plan commit 350b71d18371f5c654087056c7973e968794068e
and PROTOCOL.json SHA-256
4a1462111105e1c75defaa03e6043bfb51a46de8bc2a24a433ff035cefbc3eef.
Source files are hashed before and after the arithmetic. A case failure
halts subsequent cases and retains attempted/completed identifiers and
the exception. It must not be reported as a successful partial protocol.

From the owned repository root, the intended one-run command is:

    /opt/homebrew/bin/python3 research/cell_federation/memory_router_adapter/verify_arithmetic.py --output /Users/qianqi/hepta-f83-continuation-20261227/hcsn-runs/memory-router-adapter-arithmetic-v1/ARITHMETIC.json

The output directory is prepared before running. The file is published
create-only through a same-directory temporary file, fsync, atomic link,
and directory fsync. A publication failure remains a process failure;
it is not hidden by a mathematically passing report. Existing output
must never be overwritten or treated as permission to rerun.

The verifier reports nine case attempts and successful returns separately.
Its wall/cpu fields cover the arithmetic and final source recheck; they
exclude startup, initial source binding, and final report publication.
The outer process receipt must retain the actual command, complete
stdout/stderr, exit status, and full child wall/user/system cost, together
with the source commit and exact source bytes. These duration scopes
overlap and must not be added. No timing is a training-speed claim.

Source, this plan, and later execution evidence use separate commits.
This arithmetic command does not authorize the proposed Rust bridge or
any additional native/Cell trajectory.
