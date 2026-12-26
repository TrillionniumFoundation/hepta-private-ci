# Typed value owner V3: actual no-run build

The sole frozen desktop Cargo request succeeded. This is a build result; the test binary has not been executed. HIA, model, Actor, DP and training calls remain zero.

- Original job: `1a297493674-d253-28ed`; original key: `wsp601614-real24-value-owner-lib-test-build-20261220-v1`.
- One Cargo dispatch and one successful `build-finished` record. The complete 381,422-byte Cargo stdout and 10,458-byte stderr are retained. Stderr contains one existing dead-code warning for `weight_saved_head_exact::Screen::receipt`; no compiler error.
- Retained ELF: 214,235,480 bytes, SHA-256 `3e5990c783041b7d72e6e4773d564801bcf80c88645e4fb9ec2b683f0a728a55`. It remains in the original remote `build_v1/qualified-lib-tests`. This small evidence package does not contain the ELF. Separate lossless archival retention is pending.
- Source closure before/after: 723 files, 18,497,846 bytes. Twelve-file implementation digest: `9753638303b3a70c6b32fe4ff6b0eca3f22dd20bf3c45ac35f1613cbc08ff678`.
- All 360 immutable dependency archives, eight host/toolchain pins and fourteen preserved files passed their before/after checks. No complete identity claim is made for the expanded dependency or target cache.

## Actual costs

| Scope | CPU seconds | Wall seconds | Memory |
|---|---:|---:|---|
| Cargo wait4, including reaped children | 500.201650 | 330.699785877 | maxrss 5,210,628 KiB |
| Complete cgroup delta, entry through postchecks | 509.864917 | See driver scope | peak 6,583,279,616 bytes |
| Python driver itself | 9.192716920 | 349.110883786 | included in cgroup |

The cgroup CPU delta includes preflight and postchecks; it is not replaced by driver CPU. No newly created cgroup process remained at the final check. The outer durable runtime reported succeeded/exit 0, complete durable output, no truncation and no automatic retry.

## Scope still open

The exact single-test 5-patch owner transaction request remains to be frozen and admitted against this real binary. This build does not validate patch execution, live MCP integration, model improvement or production eligibility. The current live HIA discovery remains unverified; the research F64 ABI is a separate retained path.
