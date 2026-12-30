# 由真实数字录音生成可回读草稿

依照[预先固定的窗口试验](SPEECH_DESK_PROTOCOL_ZH.md)，同一批 120 个 FSDD 录音各执行四次。直接填写的声学权重是父版。其余三版使用过对错反馈，参见[正约束](PHONE_GUARD_RESULT_ZH.md)及[正负约束](NEGATIVE_RESULT_ZH.md)。本批曾用于开发，三列代表不同执行路径，不可合并分母。数字正确指持久化草稿与录音标签相同。

| 权重 | [桌面 Xvfb](results/speech_desktop.json) | [Pocket4 Xvfb](results/speech_pocket.json) | [Android 数据库](results/speech_android.json) |
|---|---:|---:|---:|
| 手写父版 |70|70|70|
| 一次肯定反馈编辑 |81|81|81|
| 正负约束第一代 |82|82|82|
| 正负约束第四代 |83|83|83|

## 在哪个环节出错

两个 Linux 主机各自从原始波形执行到原生 HIA Q31。每个窗口重排十个键，程序只读本次独立显示中的真实像素，用七个亮段的仿射分类器与全排列校验选位置。重复按下及释放共触发 960 次回调，重启读取后恰好 480 条记录。三类视觉反例均拒绝，每台 480 次都选中预测所指。第四代仍有 37 条内容错误，全部源自上游语音。窗口链一次总计约 40.67 和 2.35 秒，主机负载不同。

另用 Pocket4 现有授权通道，只将定点特征与整数权重写入 Android 上一次性的 SQLite。121 个 Q24 特征与 10 行 Q31 权重，在每次乘积前满足绝对值界。即使全部同号，121 × 2^55 < 2^63，故任何顺序的累加都安全。实测 580800 个乘积生成的 4800 个分数逐个一致，按分数降序及类别升序选中与 HIA 相同的 480 个结果。写入后故意改错并回滚、重复插入、由另一进程读出核验。数据库往返约 0.48 秒，不含主机前端。

## 重放

准备[声学固定输入](PHONE_PLAN_ZH.md)和[保护头](phone_guards.py)检查过的同一动态库，Linux 上装好 NumPy、Tk、Pillow、Xvfb、xauth。每个窗口进程指定各自尚不存在的目录。

```sh
python3 -I -B speech_desk.py run fsdd_public_pinned.zip acoustic_guard.so NEW_PRIVATE_DIR
```

[Android 入口](speech_android.py)只用于本机已有授权且符合 [edge_sql.py](edge_sql.py) 限制的单一测试目标。命令为 `python3 -I -B speech_android.py fsdd_public_pinned.zip acoustic_guard.so`。仅测 Android 数据库推理路径，不取用户屏幕、账号或应用数据。此次未在 Android 触屏，也没有确定其物理硬件身份。两个 Tk 结果均限[自建窗口](speech_desk.py)，没有向外发送或在个人桌面输入。
