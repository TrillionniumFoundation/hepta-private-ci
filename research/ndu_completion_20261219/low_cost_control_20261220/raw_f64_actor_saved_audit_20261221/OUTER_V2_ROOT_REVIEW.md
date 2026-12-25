# Raw96 R2 saved-audit owner review

The four independent audit sources were already published at 85551c03e93537aa891f532d97119e3cdbfc6f13. This publication adds the dedicated outer execution owner and preserves the unexecuted v1 candidate.

Root read all 246 lines of audit_outer_v2.py, the protocol and manifest. The v1 logging callback could raise during process cleanup. V2 records events in memory before I/O, latches write/flush/fsync errors, checks after prepare and launch, continues owned cleanup on failure, then evaluates success only after the final event and explicit journal close. All saved errors remain available.

The outer verifies the immutable archive and exact 1,138-member inventory, rejects unsafe paths and links, uses a fresh directory, and rereads every extracted member. It imports only the previously fixed ownership helper. The only child performs a saved-byte mathematical/ABI/custody audit; it does not compile or execute scientific kernels or models. Its actual wait, kernel terminal, owned cleanup and final ECHILD are required separately from successful JSON results. The original HeptaRuntime terminal must still be collected.

This is source review and publication, not an audit result. The 300-second child wait excludes unpacking and final I/O; the complete outer job has a separate 600-second supervisor limit. No timing, model quality or universal action-equivalence claim follows from this review.
