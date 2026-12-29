# Bazel action and Rust input comparison

[已验证] The 883 and 234 action queries agree on 119 action keys. The prior 3,561 source inputs include 23 changed identities, with 25 new paths. The 918 retained artifacts for two consumer packages include 22 pairs that differ in bytes. Sixteen of those pairs have different lib.rmeta. The additional metadata and Rust build comparisons record time, commands and limitations. Results do not qualify the pending strict build or any later source revision.

Reassemble with `cat graph883-*.bin > graph883.zip` and `cat held-*.bin > held.zip`. Verify `sha256sum --check archives.sha256`, extract each archive to its own directory, then run `sha256sum --check SHA256SUMS` and `python3 -IBO validate.py` inside each.
