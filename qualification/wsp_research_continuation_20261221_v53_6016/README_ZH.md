# Hepta Weight-Space Programming：V53 实际续研结果

**本版新增完成 CoreWSP 三个官方固定例子的完整复现、原件独立核验和 GitHub 发布，并重新读取 Pocket4 的实际训练状态。** 全部 147 个单坐标族的真实逆像编译、同架构 Adam 补充对照和 HIA 整数内核正在接续，尚未把源码准备计作执行结果。

## 1. CoreWSP 三个固定例子已实际复现

官方来源固定为 `CORE-COgnitive-softwaRE-Labs/corewsp@996acb066e45753a0e597afefd0709a8b194ee98`。正常 Colab 的唯一科学执行完成 3 次官方 evaluate、18 次 build、15 次 held-out forward 和 18 次 AUC；原程序、原 development folds 和 37 个官方文件保持不变。

| 固定例子 | development 行 | 五折平均 AUC | pooled OOF AUC | 全量参数 / 非零参数 |
|---|---:|---:|---:|---:|
| churn_split4 | 3333 | 0.9267693756411562 | 0.9097471665472306 | 34 / 19 |
| credit-g_split4 | 667 | 0.7711130176161062 | 0.7699785867237687 | 46 / 46 |
| blood-transfusion-service-center_split4 | 499 | 0.750309877955759 | 0.7466497125165856 | 210 / 106 |

三个例子的五折、平均与 pooled AUC 原字一致。三个 full-development 模型的结构、全部前处理数值、W/b 及完整保存 NPZ 容器也与官方 locked 文件逐字一致。18 个模型全部保全，其中 15 个折模型作为本次原始产物保存；官方没有提供它们的逐折权重对照，本版没有声称完成不存在的对照。

构建 delegate 的实际 CPU 合计为 0.147075858 秒，完整 worker 为 2.228145447 秒、wall 为 3.238305484 秒。两者有包含关系，不能相加。这个构建计时不包含作者历史 GPT 构造、搜索与选择费用，也不包含本次资源分配、上传和完整收回，不能据此计算“相对训练提速倍数”。

运行端已通过正常 collect 并确认释放，无缺失产物。root 又独立读取完整 125 成员归档，核验 124 载荷 SHA/CRC、6 个物理页、45 个逻辑对象共 145929 字节、18 个 NPZ 的 CRC 和 148 个事件；没有增加模型、构建或 AUC 执行。

