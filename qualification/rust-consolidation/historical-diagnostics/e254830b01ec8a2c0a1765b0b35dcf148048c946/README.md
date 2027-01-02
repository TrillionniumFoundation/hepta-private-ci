# Historical Rustls dependency and workflow source

Source commit: e254830b01ec8a2c0a1765b0b35dcf148048c946
Source branch: fix/hepta-rustls-02346-security-20261016

The current workspace manifest and Cargo lock already retain rustls 0.23.46 with the exact registry checksum from the original changes. The Bazel rustls_0.23.46 metadata is byte-equal to the original regenerated entry.

The exact historical workflow bytes are retained under their source commit. Its old toolchain and paired Chain pins are inactive. Current blocking CI continues to select the full workspace for shared Cargo manifest/lock changes and executes locked native test commands.

MANIFEST.json binds the original Git objects and unique source history. This record retains inactive workflow source; current required jobs retain their own execution results.
