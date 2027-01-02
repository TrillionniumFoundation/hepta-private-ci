# AuthBus V6: explicit test macro binding after actual compilation failure

V4 run53280778253/job165002768699 completed with TEST exit101, before any test ran.
All27 E0659 diagnostics concern assert_eq imported through use super::* while
the parent explicitly imports pretty_assertions. V6 adds the same explicit macro import
to the child. No dependency, fixture, assertion expression or production behavior changes.

The full original V4 ZIP is retained in Library:
libfile_fde3_f-850048d907e48191b90945a57dbfc836_8da960a3c0b48191a74898256d846263
8894686 bytes / b5dd2d7b1d420c4a4947f357f6c70f479a8ffe03e10e77e3404ed517a6b8abce.
Original failure, complete log and minimal source delta are in Git blob
11d20d81505a02eb6b9936f1c9fd71859f0f2b7a. Original V4 remains failed.
The new full six-postimage source packet is d26fa8e034849c65fcfdf916e9fab9cdbd5a1efd.
The one-line correction is commit d58aaa8d6e39c9d367daa4268e0426d1a91a5725.

RUN_VALIDATION.py, validation_io.py, validation_process.py and validation_effects.py
are exact reviewed V4 bytes. V6 changes the target test-source pin, namespace and
prior-failure records, plus corresponding workflow and marker bindings.
Original full main554 and all27 build guards remain fixed.
Both absent baseline files are still proven absent before exclusive staging.

The normal commands remain:
1. just test --locked -p codex-hepta-authbus
2. just fix --locked -p codex-hepta-authbus
3. just fmt

Original nextest retries=1, test selection, scoped FIX and actual dirty-path FMT remain.
Work2400s, TEST1800s/FIX480s/FMT120s, per-process AS8GiB, 16GiB disk floor,
stream32MiB/evidence64MiB/final reserve2MiB and cleanup/retention limits are unchanged.
No credential, account, security policy or toolchain change is included.

Sources are staged without a marker. Root joins full controls and six postimages to
the accepted source commit, then creates one exact marker. Push/attempt1 are required.
New TEST success qualifies only tested_source_state; FIX/FMT bytes do not inherit it.
V5 fixture/binary validation remains independent. This AuthBus run does not qualify
the generation model, real net-cost portfolio or global neural weights.
Before the new actual finishes this is a source correction, not a successful compile.
