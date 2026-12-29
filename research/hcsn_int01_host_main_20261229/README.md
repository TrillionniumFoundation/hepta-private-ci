# 主线 609a143a 的双代物理记录重放复核

以主线 609a143a389f109c630f5b96b0b9ff3f30bb829e 的 177 路固定源为起点，在独立工作树先施加[六文件研究增量](../hcsn_main_delta9_20261229/SUCCESSOR.patch)，再施加[物理记录测试模块](../hcsn_int01_host_20261229/EXTRA.patch)。单次组合安装和逐层安装两种方式都已物理重读并逐项比对。资格仅限这个组合。普通主线没有因这次试验发生改变。

|项目|实际核对|
|---|---|
|六文件中间树|[332 项库测试](../hcsn_main_delta9_20261229/QUALIFIED.json)通过，索引为 0b3d9414a548f0749655678f3d107b5bd40e3adc7ab8c3864478b43138eb1061|
|加入测试的最终 180 路树|[逐文件身份](TREE.json)对应 d856019c3b536375b8ddf0d21366af8b1b57a2162779d21d112f5771dd409ca1。列表有 333 项，本次按名称选择物理重放 1 项，过滤 332 项|
|三档物理输入|与[先前共同树运行](../hcsn_int01_host_20261229/README.md)相同的 12 条前向记录，包含双代真实整件和七头摘要、32 路输入、28 路分数及上步 8 路预测|
|复核范围|输出记录整体相等，包含各代 7 个检查点、日志与见证组合摘要、模型输出摘要、源状态和末次预测。共 84 个分区提交，对应 84 次不重新调用模型的重放及 84 次共享读回|
|执行边界|测试夹具位于 tmpfs。此作业不执行新神经网络前向，不能把复用的旧记录重复算作新样本、收益、生产接线或停电恢复|

实际传输的可审核脚本为 100778 字节，SHA-256 为 954b2ac5646dea20fb1d2e16f97bc7fa47e44daf1dbecce46af35bb98c1502bd。[原始输出](stdout.log)、[结果](HOST.json)及[复核](CHECK.json)分别保留。按规范 JSON 计算的观测摘要为 823f38f9558a7659c87173ac904ff24db1f38d2538b09dc100561f4322a8e2b3。核验还拒绝 7 个错误版本、越权标记或错误计数变体。

在包含研究产物的仓库根目录复算。MAIN 指向按上述提交固定的主仓根目录。只读归档核验可省略 --main，提供该选项会用两种方式重建源码差异。实际重跑需要 Linux、Rust 离线依赖、普通盘的 /tmp 与可用 tmpfs。显式 checkout 路径只影响临时传输脚本，目标树固定不变。

~~~sh
T=tools/hcsn/int01_host_main_20261229
R=research/hcsn_int01_host_main_20261229
sha256sum -c "$R/SHA256SUMS"
python3 -B "$T/verify_main.py" . --main "$MAIN"
trial=$(mktemp -d)
python3 -B "$T/main_job.py" . "$MAIN" research/hcsn_main_delta9_20261229 "$trial/replay.py" --direct
python3 -I -B - < "$trial/replay.py"
~~~
