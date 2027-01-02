# 固定研究树补充审阅：影响 HCSN 干细胞选型的三项约束

## 身份与范围

审计入口固定为 `38d2d0709b4ec52dda4a4b69e94ef05a4931cf49`，四份入口文件为 CORE_PROVENANCE_ZH、MODULE_PROGRESS_207、MODULE_PROGRESS_FAILURES_AND_UNKNOWN_207、CROSS_REPOSITORY_DISCOVERY；其研究源码基线为 `8403ecd72bcc57559ac3b1a6cea24184d46dd1c1`。本轮只阅读这些入口与三项相关原始源码/结果，未重跑模型、测试、证明或 207 目录扫描。下述“架构决定”是基于原件的工程推论，不是新实验结果。

入口审计实际覆盖 152/207 个模块的进度内容，另 55 个仍属目录级未知；跨仓索引查询涵盖 37 个可访问仓库，部分结果截断或索引提交落后。它不能支持“全 GitHub 没有其他能力”的结论。原始报告入口见 [CORE_PROVENANCE_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/38d2d0709b4ec52dda4a4b69e94ef05a4931cf49/research/hcsn/audit_fbsde_20270101_ee51/CORE_PROVENANCE_ZH.md)。

## 1. 长期记忆：有可计算的遗忘界，但当前实际模态库没有实用遗忘时限

**已核实能力。** memory_regeneration 的 bounds.py 接受明确的 hazard 上下界与记忆系数，以高精度构造正耦合常数和归一化 W1 距离界。低通坐标 Q′=λ(R−Q) 与原始坐标 q′=−λq+R 的参数转换被明确区分。当前原始坐标的 b/λ 在高精度域计算，避免先用 F64 除法再升精度。

**限制。** RESULTS.local.v1 中 130/130 检查通过，但实际 111/151 模态低通库的 log10(η) 约为 −326972.525、−2935250.483；η 转 F64 均为零，归一化 W1 上界在 t=10^8 仍为 1。原始坐标转换随后另做 v2 修复并通过 19 项针对性检查：111/151 模态 C 分别变化约 +1.98326、−1507.78456；低通结果不变，修后原始坐标 η 仍不能表示为正 F64。因此不能将旧 v1 的 bounds.py 身份当成修后身份，也不能将“η 理论正”解释成实用 warmup/遗忘时限。零发放控制还显示 W1 可衰减而 TV 始终为 1，二者不可互换。

**架构决定。** 不因模态数更多或渐近界成立就默认让每个干细胞继承同一超慢记忆库；记忆配置必须携带任务时标与状态有效期语义。分化改变模态基、衰减率或坐标制时，需要定义状态迁移或重置，不能用“等待一段时间即自然洗掉旧态”代替。精确兼容克隆应继续保存状态身份、年龄和历史来源。这里证明的是当前显式界缺少实用保证，**不是系统已经被证明不遗忘或不稳定**。

原件：[bounds.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/memory_regeneration_20261229_r2/bounds.py)、[RESULTS.local.v1.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/memory_regeneration_20261229_r2/RESULTS.local.v1.json)、[RESULTS.raw_conversion.v2.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/memory_regeneration_20261229_r2/RESULTS.raw_conversion.v2.json)。

## 2. 概率坐标直接构权：修正读出域有效，仍未形成开放语义基座

**已核实能力。** probability_revision 在冻结的 32 维特征及其常数项上，用中心化 SVD/ridge 直接求 33×256=8448 个读出参数，再做单纯形投影与均匀平滑。直接构权分支无优化器；包含 BP 的实验是比较臂，不能全部归为无梯度成果。旧 log-target/softmax 与新 probability-coordinate/投影是不同解码契约，权重必须连同目标编码和读出变换交付。

两种 seed 的机器结果如下，NLL 越低越好：

| 分支 | 已暴露 Alice 测试 NLL | 外部 Oz 诊断 NLL |
| --- | ---: | ---: |
| 修正后的直接概率头 | 2.99475 / 2.99745 | 2.97321 / 2.99146 |
| 交叉熵 BP 全模型比较臂 | 2.71381 / 2.70352 | 2.71604 / 2.72366 |
| 同池 bigram | 2.37733 | 2.44592 |

