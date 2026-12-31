## V2：归档解析绑定修正

保留 V1 原源码、JSON 与说明。V1 在核对 archive bytes 的 SHA 后，再以路径打开 tar；这没有把解析对象严格限制为刚核过的字节。V2 改为 `tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz")`，随后仅对同一原归档再做一次纯字节复核；没有新 Gram、native 或模型执行。

V2 四份规范前缀与 16 个归档成员仍全部一致，复核 CPU 为 0.023531412 秒。应使用 `ACTUAL_ARTIFACT_PEER_v2.json`（SHA `f308f36a521d0ce48f50ec03d8bdeceb1d43a987cfd839ca51b9ef10465dc318`）作为严格字节绑定的当前复核。原记录仍作为未满足这条绑定要求的历史证据保留。V1 文档中的其余范围限定均保留。
