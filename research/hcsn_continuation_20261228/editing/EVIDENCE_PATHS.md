# Current location of the native job receipt

The saved native job receipt is now
[NATIVE_JOB_STATUS.json](results/pocket4_v1/NATIVE_JOB_STATUS.json).
Its 732 original bytes and SHA-256
`341dab5a675954d781987cc0b559a0bf7fdef1184a4ea801dfef487a98337a99`
are unchanged. The former basename occupies a reserved development-document
name under the existing repository contract.

The historical publication manifests, reports, source snapshots and collection
verifiers retain their original bytes and path identities. In particular, the
editing publication manifest remains SHA-256
`08fe5268eb3a909a6aa6d03e646eabb8612a34fdcc98f1e6144de15ab03e91db`.
Old relative links in those frozen reports identify the historical location;
use the receipt link above in the current tree.

To replay the saved evidence from the current tree, use the explicit relocation
entry point with a new output filename:

```sh
python3 scripts/hepta_editing_evidence.py --scope editing --output /tmp/hepta-editing-path-replay.json
python3 scripts/hepta_editing_evidence.py --scope native --output /tmp/hepta-native-path-replay.json
```

The entry point verifies the original receipt and verifier digests, then runs
the unchanged historical verifier. Only this exact historical receipt path
resolves to the renamed file. Other paths, file sizes, source identities and
evidence assertions retain their original checks. A missing or altered receipt,
or coexistence of its former path, is an error. This operation reads saved
evidence; it performs no model, training or Rust execution and writes only the
new requested result. The document gate and its reserved-name rules are unchanged.
