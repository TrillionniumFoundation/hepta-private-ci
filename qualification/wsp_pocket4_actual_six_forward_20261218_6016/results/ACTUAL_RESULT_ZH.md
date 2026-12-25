# Pocket4 真实 checkpoint 六次前向：已完成的历史重建诊断

## 结论与边界

原设备上的唯一冻结作业已成功结束：6 次完整模型前向、6 次 encoder 调用全部完成，44 项检查全部通过。实际得到原模型的 PRICE marker 768 维表示、PRICE 末层输入、ACT 772 维输入与 ACT 256 维隐藏表示，保全为 46 个具备原始字节 SHA 的数组。不是用两维 logits 缓存或合成激活替代隐藏表示。

本次闭合的是“真实 checkpoint、真实输入和部署输出变换能否恢复”的问题。没有修改权重、反向传播、优化器步骤、交易或模型提升决策；没有测得模型质量提升。两份输入来自已经曝光的历史拒绝任务，不能作为新鲜验证集。当前 child 在这两行没有旧预测缓存，因此对当前 child 没有声称跨后端历史预测一致性。

## 冻结与执行

代码、端点、两个每任务首个 observed 输入、容差和预算在启动前固定。私仓冻结提交为 `d4c48ea64a39ba7ced1f11591fd69947cbdc90f8`。协议 SHA 为 `9105520c29c0378d6d3931e1b2ab4257f9ea463816e114e65b815e0d6134b9ed`；科学 worker SHA 为 `938782a712094ae666985e5b1247b81392b7dda027095ebefb260170f5777547`。最终 launcher 只增加了真实 systemd 属性与自身 cgroup 的启动前检查。

每份输入执行已训练父模型、对应历史 child、当前 child 各一次，共六次。父模型是 `76d6b1bf…56b8ff6`、adapter SHA `52adec4b…7a7a73`；`8e3ba4f7…a1b3d6` 是该父模型的 ZERO_DELTA 训练起点，不是本次父端点。当前 child 的 adapter SHA 为 `94a8a227…b880ee0`。完整端点 SHA、原文件位置和两个输入身份见冻结绑定文件。

2026-12-18 06:24:24.383 EST 的定向只读刷新确认当前指针仍是上述 child，训练计数 RUNNING=0、COMPLETED=114、FAILED=2，当前任务仍为 NO_FORWARD_TRIAL。设备有训练资源压力门，原状态明确历史 CPU closeout 不被该门阻止；本次独立 CPU 诊断没有更改驻留训练器或任何准入门。

实际 systemd 配置逐字回读了 RuntimeMaxSec=330s、MemoryMax=8 GiB、CPUQuota=100%、Nice=10、ExitType=main、RemainAfterExit=no、KillMode=control-group、5s 停止宽限和 SIGKILL 收尾。worker 再读取真实 cgroup 限额并固定一核、Torch 线程各 1。原服务成功结束，CPU 约 29.304s，运行约 31.450s；worker 实测 maxrss 为 2,801,909,760 B，systemd 的 cgroup memory peak 显示 3.4G，swap=0。两个口径不同，不把限额写成实测峰值。

首次控制通道返回 unknown；对原固定 key 的同请求对账获得同一 session 身份后，实际只有一个作业。全部原请求、unknown 回执、失败读取及最终成功 PTY 输出保留。没有第二 key 或额外前向。

## 实际验证结果

| 检查 | 原结果 |
|---|---:|
| 完整模型前向尝试 / 完成 / encoder 调用 | 6 / 6 / 6 |
| PRICE / ACT 末层重放 | 6 / 6 |
| 原缓存路径父 scorer 重放 | 2 |
| 原未合并 PRICE 与 ACT 末层逐字相等检查 | 12 通过 |
| 缓存父 scorer 与完整父模型逐字相等检查 | 2 通过 |
| marker 表示 / pooled prefix 跨端点逐字相等 | 各 4 通过 |
| CPU 对历史 ROCm 的 raw PRICE 最大绝对误差 | 4.112720489501953e-6 |
| CPU 对历史 ROCm 的校准 PRICE 最大绝对误差 | 3.372292095293883e-7 |
| CPU 对历史 ROCm 的 ACT 最大绝对误差 | 4.481536142186826e-8 |

跨后端比较采用执行前冻结的 atol=1e-5、rtol=1e-4；没有事后放宽。同 CPU 的原末层、冻结表示和父路径检查采用严格相等，不能用跨后端容差替代。

实际调用原 `enforce_gpu=False` CPU loader，并使用部署的原本地 tokenizer；GPU 初始化不被允许。原 Laya 0.3.28、Python 3.14.4、Torch 2.13.0+rocm7.14.0、Transformers 5.20.2 的身份已核对。两个输入实际 token 长度及每个捕获数组的形状、dtype、原字节 SHA 在 RESULT 中完整保存。

两份输入中，当前 child 相对父端点的 ACT hidden 最大变化分别为 0.00014495849609375 与 0.0001220703125，PRICE 末层输入变化分别为 0.02182459831237793 与 0.01584172248840332。这是原作业的被动测量：同时改 PRICE 会通过四个置信度特征改变 ACT 输入，不能把这种场景当作 ACT 冻结表示上的纯末层编辑。

两历史 child 与当前 child 均有相同的非空 V2 ACT profile、T=2688.9150390625；两份旧预测的 action_output_profile 均为 FROZEN_TRAIN_ONLY_ACTION_TEMPERATURE_V2。因此原 wrapper 的 None 分支不适用。原 logits、温度概率、OOD/研究建议是不同合同；本次成功没有把 raw softmax 或普通 argmax 当作交易许可。

## 保全与剩余问题

原设备科学 ZIP 为 593,340 B，SHA `e15fd3e9cb40f69720f57388db6604057b5e7ef447cec1c79e1941c9c1897773`。固定版本取得 10 个块，11 次读取中 1 次失败，原失败保留；外档 SHA 与 18 个 ZIP 成员中的全部 17 条科学 manifest 逐文件 SHA 均核验通过。RESULT SHA 为 `3d5791c5edbbe465b772639a14ddc4d8681a650fdb55dbb90cef35bddbaae435`，原科学代码与协议和启动前冻结字节相同。

之后可以在这些已保存的真实隐藏表示上做严格的线性可行性、范数和门余量分析，无需新增 encoder 前向。但两行只能作历史诊断，不能据此证明修复具有未见样本收益。父模型原始训练 dataset bytes、上游预训练成员暴露证明与独立成熟未来验证数据仍是缺口。任何后续参数候选仍须另行冻结目标、有限预算与采用门。
