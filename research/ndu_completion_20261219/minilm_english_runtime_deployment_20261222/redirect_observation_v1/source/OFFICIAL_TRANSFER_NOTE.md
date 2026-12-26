# Fixed Hugging Face redirect: source evidence and scope

The failed frozen downloader required the next redirect origin to be one of three explicit hosts. Its first ONNX GET received302, then rejected the Location before saving its hostname. The saved child retained0 body bytes and an empty prefix. These facts come from the three fully read original blobs in PLAN.json.

## Official transport sources

[Hugging Face: downloading models](https://huggingface.co/docs/hub/en/models-downloading) explains that the Hub serves download redirects while file content can come from separate Xet/CDN hosts. The current table includes transfer.xethub.hf.co, regional Xet endpoints, us.aws.cdn.hf.co, us.gcp.cdn.hf.co and regional LFS hosts. It also says hostnames can evolve and links a machine-readable list. This establishes that the old three-host set is not a complete description of all documented Hub delivery hosts. It does not identify this failed request's destination.

[Hugging Face metadata](https://huggingface.co/.well-known/meta.json) exposes separate hub, LFS and CDN domain lists. The retrieved relevant fields include cdn-lfs-us-1.hf.co, cdn-lfs-eu-1.hf.co, transfer.xethub.hf.co and regional CDN names. We did not fetch model content. This web extraction is documentation evidence, not a whole-byte pinned copy or a new runtime allowlist.

[Hugging Face: migrating the Hub to Xet](https://huggingface.co/blog/migrating-the-hub-to-xet) describes compatibility delivery for legacy resolve URLs using signed URLs and a bridge. This supports retaining signed query material in memory only. It does not establish the current target or grant permission to follow it.

## Minimal diagnostic

The candidate makes one GET to the original unsigned URL with the same first Range and User-Agent. Direct HTTPS uses ordinary certificate and hostname verification. It neither follows redirects nor calls a body-read method. It saves only scheme/hostname/port and presence flags, with hashes for path/query/fragment/Location. Raw signed Location, credentials, query and headers are never written. Header parsing is process-locally bounded; original parser limits are checked and restored. Source, interpreter and three loaded stdlib source files are fully read before and after.

A positive result establishes only a current metadata observation. The old destination remains unknown. Root must separately choose a precise successor policy; no wildcard or documentation-derived host expansion is performed. Body bytes at the application layer are0; TLS/header buffering means physical network bytes are unknown. No claim is made that a10s socket timeout bounds the whole DNS or high-level HTTP operation. Root's60s H is separate.

The future continuation keeps the old stage as H1, copies only22 fully verified complete artifacts, and attempts only22..25. It cannot populate the old25-success consumer. The separate delta map names the installer, observer and authority-template changes still required.
