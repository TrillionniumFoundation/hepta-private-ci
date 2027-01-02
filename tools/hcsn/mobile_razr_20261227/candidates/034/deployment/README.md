# Candidate 034 deployment preparation and actual HOST verification

This stage follows candidate 034 build/sign verification published at commit
`1124d4a1061c5923129bb6db94eef96919fb2c94`. It adds the frozen normal installer,
the actual recovery handoff, and the two existing business controller routes
adapted to the signed 034 product. It contains source and HOST verification
receipts. It does not establish phone installation or business completion.

## Exact signed product and deployment boundary

The product is `org.trillionnium.hepta.local`, versionCode `568766034`,
versionName `0.568766034.0-hcsn-local-bg`. The signed APK is 110240416 bytes,
SHA256 `d44366f7868c5c4689ac108cf4c5f6eaa2a4e0eca3d92bcf8f7205ccae63094f`.
Its actual HOST path remains
`/home/qq/hepta-razr-7981e29f-unified034-r1/release568766034-r1/sign-r1/hepta-local-0.568766034.0-hcsn-local-bg.apk`.
The APK, old checkpoints and duplicate binary packages are not copied into this publication.

The installer preserves the original 032 live phone idle, accessibility,
component, boot, UID, display, source and installation checks. Its source audit
records 37 functions, 31 unchanged AST bodies and six explicitly adapted
functions. The completed recovery input is the actual r4 archive, SHA256
`676c4208bb5a58e081eb9b464f750689f4ef76594adcd83984c0b8b9a72a1b88`.
The installer re-executes the frozen r4 pure HOST verifier, SHA256
`ff526b44a340189091f0f2862c57b4980f5211db2128d61ecf3ca0e9c73d87aa`.
Recovery evidence never replaces fresh device guards.

`installer-check-only.json` is the actual successful check-only invocation.
The later `preflight034-r1` phone attempt stopped before installation with
`A11Y_HEPTA_NOT_ENABLED`. Inspection established equivalent duplicate Moto
accessibility component aliases at that moment, while the original Hepta
service was bound. Any subsequent device or service changes require new
observations; the HOST qualification here does not claim current binding.

## Two preserved business routes

| Route | Target | Runtime profile | Compute | User |
| --- | --- | --- | --- | --- |
| Notes | `com.philkes.notallyx` | `hepta-leased-stem-htp-fp32-f64-state316-notally` | NPU / HTP316 | 10 |
| Flight search | `ctrip.android.view` | `hepta-hcsn-razr-edit1-gles` | GPU / GLES | 10 |

`migrate_business_routes034.py` consumes the actual corresponding 032 business
controllers, not only the generic factory. It preserves the fixed wireless
transport, original UI guards, model/native payloads, receipt ABI and workflow
validators. The Ctrip route keeps its exact-product 30000 ms preparation
envelope. Other mismatched products, targets, users or missing runtime handoffs
retain the original 21500 ms envelope. The Notes route keeps its own original
envelope. The source-preservation receipts identify each original input and
every permitted replacement.

`proof_projection034.py` first executes the canonical actual 034 gate. It
preserves all original proof fields and adds only factory convenience references
and the signature verifier record derived from the actual successful signer
receipt. The projection does not create a new installation, task or action
authorization.

`business-controller-host-qualification.json` records actual rechecks of
53 Notes files and 54 Ctrip files; complete binding acceptance; wrong APK and
changed frozen-proof rejection; eight preparation-envelope cases per route;
separate ABI acceptance and cross-ABI/user-zero rejection. The qualification
does not execute the controller and creates no phone sessions.
`business-fresh-session-cli.json` contains exact separate create/capture/release
argv. `<ROOT_TASK_INSTRUCTION>` is an explicit placeholder for the caller's
actual test instruction. Existing sessions must not be reused.

## Reproduction and retained dependency closure

All scripts use the exact existing HOST materials and absolute references under
`/home/qq`. The final installer source is frozen by the actual INSTALL-BINDING;
copying a script to another directory does not silently change that binding.
The generator source, final source delta and source manifest provide the
reviewable construction. The complete actual HOST runtime trees and immutable
receipts remain at `/home/qq/hepta-razr-7981e29f-unified034-r1`.

The final retention collector re-executed the frozen installer `validate()`,
allowing only the exact two existing Android SDK certificate/metadata commands.
It combined actual read dependencies with the original build gate and both
business route manifests. The closure contains 3760 files, 2352811300 logical
bytes, with no deletion or phone operation. The complete 941572-byte manifest is
`retention-r2/FINAL-SCHEME-REQUIRED-HOST-FILES.json`, SHA256
`e77daec871a9beaa29faba3d661775635947b92a8a2271fbd006f93568fb79d6`.
The small summary is included here. Historical files named by this closure
remain required for the current fixed verification chain. Future installation
and business session evidence must be included before final cleanup.

This publication performs no device installation, app operation, physical
screen input, model training, or GitHub publication by itself. The separate
root operator owns serialized device execution and final measured acceptance.
