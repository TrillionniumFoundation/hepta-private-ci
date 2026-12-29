# Controlled caller and Chain receiver, phase 240

[已验证] One ordinary-turn test took 307.91 s. All five Hepta programs came from the published ae5a0712 tree in phase 235. Receiver source was 00c9be7e, distinct from the three pinned protocol dependencies. The 13 CLI operations and one bootstrap record retained identical raw pairs compared with phase 229. Recompute all three bindings using the new session ID. The 66 caller markers differed only at the two program identity markers and the remaining clock reading. We checked eight journal and reply associations, one submission, checkpoint hold, restart, delivery, two denials, and depth [1,0] on reopening. The relay did not attest the caller exit. Caller success is separately tied to the raw test log and host execution receipt.

Run `sha256sum --check SHA256SUMS` and `python3 -IBO verify.py` for offline verification. Host scripts require the recorded layout. Reference digests and the previous order record are copied from the prior private archive. See the accompanying five-package build for the three dependency pins and executable inventory.

[未解决 / 纯概念] No independent production request, downstream adoption, autonomous upgrade decision or independent revocation witness was obtained. The checkpoint hold is a fixture. Recovery from every persistence boundary remains open.
