# Historical native Exec authorized-read diagnostic

Source: `7d321397fda8b06afda8f29d7ef71520995d5f12`; parent: `a32d73f00cfc292ff1ed4ac5cef958ca9f238020`.

The current implementation retains the typed authorized-read error metadata, redacted legacy fallback, bounded reads and canonical fixture paths. `manifest.json` records all fourteen source paths and the exact current witnesses reviewed at `7bad7ea729d6fca6dccc9ec17b48c408a0f0599e`.

These six exact source files preserve the original frozen diagnostic and its two macOS ARM capability assertions. They are outside active Cargo, Bazel and workflow input paths. The collector pins the old source parent, complete product tree, Rust 1.95 and native owner requirements; running it requires the preserved historical source checkout. No current or historical native test pass is asserted by this archive.

The current portable tests retain their capability-dependent refusal behavior. The strict native capability sentinel is preserved here explicitly, not counted as current native coverage. The normal merge parent retains the complete original source commit.
