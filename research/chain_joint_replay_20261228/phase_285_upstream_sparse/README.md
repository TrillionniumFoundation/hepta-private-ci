Assemble with `cat evidence-*.bin > replay.zip` then run `sha256sum -c replay.sha256` before extraction.

# Upstream nested sparse checkout and selected numerical observations

[已验证] After the earlier failed main run, d1d04825 landed a filtered two-level checkout test. Run 52502862332 completed successfully. Its 380,796-byte artifact matches the Actions digest and contains the full eight-section result. 39 observed renewal inputs and 13 analytic before/after records match the local observations. The upstream driver records 27 sources. The candidate driver includes 37 sources and an explicit analytic binding flag. The nested clone change is retained in the newer candidate instead of the temporary-repository regression.

[已验证] Eight local Git layouts passed with the new nested-clone test. A separate control using the earlier shared clone still returned 128 in two layouts. The two new numerical runs on Desktop both passed 10 fixture tests and all eight numerical sections. Each result agrees with its earlier corresponding stack. The pinned stack agrees with the Actions output after excluding paths before the tools directory, Python and platform metadata, timings, peak RSS and separately checked binding flags. No claim is made about the combined candidate's remote CI, wall-time speed, hardware equivalence or model quality.

Run `sha256sum -c SHA256SUMS` then `python3 -IBO verify.py | cmp - verified.json`. The original layout script compare.py depends on workspace paths. To repeat with the retained subset extract the previous phase 274 archive as the sibling directory proof274, then run `python3 -IBO replay.py` with Git 2.56.1. This uses local file transport only. Captures are data, not commands.
