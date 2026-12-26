# Ollama v0.35.1 Responses phase compatibility — static source review

## Exact source

Official repository: https://github.com/ollama/ollama .
The official tag ref `refs/tags/v0.35.1` was read through the GitHub API and resolves directly to commit `b0c1ca4f7549d7acdfa52a7dcffc934bc63a43ce`.
Read the complete `openai/responses.go` from that tag: 63,202 bytes, 2,008 split lines (including the final empty line), Git blob `ee83c2ce1fe6f23f5879303c5e51fcce0cccdf5a`.

Stable source: https://github.com/ollama/ollama/blob/b0c1ca4f7549d7acdfa52a7dcffc934bc63a43ce/openai/responses.go .
The fetched complete bytes are preserved separately with that same Git blob identity.

This review performed no model download, inference, endpoint probe, Mac access, or Hepta source change. It is not an observation of the installed binary's runtime output.

## Finding: native explicit final-answer phase is absent

The complete file has no occurrence of either `phase` or `final_answer`. This is supported by the actual output constructors, not merely a keyword search:

- `ResponsesOutputItem` (lines 1141–1157) defines id/type/status/role/content and tool/reasoning fields, without a phase field.
- Nonstreaming `ToResponse` (1232–1291) emits a reasoning item separately when thinking exists, and emits either tool calls or an assistant message with status completed. It does not attach a final-answer phase.
- Streaming `processTextContent` (1868–1917) announces an in-progress assistant message without phase.
- `processCompletion` (1940–2007) emits the assistant `response.output_item.done` item with id, type message, status completed, role assistant and output-text content; no phase is added. The subsequent response.completed uses buildFinalOutput.
- `buildFinalOutput` (1919–1938) constructs the same completed assistant message without phase.
- `FinishMessageItem` (1806–1858) also emits a completed assistant message without phase.

Therefore the raw converter does not satisfy Hepta's existing requirement that the private selected final message have an explicit `phase=final_answer`. A completed status is a different field and is not evidence that the provider emitted that phase. No change to the existing None-rejection gate is justified by this review.

## Multiple messages and reasoning are separate questions

`FinishMessageItem` appends the current completed message to completedItems, resets contentStarted and accumulatedText, advances outputIndex, and allocates a new message ID. Its source comment describes closing pre-search content before web_search events. A later text message can therefore coexist with that earlier message in the final output. One must not mark every completed assistant message as a final answer merely because its individual item is completed.

`processThinking` and `finishReasoning` (1581–1651) use type reasoning, not type message. The reasoning summary and encrypted_content fields contain the accumulated thinking text. They are not assistant final-answer evidence. Nonstreaming ToResponse likewise emits thinking as a separate reasoning item.

`Process` (1438–1473) processes thinking, then tool calls, then text only if no tools have been sent; r.Done triggers processCompletion. The normal no-tool, no-web-search path accumulates assistant text in one current message. This restricted path is a useful input constraint for a future adapter, but the converter alone does not certify that an arbitrary actual response obeyed the constraint.

## Boundary for a future explicit adapter

Any adapter must have a separately versioned, reviewable provider contract. It may define its own classification of one actually observed completed no-tool terminal message after validating the complete stream, item IDs/order, terminal status and text. It must record that the final classification came from the adapter contract rather than falsely attribute an explicit phase to Ollama. Unknown phase, multiple candidate terminal messages, tool continuations, incomplete/failed streams and disagreement between item.done and final output must remain observable refusals.

This review does not implement or approve such a contract and does not create a NativeObservedTurn, training grant, Replay/ModelUpdate authority, useful-work result, or model-quality claim.
