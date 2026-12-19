# Preserved Mac history

The following facts were supplied by ROOT from actual H receipts. This preparation did not independently call H or reread those remote process logs.

Mac v1, job `1a2887d79c4-774e-4d3d`, failed before any command (`commands=[]`, AssertionError, approximately 0.04985 seconds). Its receipt was 872 bytes / SHA256 `ca39f206a48075eaf1cecda7bd3ec509a80a71d0ee0d88e5c5a415db88be6c6d`. A normal diagnostic found two nextest installations; a single PATH ordering fix preserved all identity and resource gates. This was an environment-binding failure, not a Rust test failure.

Mac v2, job `1a28886724d-774e-4db2`, passed eight tool checks, clone (41.433 seconds) and sparse setup. Checkout reached its 180-second deadline and cleanup returned EPERM; the final-diff observation also reached its 30-second deadline with cleanup EPERM. ROOT reported the final receipt as 11,435 bytes / SHA256 `a7c2fabe78036e8cf680e4086b90b3711214d7a100d8263904584cf5574605ba`. Neither `just test` nor `just fmt` was executed. These observations do not prove either affected process group absent at cleanup time.

Later ROOT read-only observation reported `ps` for PID 93100/97896 and `pgrep` for their groups all exit 1 with empty stdout/stderr and zero signals. Its original stdout SHA256 is `a6be5000d92298abf362e1869fa6d96d7d48ab2ebd604fb6943496e2a6560e89`. This is a later observation, not proof that the original cleanup succeeded.

ROOT retained the original failures and restricted subsequent Mac work to read-only observation. This Actions gate is a separate normal execution environment and evidence identity. It does not modify the failed receipts, expand Mac permissions, signal unknown processes, or turn the old attempts into successes.
