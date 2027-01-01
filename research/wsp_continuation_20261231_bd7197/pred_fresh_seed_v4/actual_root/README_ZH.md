# PRED fresh-seed v4：一次实际执行

原科学源码固定于 `5965ebe7f99e8214a2352b40e2cf7920cd7c9d06`。本目录保存一次已完成执行的原 RESULT、owner terminal、同进程解释器身份、CLOSED 和完整文件清单，以及执行前冻结的 Root admission / review / config。上层 `fresh_seed_v4`、`control_v3_unexecuted` 和 delivery 文件是原始冻结快照；其中“尚未执行”描述的是各冻结时点，不代表本目录的当前状态。

32 对独立种子生成 64 条镜像相关流，每流 64 步，每个 family 有 16 个独立 pair。Gaussian 与 direct-complement 的数值结果一致到浮点误差范围。IID latent NLL 平均下降 0.0313373，但保存的描述区间跨零；其观测 NLL 上升 0.00172819、terminal NLL 上升 0.0901623。High-hazard latent NLL 下降 0.0374968，准确率提高 4.8828125 个百分点。所有 14 项指标和负结果均保留在原 RESULT 中。

生产者及其原保存轨迹核验已经完成；第二个独立 saved-only 审计和完整 RAW.zip 的 Library 保管仍在推进。图只使用已保存的 paired rows / intervals，没有重跑模型、生成样本或 bootstrap。原脚本的数值核验计数不能重复算作第二次独立验证。

这次实验比较状态表示及推断方法，baseline 权重没有改变。结果不能单独证明 HeptaTrader 原 checkpoint 的权重修复、NDU 收益提升或实盘收益。cgroup 观察器在 unit 结束后才抵达，返回的卸载后默认值既不证明执行时有资源限制，也不证明违反限制。owner 与 child 的退出、CPU 和输出记录见原文件。
