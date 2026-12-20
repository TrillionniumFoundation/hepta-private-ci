# Mac/controller normal Colab route: read-only finding

## Result

No ready, already installed Colab control route was identified on the configured Mac/controller aliases in the inspected product locations. Both `mac` and `main` passed normal authenticated host-health checks, but reachability alone does not establish a Colab launcher, SDK environment, account readiness, or ownership of the old ROG task. No process, SDK call, login, authorization, allocation, configuration write, credential-file read, transfer, or replay of an unresolved operation occurred.

The scope is deliberately the configured product locations derived from the normal launcher and previously reviewed fixed-home bootstrap contract. This is not a claim that every file on the Mac was searched.

## Normal observations

1. Normal host_list returned seven configured aliases: ai395, desktop, mac, main, pocket4, rog, x230. The two macOS aliases were `mac` and `main`.
2. Normal host_health returned authenticated=true/reachable=true for both, with SSH invocation roundtrip 91.026708 ms and 91.08187500000001 ms respectively. These are SSH startup/authentication measurements, not ICMP latency or a cloud readiness measurement.
3. Normal reads of the fixed bootstrap through `mac` and normal file_info through `main` returned identical bytes, SHA256, and immutable version `16777232:598293316:4178:1794249829744375399:1794249829744375399`. The two aliases are not evidence of two independent installed control routes.
4. The normal `/Users/qianqi/.local/bin` listing exposed `hepta-kaggle-authorize`. Exact normal file_info calls reported `hepta-compute` and `hepta-colab-account` absent.
5. Exact normal reads reported `/Users/qianqi/.config/hepta-colab/release-map.json` and `/Users/qianqi/.hepta-colab-releases` absent.
6. The existing 181-byte wrapper is exactly:
   `exec /Users/qianqi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/venv/bin/python -I -B /Users/qianqi/.hepta-kaggle-adoption-releases/v1/bootstrap_fixed.py mac-sign "$@"`.
   This is an observed historical authorization wrapper, not an executable recommendation or a prepared task request.
7. The full v1 bootstrap selects home `/Users/qianqi` only for `mac-sign`; all other modes, including `compute` and `adoption`, require `/home/qian-qi`. It also binds the exact release directory, SDK prefix, complete release manifest, isolated interpreter and no-bytecode flags. Calling its compute mode on this Mac would not satisfy its declared host contract. No such call was made.
8. The required SDK `venv` is currently absent: normal file_info of both its pyvenv.cfg and the wrapper's exact executable reports missing `venv`. The SDK directory contains only qualification.stderr, qualification.stdout, source-manifest.json and stage-receipt.json in the observed listing.
9. The historical SDK stage receipt records Python 3.9.6, offline public-fixture qualification and no provider calls or account-credential reads. Its historical status is STAGED_OFFLINE_QUALIFIED_NOT_ACTIVATED. That is neither a current environment observation nor a Colab runtime result. The saved qualification stdout hash matches the saved receipt.
10. The read v1 runtime-files manifest declares 13 files. This investigation fully read the bootstrap, manifest and mac_sign_adoption.py and checked the latter against the manifest; it does not claim a fresh complete 13-file release verification.

## Exact observed source identities

| Normal path | Bytes | SHA256 |
|---|---:|---|
| /Users/qianqi/.local/bin/hepta-kaggle-authorize | 181 | 472985a33c5bc49ac004cd9051deba3fbb48a67e8e3c5bfcc6d664de1663a8d4 |
| /Users/qianqi/.hepta-kaggle-adoption-releases/v1/bootstrap_fixed.py | 4178 | f99eb51cddbc027a7ebbe1d8f1725dae0d187f76d87ee2a8f8f8f2d71053245b |
| /Users/qianqi/.hepta-kaggle-adoption-releases/v1/runtime-files.json | 1264 | a84082f222053580f159e1f0aee46384aa9231b85190c9596596f9a04ab09a15 |
| /Users/qianqi/.hepta-kaggle-adoption-releases/v1/mac_sign_adoption.py | 10430 | b5ddaa97bafd3250405feca9b635005dfdd42aa7f5dba776165acc956c38b753 |
| /Users/qianqi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/stage-receipt.json | 2402 | a69bd30d3865df726a7fc2297f402adee690778f556c116653185f3a3727250f |
| /Users/qianqi/.hepta-kaggle-adoption-releases/sdk-20261109-v1/qualification.stdout | 1781 | b2c5088d87e36c83b1cd6b830b9169234ca1119dd605de0e55ab9e40e1c82ee2 |

## Failed reads and limits

All 22 normal read calls, including 12 tool-error responses, are retained in NORMAL_READ_LEDGER.json. Login-home shorthand was rejected despite the tool-description example. Listing /Users failed on a different account's protected directory; no permission bypass was attempted. Listing the own-home root reached the tool's 10000-entry limit; subsequent reads were confined to the observed fixed product locations. One three-file batch failed atomically because the SDK cfg path was absent; the two regular release files were subsequently read through the same normal API. Returned multiplexing diagnostics were preserved as observations, without changing transport configuration.

The absence results support stopping this fallback investigation. They do not authorize reinstalling dependencies, copying authentication or task ledgers, changing the host guard, signing a new grant, selecting a new unbound runtime, or moving/replaying the existing ROG collect. Its owned/stopped task and already launched status-uncertain reads remain unchanged and must be reconciled under their original identities.

## Scope of independent checks

CHECKS.json contains 18 saved-response identity and literal-contract checks. No prepared source was imported, parsed as AST, executed or tested. The current task only establishes a bounded installation/readiness finding; actual launcher functionality and provider access were not tested.
