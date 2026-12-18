# R18 exact pack/NPZ transport protocol

This is a lossless storage and delivery change for the already frozen R18 gate
performance task. It changes no model, statistical rule, input, run count,
timeout, guard, provider configuration, or adoption policy. No provider task is
planned or executed by this package. The original rejected entry and rejection
receipt remain intact.

## Pinned originals

The original pack has 383420 bytes and SHA-256
`cfb43a719be9122aceb727c644d78f7a2e8aa9f856f3eaafe6455141cc1198a4`.
It consists of an eight-byte little-endian header length, the literal JSON
header, and all 32 member byte strings in header order. All members, including
the three NPZ files and every frozen source/manifest input, are retained.

The literal member header has 4224 bytes and SHA-256
`b6adc3f880a164621e182bc9806b01df34b0a2a2024948fa529c5c5d6d2808b8`.
The original rejected Python entry has 293995 bytes and SHA-256
`bc3b589a84a633083547a0da369a922dce57c50087df58376ea95a2bbea577de`.
Its preset-6 LZMA compressed pack has SHA-256
`769ea85d66a55e7a10fea72fd63f5448614ccef84f772851727b02383b3f7b59`.
The unchanged builder has SHA-256
`b3ba1350ecc85334d1cc2692d7910d16713b09eb8d962b353d17208c02c34b76`.
INPUTS.json additionally pins the original performance freeze, capture receipt,
and the R17 helper sources used for byte-preserving ZIP reconstruction.

## Exact reconstruction

Each NPZ is represented by literal local headers, directory/trailer sections,
and its member plain bytes. Raw-deflate levels 1 through 9 are tried solely to
find a level that reproduces the original stored stream byte for byte. A
member's plain digest, stored digest, and complete NPZ digest are checked.
Other pack members and the pack prefix remain literal. The model is canonical
JSON, compressed with LZMA and encoded using Base85.

Before any original entry executes, the decoder checks the model digest, every
NPZ plain/stored digest, every pack member digest, the literal header digest,
the complete original pack digest, the preset-6 compressed-pack digest, and
the complete original entry digest. The original PAYLOAD is reconstructed
from the exact original pack; original entry bytes before and after its
literal payload are unchanged. Cross-version zlib or liblzma differences
that produce different bytes cause refusal. Version labels do not override
digest failure and do not constitute cross-version testing.

The generated UTF-8 source must have at most 262144 bytes. Any oversized
attempt is retained as a rejected local build; the limit is not changed.

## Execution and receipts

`--compact-verify-only` reconstructs and verifies all bytes, then exits without
executing the original entry at all. It differs from the original entry's
`--verify-only` flag, which is passed through unchanged when requested.
Normal execution compiles and executes the verified original entry using an
isolated globals dictionary. The original 12 runs and 550-second child limit
remain unchanged. Original stdout, errors, and exit status propagate.

The new separate output is `gate_compact_transport.json`. Original outputs
remain `gate_perf_artifacts.zip`, `gate_perf_execution.json`, and
`gate_perf_transport.json`. The new receipt records reconstruction CPU/wall
time and observed outer self-CPU/wall time up to immediately before final
receipt serialization. It excludes interpreter startup/source compilation,
the final receipt write, and child CPU from its self-CPU measure. Provider
process duration is needed for whole-lifetime wall time. No speed claim is
made from this transport verification. Original-entry requested/started flags
are not evidence that all 12 benchmark runs completed.

## Frozen local checks

Freeze this protocol, input identities, and all implementation/validation
sources before building. Verify full pack and original-entry byte equality,
all member identities, source size, and a standalone compact verification
with zero original experiment outputs. Exercise refusal for a packed-model
byte flip, NPZ plain-byte flip, incompatible raw-deflate stream, ZIP directory
literal flip, header flip, non-NPZ member flip, incompatible original LZMA
stream, and original-entry suffix flip. Also verify an actual decoder-failure
receipt without running the original entry. These are transport checks, not
new numerical/data qualification or a cloud performance result.

Only after all checks pass may the source be handed to the root/authorized
performance agent for its already planned provider workflow. This package
does not call that workflow, alter frozen files, or publish independently.
