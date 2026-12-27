# T5：统一实际步长后，递归信用尚未取得稳定优效

T5 已在 HeptaRuntime 管理的 Colab CPU 运行时完成。原始 24 个新任务族、四种信用规则、raw 与 L2 normalized 两个优化器全部保留。主要比较为 normalized recursive − normalized unit：平均 **+0.0000718116283**，16 胜、8 负，预设分层配对 bootstrap 95% 描述区间 **[-0.0000144403357, +0.000159720236]**。区间跨零，不能据此判定递归信用在该任务族有稳定终局优势。

raw 组再次得到 unit 在 24/24 个任务族超过 recursive，平均差 **−0.0514247698**。等实际步长组的差异缩小，支持继续把方向和幅度分开研究；这不是一个已估计的因果中介比例，也不说明一般任务上两种方向等效。

## 1. 冻结、执行与数据范围

训练前源码冻结提交为 `781f9b6a390f4c5bef07219d1363055d9b66efc8`。原 [PROTOCOL.json](PROTOCOL.json)、[SOURCE_LOCK.json](SOURCE_LOCK.json)、[STEP_CONTROL.md](STEP_CONTROL.md) 不作事后改写。

| 项目 | 实际范围 |
| --- | --- |
| 新任务族 | 24，seed 275001–275024；gamma 正负各 12 |
| 模型 | 已知两状态、两动作、H=10，F(c,z)=c+0.6z+gamma z² |
| 训练／后生成评估 | 每族 12／32 个世界；192 个 fit 全部保存后才生成评估世界 |
| 更新 | 每个 fit 48 步；192 条参数链、9,216 行更新 |
| raw | 原始平均梯度，学习率 1/16 |
| normalized | 平均梯度 L2 归一，学习率 1/64；实际 Q32 步长由整数平方界检查 |
| 实际 native | raw 9,216 + normalized 9,216 = **18,432**，全部有持久 intent 与 validated return |
| 训练前预检 | 另有 20 次 native，属于冻结前步骤合同检查，不混入训练调用数 |

四种信用方法是 recursive、fixed_discount、unit、shared_broadcast。前两种近似方法只替换跨期传播因子，局部 b 保持原定义；shared_broadcast 将两个正确递归分量平均广播。Forward、信用与独立 sensitivity 仍用 Python binary64；固定 HIA ELF 执行 Q32 delta。

同一操作者控制任务生成和评估文件，属于开发评估。新种子和后生成评估顺序提供冻结设计下的隔离，不构成独立数据保管或外部确认。

## 2. 全部终局结果

| 优化器 | 信用方法 | 平均评估 NDU | 平均超过初始值 | 改善／恶化任务族 |
| --- | --- | ---: | ---: | ---: |
| raw | recursive | -0.0145255187033 | 0.0182051329400 | 24 / 0 |
| raw | fixed_discount | -0.0143447555713 | 0.0183858960720 | 24 / 0 |
| raw | unit | 0.0368992510596 | 0.0696299027028 | 24 / 0 |
| raw | shared_broadcast | -0.0231210899836 | 0.00960956165969 | 22 / 2 |
| normalized | recursive | 0.0225877501495 | 0.0553184017928 | 24 / 0 |
| normalized | fixed_discount | 0.0225926064609 | 0.0553232581041 | 24 / 0 |
| normalized | unit | 0.0225159385212 | 0.0552465901645 | 24 / 0 |
| normalized | shared_broadcast | 0.00248122566882 | 0.0352118773121 | 23 / 1 |

| 同优化器内 recursive 减比较方法 | 平均差 | recursive 胜／负 | 预设 95% 描述区间 |
| --- | ---: | ---: | --- |
| raw − fixed_discount | -0.000180763132 | 11 / 13 | [-0.000537811737, 0.000166354076] |
| raw − unit | -0.051424769763 | 0 / 24 | [-0.062254293706, -0.040420148193] |
| raw − shared_broadcast | 0.008595571280 | 24 / 0 | [0.004586797016, 0.013633261915] |
| normalized − fixed_discount | -0.000004856311 | 7 / 17 | [-0.000009249581, -0.000000721069] |
| normalized − unit，主要终点 | 0.000071811628 | 16 / 8 | [-0.000014440336, 0.000159720236] |
| normalized − shared_broadcast | 0.020106524481 | 22 / 2 | [0.011672887799, 0.029583387522] |

区间以任务族为配对单位，在两个 gamma 层内各重采样 12 个族，固定 seed 775001、10,000 次重采样。次要比较没有多重比较校正，不据其单个区间选择“优胜方法”。不同优化器使用不同明示学习率，跨优化器分数只作描述。

