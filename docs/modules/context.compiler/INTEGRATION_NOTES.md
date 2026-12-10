# Context compiler integration contracts

The provider-request API already exported at the crate root remains unchanged.
The canonical-payload provider-bound family is exposed under
`codex_hepta_context_compiler::provider_bound`. Its similarly named types
have separate digest domains, coverage encodings, tokenizer interfaces and
segment limits. New consumers bind that namespace explicitly.

The original consolidation and security staging workflows and patch scripts
were one-time source generators with repository write access. Their original
bytes remain in the merge-parent history. They are removed from active
entrypoints; the read-only qualification workflow remains.

Integration qualification is performed on the final combined tree. Intermediate
merge commits retain source ancestry and are not standalone qualification
receipts.