源码、固定协议和结果已发布到 [HeptaRuntime aefd82c](https://github.com/TrillionniumFoundation/hepta-runtime/commit/aefd82c14409c87e9e1fcd2f316065e2d4ca71e8)。[完整方法与结果](https://github.com/TrillionniumFoundation/hepta-runtime/blob/aefd82c14409c87e9e1fcd2f316065e2d4ca71e8/experiments/weight/corewsp_official_three_fixtures_20261221_v1/README_ZH.md)包含全部调用、失败保留和成本口径。完整实际私包 SHA 为 `4f287451bd06ed1c0c0adbcb5d93bfd8a1a1b196f985b609220d2da629292e97`，772890 字节，Library ID 为 `libfile_fde3_f-1ff7afc01a148191b24f8bdd89edab35_8da960a3c0b48191a74898256d846263`。

这一结果关闭了三个已公开固定程序的复现环节。三例均为已曝光 development 数据；整篇论文的全部任务、未发布的原训练控制、GPT 从零构造，以及 Hepta checkpoint 的质量提升仍须分别验证。

## 2. Pocket4 当前读取结果

本轮重新读取 control、evaluation、input 三个完整状态文件，分别保留其版本、完整内容及 SHA；它们是依次读取的独立文件，不是跨文件原子快照。源对象自行报告的纽约时间为 `2026-12-21T06:11:40.365-05:00`，这里保留源时间，不将它替代会话客户端的当前日期。

| 项目 | 本次完整读取 |
|---|---|
| 训练 | WAITING_FOR_NEW_MATURE_LABELS；114 completed、2 failed、0 running、0 admitted |
| 候选 | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`，与此前相同 |
| 成熟标签 | 0；new mature rows 也是 0 |
| 资源 | 当前 resource blockers 为空，manual hold 不存在，MemAvailable 11594711040 字节 |
| 当前行情段 | 276 条 FAILURE、0 条 QUOTE，全部为 SOCKET_CONNECT_FAILED，CAPTURE_UNAVAILABLE |
| 评估 | 71 REJECTED，累计 observed 1005、censored 3431，0 active prediction worker |
| 采用与交易 | promotion=false、automatic_trading=false、broker_orders_sent=0 |

本次段 ID 为 `segment-1797850124539360780-480034db`，不同于旧采样段，不能用不同段的计数相减估算本轮新增失败。资源摘要的 `worker_launch_authority=false`，`source_check=NOT_PERFORMED_FOR_STATUS`；资源门为空不代表当前输入已满足训练或预测条件。旧候选的 NO_FORWARD_TRIAL 是历史注册记录，仍不构成新模型性能评价。

因此 Pocket4 当前实际障碍仍包括行情连接与成熟标签供给；仅编辑权重不能产生这些缺失的观测。本轮只读，没有启动训练、修改候选/服务/门或发送订单。

## 3. 原生 HIA 的下一接缝已明确

本轮读取的服务 backend contract 是 Core v1–v8、整数/布尔标量入口、最多一个结果；主线 Hepta 已有 v9 catalog。现有 `weight_linear_forward` 工具说明明确为 Rust F32 线性前向。三者不能合并计算为完整 HIA 权重编程已实现。

保留的 manifest 和五份 profile 读取成功；单独 backend describe 的原始 job 因安装解释器路径缺失而 exit 127，未执行编译。只观察该原请求，没有反复重新执行。当前独立机器验证覆盖有界 unsigned 无环标量函数，尚不能直接覆盖通用 26-limb 外部入口和循环求解器。

下一实现增量是已资格化精确 F32 投影的整数核心，保留开放/闭合端点、正负号、零、subnormal、有限上界和小商语义。程序编译正确性与有意修改参数后的质量门分别建模；参数恢复与 Belief/Reset 动态状态恢复也分别处理。完整接缝与证据见本版 `HIA_WEIGHT_PROGRAMMING_CAPABILITY_BRIDGE_ZH.md`。

## 4. 当前继续推进的实质工作

| 目标 | 已取得的证据 | 当前剩余环节 |
|---|---|---|
| 真实 Q56 族 | V52 两个原生端点、319 状态同策略和整个 4339 字区间价值平台证明 | 该区间不能继续增加同一固定策略价值；转向其他族/表示合同 |
| 全部 147 族 | 59 份原件、共同父 563a、52 空族/95 非空族与共享数学资格；真实 binder/codec 源码正在审阅 | 冻结完整执行封套，实际编译全部逆像和 safe→safe 在内的策略切换，核验独立 Q56 参考 |
| 最新官方方法 | CoreWSP 三例完整原程序、原 folds、模型/AUC 精确复现 | 原论文 gradient trainer 未公开；补充对照须独立标识并实际执行 |
| 训练比较 | 同逐折 pre/层宽、三 seeds、固定末点与费用分层的方法和解析反传核心已写 | 独立梯度功能资格、完整 driver/封套和真实三例结果；不得冒称端到端等成本 |
| HIA 原生规划 | 已有研究内核/owner 结果；本版明确当前公布契约与 ABI 边界 | 精确整数投影原生化、完整参数/动态状态接缝和当前服务资格 |
| 端到端 NDU 与 Trader | 原 177 世界完整负例和全部限制继续保留；Pocket4 新完整状态已读 | 跨世界质量保留、独立未见证据、实际数据恢复与未来效果 |

全部 147 族是独立单坐标族，不是 147 字同时修改。预期每族策略切换数的有限上界不等于实测结果；尚未运行的候选、训练、全局 NDU 最优性和生产采用均没有记为完成。后续按冻结源码、真实执行、完整证据及实际质量继续推进。
