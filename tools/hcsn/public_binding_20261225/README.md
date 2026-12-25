# Public-source successor for the retained Q30 image

The historical `hia_q30_boundary_20261222/NATIVE_BINDING.json` references the build receipt before public redaction. It correctly fails against the currently published receipt. This directory supplies a separately identified repository-evidence successor for the published bytes. It does not change or reissue the historical binding.

## Evidence identity

`PUBLIC_BINDING.json` uses schema `hepta.hcsn.q30.public-source-successor-binding.v1`. It contains the predecessor file digest, the original receipt digest, the public receipt digest, and the eleven retained source/object/image digests. It contains no issuer artifact ID or `hia://artifacts/` URI.

The verifier pins the complete successor manifest bytes. This is an intentionally fixed snapshot verifier, not a general manifest parser. Changing the contract requires a new reviewed successor and pin. Trust begins with the reviewed repository commit; these hashes do not claim a new issuer signature.

`verify.py` checks all pinned files before executing native code, confirms the public receipt's core, object, and shared-image links, rejects symbolic or hard links, and runs the unchanged frozen qualifier from a temporary byte snapshot. It rechecks the original evidence after execution. No compilation, registry publication, or deployment adoption occurs.

| Item | SHA-256 |
| --- | --- |
| Historical binding, retained unchanged | 1d3525dfb97a7bd0328457bb7aed470bac78ccc54b3faeaaa6d9ca508cf547a9 |
| Pre-redaction receipt digest, historical reference only | 353323656be844c693c418013bf8c93fc9b8fab3c229702d9c1323c2c6dfb640 |
| Published sanitized receipt | c408c02af821ca7a278f4b94ba96e76ddc093b7b7b6d86671af7f7cab017a302 |
| Successor manifest | a6f62430fbdd281fcd2aefe08db50c616b898a483f2a44cfaa8e76709d42f3e2 |
| Retained shared image | 14363bc98a7c2ed344eb53f109b9b5ceb39cba5b2ac866dbfc370b6bd221135c |

## Independent replay on 2026-12-25

The retained Linux x86-64 image was actually loaded and called **28,672 times** on a configured Linux x86-64 CPU host through Hepta Runtime. All integer comparisons, box checks, and binary64 error-envelope checks passed. The original source files and historical binding remained unchanged. This is a new replay, not the previously archived Erlang recheck result.

- `TESTS.json`: 5 test methods, 20 scenarios; 19 fail-closed cases and one accepted public-source case.
- `results/VERIFY_REPORT.json`: new successor verification result and source digests.
- `results/replay/QUALIFICATION.json`: full unchanged-qualifier output and actual environment.
- `results/replay/TRACE.csv.gz`: all sequence steps; digest `07f349da7bd2834c2709786571bd93d46a990cb75434553d9c2e6ea7c46f78ff`.
- `EVIDENCE.json`: public execution scope and the predecessor observation digest.

The negative cases alter each of the twelve source/predecessor files, attempt old-receipt substitution, inject an unissued issuer URI, remove the shared-image entry, add a duplicate schema field, and substitute symbolic/hard links. The historical binding is also run through the frozen qualifier and is rejected before its output directory is created.

The public execution view omits local host aliases and job handles, retains the prior observation's digest, and preserves every reported numerical result. It describes the same retained replay; it is not a new execution or an issuer artifact.

## Reproduce

Use Python 3 standard-library modules on Linux x86-64. No NumPy, PyTorch, or HIA SDK installation is needed for this retained-image replay.

```sh
python3 -B tools/hcsn/public_binding_20261225/test_verify.py
python3 -B tools/hcsn/public_binding_20261225/verify.py --out /absolute/new-output-directory
```

The output directory must not exist; its parent must exist. The frozen qualifier retains its 30-second CPU, 256 MiB address-space, and output-size bounds, and the supervisor enforces a 60-second wall timeout.

## What this closes

A reproducible public-byte identity chain and fresh native replay are now available without restoring private bytes or mislabelling a local record as an issued HIA artifact. The old binding remains rejected. This does not prove an entire HCSN training stack, arbitrary native refinement, model accuracy, or training/energy superiority.
