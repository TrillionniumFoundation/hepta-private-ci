# Stored-gzip boundary crosscheck

Actual native job `1a2d014b4e4-17916-838` returned exit 0 with complete durable logs. All 14 fixed cases were accounted for: 11 complete byte/JSON checks, two intentionally incomplete retained prefixes and one unsupported-float refusal. Whole RESULT and TRACE bytes were independently recovered and pinned.

The standard-library gzip decoder and an independent stored-block parser recovered all complete source bytes. Physical output was checked at 4 MiB minus one byte, exactly 4 MiB, and 4 MiB plus one byte. Failed prefixes retained separate accepted-logical and physically-written counts and never claimed a complete stream.

This checks the finite storage cases only. It invokes no model, saved trajectory, private scientific input or provider and does not establish a uniform mathematical residual bound. The original IO and stream sources are in the parent directory and are pinned again in CHECKER_INPUT.json. The root proof is in ROOT_ACCEPTANCE.json; the original raw host timestamp is retained separately from the client work date.
