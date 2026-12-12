# 对角导数 trace：本次已执行结果与边界

## 本次闭合了什么

在固定参数、固定行身份和连续观察序号下，真实 diag-SSM 的压缩导数 trace 可以与隐状态一起保存并恢复；终点的教学材料可以延迟使用，而不被随后更新的活动状态替换。
两例均从第 2 步快照在**新的 Python 进程**恢复，到第 5 步重建的 pending 快照与父进程逐字节一致。
子进程再推进到活动序号 7，把 pending 状态落盘后在**同一子进程的新对象**中重载；它对冻结终点 5 的 proposal 与父进程即时 proposal 逐字节一致。
这是新模块的生命周期验证；输入、参数和 BPTT/有限差分 oracle 来自 [#8211 的精确 head feccc43536ffe5e78a7faf88cf70d3caa6c9c286](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/feccc43536ffe5e78a7faf88cf70d3caa6c9c286/qualification/cell_derivative_eligibility_20261208)，没有新增独立任务或训练样本证据。

## 数值结果

| 复用案例 | 全参数坐标 | 对归档原 BPTT 最大绝对误差 | 对全部三档归档 FD 最大绝对误差 | 即时/延迟 proposal |
| --- | ---: | ---: | ---: | --- |
| diag-SSM seed 17 | 46 | 1.1102230246251565e-16 | 3.24573001808659e-9 | 字节完全相同 |
| diag-SSM seed 29 | 46 | 2.7755575615628914e-17 | 2.2697768109480876e-9 | 字节完全相同 |

每例包含 12 个 encoder 参数和 34 个 head 参数。两个 batch 行拥有各自的 h/e，共享参数并按已固定权重汇总梯度。
BPTT 比较阈值始终是 `atol=5e-12, rtol=5e-11`；三档 FD 每档全部坐标均须满足 `atol=5e-7, rtol=2e-5`，没有事后选取步长。
本轮重新计算的是新模块的原始梯度，旧 oracle 只读；没有重新运行原 BPTT 或 FD。

## 生命周期与错误前置拒绝

| 冻结检查 | 数量 | 结果 |
| --- | ---: | --- |
| 重复/跳跃序号、错误 stream、行顺序、恢复 stream | 5 | 全部在真实源方法执行前拒绝 |
| encoder 版本、恢复版本、参数 layout、head 版本 | 4 | 全部前置拒绝 |
| h/e 快照摘要变更 | 2 | 全部前置拒绝 |
| action、目标 ID、目标 mask、目标 weight、ticket | 5 | 全部前置拒绝 |
| taught 快照重载后重复教学 | 1 | 前置拒绝 |
| 缺失证据、缺失标签正文、正权重 all-allowed 行 | 3 | 保持 pending，不调用 head/loss |

17 个拒绝均核对精确错误码、前后快照字节相同、真实源方法调用计数不增加。首例另外验证调用方修改原 action 数组不能改变已冻结的 ticket。
目标 evidence ID 与标签正文承诺分别检查，因此相同标签不能替换成不同事件身份，相同事件身份也不能替换 mask/weight。
本轮正文原本存在于合成 fixture；“延迟”指交付/使用时序，不表示新获得独立 outcome。

## 实际工作量与环境

| 真实源码调用 | 次数 |
| --- | ---: |
| `Model.__init__` | 4 |
| `Model.initial_state` | 8 |
| `Model._step` | 20 |
| `Model._head` | 4 |
| `Model._coarsened_loss_and_gradient` | 4 |
| `Model.forward` / `loss_and_grads` / `fit_step` | 0 / 0 / 0 |

计数由真实函数 code object 的非替换 profiler 记录，父进程与两个新子进程分别记账后相加。构造函数正常返回 None，其余成功方法均有非空返回。
一次科学 campaign，2/2 attempted/completed/passed；优化器步 0、新 FD 调用 0、新独立任务 N=0。
科学主程序墙钟 `0.7786055459999943 s`；含解释器启动的 bootstrap `0.9763462859999663 s`；子进程树 user/system CPU 为 `0.8127979999999999 / 0.093986 s`。这些是观测成本，不是方法间性能基准。
环境为 Colab tomas CPU、Python 3.13.18、NumPy 2.4.6、Linux 6.6.159；不下载依赖、不用 GPU。自有 runtime/kernel 已由原控制器确认释放。

本例单份 e 为 `2×12×8=192 B`，活动 h 为 `2×3×8=48 B`；完整 dense encoder sensitivity 对比形状为 `2×3×12`，仅此数学数组为 `576 B`。
这不代表整个 API 节省相同比例内存或更快：每次 identity 读取 14,229 B 源文件并序列化/哈希全部 46 个参数（原始数值 368 B，另有 JSON/hex/layout 开销）；pending ticket 另保留终点 h/e/action，快照与日志还占空间。
本轮没有隔离测量各个 guard 的时间，也没有对 BPTT 做速度对照。

## 原件与保全

冻结 PLAN SHA256：`c5b20bc8f51f0f80ba31087c5681170dd340e488f4aa75bf03985f9a9d59bee5`。
冻结输入清单 SHA256：`aabf6f68ce5180bddad315a94b6efe87a30c234139c8b6ebcfae31a70e74d986`。
云端源码 SHA256：`1624b1d2b4f9388ad5af1caa7928e09b4d9d056fca3e2d131088ae797806fc93`。
原始 evidence archive：99,182 B，SHA256 `4674e9f50b4749bb2aff8f2c5e8292ff4049b7f7920ac231adc828b9016e23a1`。
原始结果 report SHA256：`ffd73d843cc47e4b8393b6dc90b83001684edecb7b23a514070fcc6e68709496`。
只读 QA 复核 19 个冻结输入、45 个结果文件、两例全部 92 个梯度坐标及三档旧 FD、字节恢复与方法计数，无模型 import 或重跑。

首选 sunfo 的 v1/v2 资源计划都在 allocate/execute 前返回 `NO_READY_ACCOUNT / ACCOUNT_OR_REQUEST_BUSY`。原控制器 probe 会非阻塞检查账户锁；evaluate 的 readiness 不是资源保证。
随后 tomas 两次新鲜只读探测均显示 active runtime=0；经明确授权仅切换资源账户、保持冻结科学源码/阈值/预算，v3 成功执行一次。
辅助远程 metadata 上传曾返回 INVALID_ARGUMENT；源码和完整冻结 archive 已逐字校验成功，不依赖该辅助文件执行。若干只读工具遇到连接关闭/失败，第二个下载 chunk 在相同不可变版本下重读成功；原错误均保留，没有重跑科学计算。

## 不能外推的结论

这是研究 Python adapter，尚未接入真实 owner 的 durable stream/目标授权/全局去重，也不是 production daemon 冷恢复。
快照 SHA 是外部已固定字节承诺；它不验证可信保管、目标真实性、新鲜性或反回滚。旧 pending 快照可以再次生成相同 proposal；仅 taught 状态内的重复教学被拒绝。
固定参数是数学前提。参数一旦改变，旧 e 不能不加处理地用于新版本；本模块拒绝，不提供跨版本在线精确性。
原 coarsened loss 支持 all-allowed 零信息目标；本接口的 pending 选择不改变该原合同。
冻结协议中“每个公开操作都复核模型”应精确读成状态变更、snapshot/restore 与 teach 入口；h/e 的复制 getter 和 ordinal getter 不重新验证版本，也不发出有效性凭证。这是范围澄清，不改变冻结源码或结果。
没有 Q32 更新、参数训练、独立 EVAL、采用或 RSI 证据。与原梯度等价是正确性结果，不是新的学习优势。
