# Original local rate qualification and public reproduction package

The original local CPU invocation passed 753 checks across 13 rate proposals and 8 cost-sensitivity cases, with 12 expected refusals. Its RESULT SHA256 is `5e6ebfac9e782356a1d22b668e4d3915d337ea5ea695ec1ae52e356b915f6c30`. RECEIPT.json, execution records and every scientific file retain their original bytes. Publication packaging performed no scientific rerun.

## Two distinct input identities

The actual run used input manifest `4c205e66d10bb93dd108cfc358c29cd4124617fcdddb9e833ae48afdb273eca1` and protocol `f66c6801c9276bead72f5afda72a7925435df92a92a47c1d3848e2e7c445fe05`. Those two original environment metadata files contain configured device aliases and are retained only in the separately preserved private original archive. All 11 original input hashes and sizes remain public in `../provenance/PUBLIC_REPRODUCTION_MAPPING.json`.

The public metadata was created after execution: it removes those aliases, labels its post-execution provenance, and updates the manifest's protocol binding. All mathematical sources, cases, reference inputs and numerical gates are identical to the actual run. The public reproduction manifest is `eb819da87abf6185b108a6357e1a9e6d3cc0ce516d408de7d66ed362e587c508`; its protocol is `fb82b99d92fb84f67f14a90871cd5ee5d8f8cafe5f220ee3a22aa2115c6bcecb`. This public metadata version has not been executed. Original RESULT, INPUT_IDENTITIES and CALLS continue to bind the original execution identities.

## Archive contents

`public_reproduction_and_science.tar.gz` has 118 members: 11 public reproduction inputs (9 unchanged original inputs and 2 derived metadata files), all 103 original scientific files, and 4 original execution records. It does not contain all original frozen-input bytes. Its SHA256 is `5759a43100ff21b652a957591719357fe56c060863886409c703f1e5e4e94341`; ARCHIVE_MANIFEST.json lists every member's size and SHA256. The 28 expanded scientific files are exact copies selected for review; the full check journal and all other case outputs remain in the archive.

The separately preserved `rate_edit_original_local_v2.private.tar.gz` contains all 11 original executed inputs plus the same 103 scientific files and 4 execution records. Its SHA256 is `7a316fd96043ea5f941edc384dafc32cf993c29b508dc9dde70afc2b71f78809`. This private archive is not included here.

See `../RUN_ZH.md` for the public replay command and scope. A replay creates new evidence under the public metadata identity; it does not replace the historical local result. VERIFICATION.json records the file and journal checks performed during packaging, not a second candidate execution. The inherited freeze-status field describes the original mathematical panel; the explicit public provenance records the later creation of public metadata.

## Actual execution limits

The provider was local_workspace_cpu; no cloud allocation or cloud scientific execution is claimed. All proposals were pure functions with owner_committed=false and iterative_steps=0. The mean target applies to a fixed initial state and an exact nondegenerate zero/one event support. The observed finite-panel success does not certify rolling constraints, arbitrary numerical inputs, production ownership, native HIA integration, or global HCSN performance.
