# Qualification timeout retention: actual integration

The three source files are now applied in Git commit `226365e3f3b20dcc6547acce5037250bc201cade` (`source_git_applied=true`). The original `DELIVERY_RECEIPT.json` and original README retain `source_git_applied=false`, which accurately describes the earlier packaging time. They have not been rewritten.

The original finite helper run ended with three PASS and one FAIL, exit 1. T04 expected `IsADirectoryError`, whereas create-only `xb` correctly raised `FileExistsError` / errno 17. The production helper retained the original timeout, both raw output streams and the secondary error. A separately approved read-only successor checked those same bytes and passed without rerunning a child or model. This is not four first-attempt passes.

The unchanged handoff ZIP contains both original source/evidence and independent-review ZIPs, and preserves the source patch, all original process results and directory identities, and the independent readbacks. The original 1,800-second body timeout remains unchanged. No old body or 45-case qualification was replayed. Source Git integration is separate from the nine native-bridge I/O controls.
