# 两仓增量复核至 2026-12-26 07:58 UTC

[上次复核](UPDATE21.md) · [主线元数据](main22.json) · [Hepta 主线变更](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6676030d85cabd2f1ea0a691e264920f0113d78e)

Hepta 主线相对 702ac32 新增 41、修改 2、删除 0，全部位于 research。应用 Git 变更记录并重算 2,708 个目录，核得 19,906 条非目录路径，根对象 ef01518f026b3b3989f948a995064a3618136652。Chain 主线仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。复核时这两个研究分支分别比各自分叉点多 62 和 9 项提交，比较接口均显示落后 0，指相对固定分叉点。GitHub Actions 按两个新分支查询均返回零次运行。本地测试和提交核对不能代替远端 CI。

### 从完成标志到取回数值

[Hepta 上游 E6 记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6676030d85cabd2f1ea0a691e264920f0113d78e/research/wsp_continuation_20261225_3b67/e6_bias_threshold_colab_v1/RESULTS.zh.md)报告七件共 779,258 字节已回收。在 128 个 TRAIN 世界的 1,386 个已保存状态中，原有继续 886、终止 500。986 次阈值入口包含部分已终止行，不能拿来计算继续比例。记录 5,544 次输出检查和 770 次排名比较。整段入口墙钟 1.456 秒只覆盖验证与已存激活扫描。上游仍未取得该运行时释放收据，尚需新参数完整行动者、独立留出和生产侧复核。本分支没有取得或处理私有激活，也未发起这次 Colab 作业。

### 任务序列会显著影响通信收益

[Chain 同数异构快照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/ea34748cd2713010df19345a3b085cf6fc5e8618/qualification/trajectory-useful-learning/public_fit_next.md)说明 427 个分支里三个尖端移动后，不同 crate 树变为 224，增加 33 个路径和内容对。原独立材料上界仍为 31/60。仅凭分支总数不能判等。本分支的[独立匹配证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4adc89b9881ab1b29d7302a81c84b6fec6878a8b/qualification/trajectory-useful-learning/circuit_transfer/SLOTS.md)使用更早固定快照。

[Chain 分片定位实验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/c4f16796089000ecf0ae54f8358b45a00da86c73/qualification/trajectory-useful-learning/public_fit_order.md)的 430 次消费查询，原顺序只跟随上一次成功的分片需 434 次探测，打乱后变 796。内容模型在这两种次序都为 654，完整目录都是 430。模型的价值取决于实际顺序、目录占用与维护成本。此处为上游原件报告值。不能从原序下的连续成功直接推断学生迁移或协作获益。
