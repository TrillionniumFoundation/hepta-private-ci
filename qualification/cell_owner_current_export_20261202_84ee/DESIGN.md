# Cell owner-bound current witnessed checkpoint

This adds a real read-only API to CellOwnerJournalV1 on base b934ffe19ac3b58b17f65055a6530ccb2f0ff0e7. It reads the journal's own current target snapshot and existing operation receipt; supplied scope/operation/digest are lookup keys only. It does not accept externally supplied state or receipts.

Admission/reset state with no committed numerical checkpoint is refused. A historical receipt stays available through the existing lookup API but cannot be exported as current unless its checkpoint_after matches the current numerical checkpoint and its scope, source frontier, bundle and definition context agree. Only the target partition must have no pending inference; other partitions may be pending under the shared global frame chain.

The API requires a healthy journal, then takes a fresh independent witness reading after preparing the owned evidence. Successful equality with the journal's head defines the observation point. The immutable borrow holds local state stable; an externally shared witness may advance immediately afterward. The host must authenticate and scope its independent current witness implementation. Output fields are plain, copyable data and can be fabricated: they are not a signature, ongoing freshness guarantee, capability, Neuron V2 witness, model-use approval or PoUW reward evidence.

The data carries a frozen encoded journal-header digest, shared frame anchor, dynamic partition snapshot and original committed decision receipt. Frame sequence/digest and partition checkpoint sequence/digest remain distinct. No model execution, encoding, recovery, journal write, witness CAS or fabricated resource/training metric is part of export.

## Planned behavior gates

1. Current committed export, another partition pending, distinct global/partition identities, unchanged bytes and cold reopen.
2. Old receipt after a later commit, reset retaining history, no-checkpoint rejection, dynamic source/epoch/revision and a fresh commit after cold recovery.
3. Witness read unavailable, missing or changed; read-only failure; explicit bounded observation when a later read changes.
4. Real lost-ack journal commit stays fenced until explicit recovery, then the original receipt exports and reopens exactly.
5. Wrong scope, absent operation and mismatched semantic digest; copied output edits cannot mutate retained values.

This is a new API behavior gate, not a claim that a nonexistent API compilation failure demonstrates a baseline vulnerability. Any actual compilation/test failures will be retained as their real categories.

Use the repository's just test native codex-hepta-neuron command and unchanged local profile. Run the focused new behavior group and the complete package, then scoped just fix and just fmt; do not test after finishing commands. This stage does not close ordinary daemon startup or Cell-to-Neuron-V2 lifecycle mapping.