它大幅优于旧直接头的约 4.75–4.77，但仍未超过 CE 或 bigram。所有新头的 backbone_trainable_parameters=0；这不是新语义状态、嵌入或记忆动力学的直接写入证明。16 个 ridge/平滑候选由验证集选择，测试前锁定；已暴露 Alice 不是新盲测，Oz 是一项外部诊断。SVD 本身约 0.06–0.07 秒，而验证选择约 9.85–11.79 秒，不能仅用解线性方程的时间代表端到端成本。

**架构决定。** 复用这种构权方式作为明确类型的局部读出/参数编译器；artifact 身份要绑定目标坐标、归一化、投影与解码，不只绑定权重数组。不能依据这个结果把冻结 32 维状态特征认定为已获得开放语言知识的 foundation model，也不能据此宣称胜过 Transformer。主干选择和语义覆盖证据须与头部代数拟合的成功分开记账。

原件：[RESULTS.colab.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/integrated_operator_20261229_r2/probability_revision/RESULTS.colab.json)、[probability.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/integrated_operator_20261229_r2/probability_revision/probability.py)、[fit.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/integrated_operator_20261229_r2/probability_revision/fit.py)、[experiment.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/integrated_operator_20261229_r2/probability_revision/experiment.py)。

## 3. R19 精确时刻：修复已经生效，elapsed 表示属于模型状态契约

**已核实修复。** 当前 transient_reference.py 从输入 F64 的精确有理数表示构造初始 elapsed、refractory 边界及每一层剩余时间，完成相减后才转一次 F64；entropy_control.py 复用同一时间构造。不能把修前问题写成当前仍存在。

两个原始反例说明修复的语义重要性：

- 首次窗口应为 5×2^-54，旧路径得到 4×2^-54，尾概率由旧 0.4795001222 改为 0.5270892569。
- 总 elapsed 为 1+2^-53 时，提前舍入会吞掉第二次事件的 2^-53 窗口；旧第二事件尾概率为 0，修后为 0.3173105079。修复没有依赖事后归一化掩盖质量差异。

修后原始 RESULT 为 820 项、0 失败，含 526 数值、74 舍入、14 守恒、6 兼容、4 参考收敛及 196 结构检查；34 次入口调用中 30 返回、4 预期拒绝，最大执行的 scaled error 约 1.065×10^-15。范围是 16 个配置、至多两层及 80/120 位参考。极小时间的质量/CDF 支持不等于所有密度都可由 F64 表示。

**架构决定。** 干细胞的状态/检查点接口须标明时钟域、分辨率、事件年龄、边界扣除次序；不能只携带已舍入的 elapsed 标量后假定可恢复同一状态。前向核与控制/价值读出应共享同一时间解释。不同核仍各自有单位与验证范围：例如主干的 model units 不能默认视为物理秒，Pair 的 u64 时钟契约也不能直接套用 R19 结果。此次 R19 资格没有覆盖 Scheduled/FrozenFixedQuadrature、rate edit、HIA/Rust 或真实 owner，不借旧 341/299/726/3265 计数声称继承资格。

原件：[修复说明](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/stateful_linear_operator_20261231_r19/exact_elapsed_20270101/README_ZH.md)、[PROVENANCE.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/stateful_linear_operator_20261231_r19/exact_elapsed_20270101/PROVENANCE.json)、[RESULT.json](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/stateful_linear_operator_20261231_r19/exact_elapsed_20270101/RESULT.json)、[transient_reference.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/stateful_linear_operator_20261231_r19/transient_reference.py)、[entropy_control.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8403ecd72bcc57559ac3b1a6cea24184d46dd1c1/tools/hcsn/stateful_linear_operator_20261231_r19/entropy_control.py)。

## 本轮核验与交接

三项补充约束共同支持“状态契约明确的主干 + 专用可构权核/读出 + 独立执行 owner”的组合；它们不替代已审的 HCSNStem/Program、Pair、natural_inputs 或 full-state 核。主干 model units 与物理时钟的区分沿用主代理对 model.py/config.py/program.py 的独立审阅，本轮未另读该三文件或追加资格。

随附 SOURCE_RECEIPTS.json 保存六份关键源码的 Git blob、字节数、SHA-256：全部与固定 GitHub 原件及相应研究记录的科学执行身份一致。v1 记忆结果的旧源码身份与 v2 修正身份明确分开。所有数字来自既有原始结果；本轮新增操作仅为读取、摘要、哈希校验与保存备忘。
