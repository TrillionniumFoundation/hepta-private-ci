# Historical Rustls dependency and workflow source

Source commit: b1ef4b1cfd44e15415a7fb9db6b00a45194c1f4f
Source branch: security/hepta-original-rustls-02346-after-fmt-20261017

The current workspace manifest and Cargo lock already retain rustls 0.23.46 with the exact registry checksum from the original changes. The Bazel rustls_0.23.46 metadata is byte-equal to the original regenerated entry.

The exact historical workflow bytes are retained under their source commit. Its old toolchain and paired Chain pins are inactive. Current blocking CI continues to select the full workspace for shared Cargo manifest/lock changes and executes locked native test commands.

MANIFEST.json binds the original Git objects and unique source history. This record retains inactive workflow source; current required jobs retain their own execution results.
