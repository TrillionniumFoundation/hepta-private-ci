# Recursive RPC summary snapshot — SOURCE_ONLY R1

The original R3 run remains unchanged. Its final summary has twelve request-list aliases at RPC ordinals 142–153. In each group of three recursive probes, the summary later contains the complete final prefix including EOS. The original REQUESTS.jsonl, original durable done request hash, per-forward input copy and native input copy preserve the actual prefix at that call. Those retained sources establish the real recursive sequence; the polluted summary alone cannot establish it.

The proposed single literal change copies the typed prefix at the forward-to-RPC boundary: `"input_ids":list(ids)`. The synchronous request receives the same values as before. The summary request no longer shares the list extended by the recursive loop. No model code, route logic, candidate, generation, threshold, budget, owner, workflow or existing result is changed.

This is source only. No control, model, ELF, HIA, tokenizer or forward has been executed for this fix. The full old and candidate source bytes, exact diff and identities are included. This does not repair or replace the original summary. All twelve original differences and their original wire/done references are retained in the saved-record review.
