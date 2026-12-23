# Execution history

## Attempt 1: compiler failure before scientific execution

The first frozen input ZIP had SHA256
`0057d3525655b718288c318d8dae935f375488494558386663bf0ffe7cda19a2`.
Rust rejected one unmatched closing brace in the optional `phase` JSON print
format. No native qualification command, independent oracle solve or training
ran. Compile wall time was 4.855926721 seconds, CPU 2.300974 seconds; executor
through retained archive was 5.231679046 seconds.

The full failed source/log archive is retained as `FAILED_BUILD.zip`, SHA256
`b27b33dcb622d4f2f3943adf7e390b3a1cc2e081764fa74ea20c210529a1b38b`.
The correction adds the required format-string closing-brace escape. It
changes no arithmetic, inputs, oracle tolerance, case schedule or acceptance
rule. A separate new frozen bundle is required for attempt 2.
