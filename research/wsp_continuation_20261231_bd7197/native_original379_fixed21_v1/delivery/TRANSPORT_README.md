# Byte-stage and staged admission

Source tree: 9f7af159b7a3df8d5d909ca14a5da96e87923fd7
Source freeze: ecb75da9bcb91e372aefa3644b914a1b5a03c0a4361ab8db3c43afc181994ce7
Source ZIP: 237573 B / 85d3670e20c6996a1ecc0e4369f8cc8ff17195a5cf0b019cc0b580ce31389f1e

Root first decodes SOURCE_PACKAGE.zip.base64, verifies the binary ZIP identity, and places it create-only at /home/qian-qi/HeptaRuntimeTasks/wsp-original379-qualification-bd719729-v1.source.zip. The stage request carries only the small Python stager in argv, no large stdin. It verifies the complete regular0600 ZIP, all 50 original files, full freeze closure and eleven ASTs before any directory creation. Source/runtime/full ZIP are rechecked after writes and fsyncs. Stage limits are independently 85-second direct exit / H90, CPU12/14, AS256MiB and one core; qualification remains 240/244/H245.

After source-stage success, the concrete 1843-byte GENERATION_BINDING.json is the only additional file needed before metadata. It refers to existing generation products at their original paths and to frozen copies of the genuine generation provider status and derived-Core review in the new source package. The raw provider status is preserved; the external observation is an explicit field-name projection, not a new provider query or new admission.

METADATA_REQUEST.root_only.json has exact source and generation-binding SHA arguments. It is metadata-only. Qualification config and admission retain null unknown metadata identities and false science permission. Root fills these only after new metadata and the independent complete owner review. No template grants permission to reuse a previous namespace or retry UNKNOWN.

The original compiler/resource/runtime and new generated Core bytes are pre-existing host inputs, not embedded substitutes or guessed parameters. No prior SDK store is used. Failure collection includes every control file and the entire source_stage_once, metadata_once and .qualification_once prefixes, even without success RESULT or complete native buffers.

This transport was built by local stdlib byte/ZIP/AST operations. H, SDK, references, fixed-case construction, Core generation, VM and native calls by preparation are zero.