所有方法本批都未观察到负的一阶参考方向，但 shared_broadcast 的后生成评估仍有恶化任务族。当前点方向正确不足以保证新世界的终局收益。normalized fixed_discount 的均值略高于 recursive，不能把正确求导直接等同于有限预算下最优终局泛化。

## 3. 实际步长、参数投影与成本

normalized 的 4,608 步全部通过

    (2^32/64 − 4)^2 <= delta_0^2 + delta_1^2 <= (2^32/64 + 4)^2.

这组没有零梯度、delta clipping 或参数投影。记录的整数平方范数范围为 `[4503599445572378, 4503599625876880]`。raw 的 unit 组有 **72 个分量**发生参数投影；这是分量计数，不是 72 个任务或完整步骤。其他组没有参数投影，本批全部组均无 delta clipping。

| 成本记录 | 实测 |
| --- | ---: |
| 云端 launcher 统计的子进程 CPU | 69.191160 秒 |
| launcher 子任务 wall | 222.770550489 秒 |
| 训练程序内部 CPU／wall | 69.074396164／222.593384915 秒 |
| 本次独立记录审计 CPU／wall | 4.490112658／10.145802907 秒 |

训练成本包含每个世界的独立 sensitivity 诊断与持久日志；native 单次时延、金额、能源和完整产品服务成本没有从这些总量中反推。训练子进程实际 limits 为 CPU 220 秒、wall 240 秒、address space 1 GiB、单文件 32 MiB。请求外层 timeout 300 秒，运行时 profile 600 秒。CPU 与 wall 各有自己的上限。

## 4. HeptaRuntime 资源记录

初次 qiqian 计划因现有运行时不属于本请求、没有 ready account 而拒绝。再次逐项评估时，三个 Kaggle 账户均记录 HTTP_ERROR，sunfo 忙，tomas 没有活动运行时且明确 ready；随后显式为 tomas 建立新请求，没有接管其他任务运行时或自动轮转身份。

- 请求：`cells-3aaa-t5-20261227-tomas-v1`。
- provider job：`5c04d3a0-63db-47fe-90d5-0b912a52c69b`；实际 submit 一次。
- 原执行 host job：`1a2b711a840-d253-3ce94`。
- 原收集 host job：`1a2b71b5f77-d253-3cf99`；最终 `COLLECTED`。
- 收集回执确认本请求拥有 runtime 与 kernel；释放一次，最终 `released`，时间 `2026-12-27T10:46:11.246301+00:00`。

执行期间另一次只读 inspect 因原 execute 持锁而返回 ACCOUNT_OR_REQUEST_BUSY。该拒绝保留，不作为另一次训练失败或零成本运行。

完整计划、评估、执行、inspect 拒绝与收集记录见 [cloud](cloud/)；原始结果归档为 [hepta_t5_artifacts.tar.gz](cloud/hepta_t5_artifacts.tar.gz)。

## 5. 独立核验与原件身份

原归档 **2,289,259 bytes**，SHA-256 `f8b085a707c4c9d790f168fd095fdda8ae9a37ba0ec7986a8cc8866a4039b8c3`，Git blob `af19e2a909f885a462179c3c3b37d1133d257b67`。35 段下载均绑定同一远端文件版本并核对分段 SHA，合并后核对完整身份。归档 15 个 manifest 成员全部通过。

[audit_records.py](analysis/audit_records.py) 独立核对全部 native 三次 toward-zero 乘法、限幅、日志时序和返回，重建 192 条参数链、计数与实际步长，并用单独 Bellman 实现重算全部评估分数。最大分数差 `2.7755575615628914e-17`；六组配对 bootstrap 摘要复算差为零。源锁的 16 个文件、云端 source/payload 与 release 回执均匹配。完整回执见 [AUDIT.json](analysis/AUDIT.json)。

这次审计没有重复 native 执行、训练或全部梯度计算，不增加独立任务样本。原训练每步的梯度参照检查、冻结前精确检验及其原结果分别保留。

## 6. 对下一步开发的影响

T5 关闭了本固定任务族中“是否真正做过等实际步长对照”的证据缺口。它保留 T4 的负结果，并说明需要继续把梯度正确性、优化几何、终局泛化和完整成本分别验收。

下一项机制工作转向 PRED 的学得转移／奖励／终值误差与实际行为反馈。新 [模型误差信用推导](../estimated_model_credit/THEORY.zh-CN.md) 将误差同时传入价值、局部信用、跨期传播及初始分布，并给出实际更新的方向与有限步下界。模型假设、数据支持和估计精度需在后续实验中显式验证。

原计划的记忆巩固、可变连接图和多代改进器分别保留在 [实验映射](../EXPERIMENT_CROSSWALK.zh-CN.md)，本 T5 没有替代这些验收。真实生产 Generator/Observer/Evaluator、非线性 NDU 注册和独立采用仍由对应生产链交付。
