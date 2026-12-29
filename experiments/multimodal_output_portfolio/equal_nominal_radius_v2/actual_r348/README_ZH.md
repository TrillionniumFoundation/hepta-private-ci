# 共同名义半径 V2：完整实际原件

本目录保留原成功任务 rog/1a2c35b3395-49c7-1985f 的完整 341 个科学原件（28,870,439 B），原只读 collector 的完整 receipt，以及逐字原 archive 分块。四个 .b64 文件分别解码后，按 ARCHIVE_PARTS.json 中 offset 顺序拼接，得到原 EQUAL_RADIUS_V2_COMPLETE.tar.gz：4,692,896 B，SHA256 a12c224d1cf22bedc67af3b96153bd27ce701a37da56655baa5af343cdf64646。独立解码每一块；不要把不同块的 base64 文本直接连接后一次解码。

COMPLETE_COLLECTION_RECEIPT.json 包含原文件全文。按 files[0].encoding 恢复 content 后核 bytes/SHA256，可得到未改动的 740,257 B 原 receipt。Root 已将全部 tar 普通成员与原 682 条两遍读取记录逐字接合；无额外成员、路径越界、重复名或链接。

科学资格：16 个既有候选、64 个保存端点、320 个根记录；63 次新前向/求解，首个前向/求解真实复用。没有 BP、候选重算、训练更新、半径选择或部署采用。joint−omitted 的 32 条 context 和 16 条 split 比较下界均严格正；旧四步训练中的 ablation 优势和旧负值均保留在独立审阅包中。

名称刻意保留“名义”：8 对实际 binary64 参数的精确 dyadic 位移长度全部不相等。其差约在 −2.764e−17 至 +1.621e−17，但目前没有网络 Jacobian/实际值敏感度界来把这个差提升为严格等长结论。B1 新前向与 B2 旧 initial、真实网络实数包围、完整 80 参数真梯度和外部自然生成质量校准均保留原范围。

本目录是已发生任务的原件发表；没有为了运输、审计或发表重跑科学程序。原 V1 tuple/list 失败、旧负结果及运输失败仍在完整来源链与私有交付包中，不改写为成功。
