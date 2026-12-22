# Native226 V2 execution freeze

V1 was strictly rejected before native spawn. Its original files and actual failure are retained under historical-v1/ and prior-preflight-v1/. V2 calls one shared parse_cli helper in both metadata qualification and main, and pins the actual added Python dependencies.

Read V2_RUNTIME_QUALIFICATION_20261221_ZH.md, LAUNCHER_V1_TO_V2.patch, run_once_v2.py, runtime/RUNTIME_PINNED_V2.json and runtime/FULL_CLI_METADATA_QUALIFICATION.json. The native source, binary, fixed samples, selected masks, output checker and all science budgets are unchanged.

Only after root final review/authorization:
 /usr/bin/python3.14 -I -S -B -X pycache_prefix=/dev/null run_once_v2.py --execute-frozen-forward-once --expected-freeze-sha256 <actual V2 freeze SHA>

H outer 1 CPU / 512 MiB / 115 s. Create-only execution-v2, fresh admission. No retry, no model calls during this preparation.
