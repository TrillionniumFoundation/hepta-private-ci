# R17 Direct transport-only encoding protocol

This package changes only transport encoding. The frozen experiment, all bundle
members (including unused manifest inputs), 18 full-mode runs, and the original
550-second subprocess timeout remain unchanged. No remote task is started here.

Pinned input ZIP: 293795 bytes, SHA-256
2a20b5294be705bd907adf34e4d3f3cce7e4a068a1f76e2e39db500c1400bde3.
Pinned original entry: 395440 UTF-8 bytes, SHA-256
439f159317edad96c7c242b85dc5a54374c5a27be7619889eddba34735c2a3ec.

Preserve literal local headers, ZIP64 extras, inter-member bytes, central
directories and trailers. Model each compressed stream using its original
uncompressed bytes and the first zlib raw-deflate level in 1..9 that reproduces
the stored stream exactly. Expand NPZ members recursively once; other plain
members are base64. Compress the complete canonical JSON model using LZMA,
then base85 for a self-contained Python source.

Decode must verify each member's plain and stored size/SHA, each nested ZIP,
the complete original outer ZIP, and the complete restored original entry.
Any cross-zlib-version compressed-byte disagreement must fail; hashes must not
be regenerated to bless a different artifact. Record build/runtime zlib versions.
The payload replacement restores the exact original entry bytes before compile
and exec in a separate namespace. Original stdout, outputs and timeout remain
inside that unchanged entry. Add transport_receipt.json with reconstruction
CPU/wall, complete outer wall, checked identities and execution outcome.

Before handoff, require generated UTF-8 source <=262144 bytes, byte-for-byte
local roundtrip against both pinned inputs, an actual standalone verification-
only invocation of the generated source, and representative corruption checks.
Verification-only mode must explicitly report that the experiment was not run.
It is a transport check, not another experiment or model benchmark. Never change
router guards, execution permissions, cost accounting or frozen inputs.
