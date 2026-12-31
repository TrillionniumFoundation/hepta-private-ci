# CrossWOZ 首次训练计数及预测承诺

训练归档按 [8f9fa26](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/8f9fa268e741a0f5224f47ee16117d3cba83fa82) 规则核验。代码和分卷先在 GitHub 固定，训练卷通过作者仓库的指定版本下载。桌面 CPU 上共有 5,012 段、84,692 次发言、42,346 个预测位置。九窗完整序列均未重复。这里没有打开验证和测试卷。

[训练表](cross_train.json)与[七个历史前缀、校正、候选和对照](cross_fit.json)按原始输出字节固定。已有训练支持的 52 个地址中主候选更改 45 个，另 12 个无支持地址保持原值。10 个坐标需截断，3 个地址需恢复远近嵌套。合并窗口对照调整 52 个地址。所有改动由手填先验和按窗计数的整数规则计算，未使用梯度或 GPU。

下一阶段锁定的 fit 文件 SHA-256 为 `a56305d2d785d65095b17701fd978c8ed37ecc09b71793802f8caf65e03d77af`，包括末尾 LF。对应程序为 `node cross_gate.cjs review cross_fit.json a56305d2d785d65095b17701fd978c8ed37ecc09b71793802f8caf65e03d77af cross_dev.json`。此处不评定性能和实体模型的可部署性。
