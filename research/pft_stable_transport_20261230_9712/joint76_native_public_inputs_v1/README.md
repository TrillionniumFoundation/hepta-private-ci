# Joint76 native 验证：原父基线输入恢复

本目录保存原成功 KL 比较归档中的 `science/science/PARENT_NEW32.npz`，完整 6,456,106 字节，SHA256 为 `1d771654b9207b8e17618354ee55a37243167324dc8c0dd7f64f20110da6e112`。

恢复只复制固定版本归档中 ZIP_STORED 成员的原字节。99 个成功区块分别核对版本、偏移、长度及 SHA256，重组后再核整个成员的原 SHA256。曾出现的传输失败保留记录；没有解码 NPZ、重算 hidden/logits、重新运行旧模型或旧 152-forward 实验。

这些是原先已经暴露的 32 个保护输入。复制文件不会产生新的留出集或总体泛化证据。新 joint76 候选的 native88 检查将使用同一固定输入与原验收门；模型级结果需另行真实执行和保存。

Git 创建成功及 tree 内 blob 绑定已经核实。公共 HTTP 下载的完整字节身份将在正常 Colab 获取步骤再次验证，不能把仅有 Git blob 身份称作已完成远端二进制读回。完整来源与范围见 `RETENTION_RECEIPT_V1.json`。
