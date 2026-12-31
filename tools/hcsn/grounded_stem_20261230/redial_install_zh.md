# 可逆实体权重补丁

原件为 STAR F32 的 [已交付基座](star_stage_zh.md)。将解压后的 star_isolated.bin 作为 STAR。此处只要 Python 3.11+ 标准库、支持硬链接的 Linux 本地文件系统和约 0.8 GiB 空间就能双向复装，不用对话数据、NumPy、GPU 或 HIA。输入与两个目标均为不同文件，目标须不存在。以当前目录为工作目录，保留 8 个分片的原始字节。

```sh
set -eu
umask 077
sha256sum -c redial_install.sha256
python3 -IB redial_install.py "$STAR" "$CHILD"
python3 -IB redial_install.py "$CHILD" "$RESTORED" --undo
cmp "$STAR" "$RESTORED"
```

原件和子代均为 100,824,092 个小端 float32，403,296,368 字节。只支持以下两份实体。安装器检查输入、302,272 字节拼接包和输出的精确 SHA-256。输出先在同目录的私有临时空间中完整写成，校验后仅以排他硬链接发布，不覆盖已有路径。

- 祖先 `520ed3068273ea9d70392969199fe0015876d1535403191bfaf293be7ac3768f`
- 子代 `fffdccae9f39f74f4de9a141ee5f59add458846deb0aaa1262e039e0bde358bf`
- 补丁 `45713184e3537f72421ceba62cdd03da2090facedec45890e7a0653cafd69fb7`

[导出器](redial_material.py)在 AI395 单线程 CPU 上从已发布的固定训练计数和 [64 地址终态](redial_persistent.json)重建 [实体实验](redial_persistent_zh.md)。仅四个第零层张量有差异，按字节异或后无损压缩。69,942 个最终不同的 F32 位置包括定时、读出和门的安装，与时序内 18,041 个计数写入项次口径不同。终态已包含原测试会话的计数，不能用于对同一留出集重新报分。

[第二台主机的回装记录](redial_install_test.json)从另一份已校验祖先前向复装再反向恢复，模型全字节摘要均一致。截断、损坏、冲突路径、单字节错误祖先、错误方向与逆向覆盖六个负例均被拒绝。逆转整份补丁与逐对话撤销是两项不同的能力。首项无需保留单笔日志。这里的哈希与排他写入不能证明发布者身份、跨主机事务或运行中的模型热切换。预测器是有限的两个时域读出。它没有获得通用生成能力或设备控制资格。

**勘误**　[先前的简报](redial_persistent_zh.md)远端损失上账总量应为 −14960929544/2³² ≈ −3.483363，原始整数收据无误。上账为整数保守近似，非精确的自然对数差。
