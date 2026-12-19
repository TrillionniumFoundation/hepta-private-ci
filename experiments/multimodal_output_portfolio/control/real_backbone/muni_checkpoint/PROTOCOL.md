# Frozen public MUNI checkpoint inventory v1

Inventory official32V/MUNI revision052aabbb6f07673a671edae187280a4196fb5917,
muni_poe.pth,1315848919 bytes, SHA256
067063aa20bfd2c78f00557e21458228aa7e6db5c1542661b9fd3d13912ad523.
The official public API reported private=false/gated=false and card license=gemma.
No gated-token bypass, unsafe pickle, repository-code execution or neural forward.

Retain released LICENSE/NOTICE/README, Git blobs respectively
1e1cf977745c896c0f6ee0d18e94b93bcc5bf90c,
27fe1d325f98f3f4643f3ba5735584cffd2553dd,
02871cd60bbdcf94be81067e2b68a7a0dea277aa.
Code MIT and model Gemma terms are separate. Do not publish third-party
checkpoint bytes to the research Git branch.

Resource decision: HeptaRuntime Colab CPU was checked first. Its normal
32MiB artifact/file-size contract does not admit this cache file, while the
current plan exposes no RAM allocation lower bound for a separate in-memory
loading contract. Use normal ROG CPU for this read-only file/mmap inventory:
one CPU,4GiB memory cap,legal task cache. Do not change cloud profiles,
file-size limits or split the weight file. This fallback is not a cloud run;
new neural training/forward jobs remain subject to normal cloud priority.

Stream the canonical revision-pinned HTTPS response, with normal redirects,
into one partial file; reject oversize or wrong SHA256 and preserve failures.
Use torch.load(weights_only=True,map_location=cpu,mmap=True).
Never add safe_globals or unsafe-load on failure. One successful inventory;
no automatic retry of an unknown run.

For every dense tensor record key,shape,dtype,stride,storage offset,logical-byte
SHA256 and finite check. Report opaque alias IDs, logical tensor-entry totals
and unique storage bytes, not memory addresses or unsupported parameter-count
claims. Scalar metadata is bounded. Unsupported safe-loaded objects/layouts
or nonfinite tensors make the inventory incomplete.

Freeze source/protocol before execution. Total source bound900 seconds;
download bound600 seconds; outer deadline960 seconds. Record phase times,
peakRSS,Torch/NumPy,source/input identities and normal resource limits.
No package installation, training or model-quality selection.

Collect small inventory/receipt/terms/manifest/failure files only. The weight
stays in the task cache and is an explicitly external result dependency.
A later actual-weight forward protocol is frozen after structural inspection.
