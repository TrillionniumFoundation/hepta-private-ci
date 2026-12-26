# v4 三偏置程序：独立数学与封存前静态审查

审查结论：在本次记录的源码身份下，未发现阻止封存的科学或信息流 P0。可冻结协议，完成预注册发布后再执行独立质量试验。本审查没有生成新 world，没有拟合、运行 Actor、读取新测试收益或更改任何候选。

## 审查范围

逐项阅读了 `bias_program.py`、`semantic_actor.py`、完整 `run.py`、`cloud_entry.py`、`statistics.py`，以及 host 的协议准备、下一阶段 packet 构造、实际限额执行器。比对已有功能资格的 13 个源码身份，均与当前文件一致。全部 Python 源通过 AST 解析。`context.py`、`worlds.py`、`checkpoint_edit.py`、`io_helpers.py` 和八个原模型/环境定义文件与已完成 v3 的对应文件逐字一致；统计实现相对 v3 仅修改 schema 字符串。具体身份保存在 `V4_STATIC_REVIEW.json`。

本审查也独立复核了 `BIAS3_V4_DESIGN.zh.md` 与 `SEMANTIC_CONTINUATION_GATE_DERIVATION.zh.md` 的命题前提。它们给出了有限图的调用次数约束，不是收益或所有未来状态的保证。

## 数学合同

五个预声明程序只修改原模型的三个 continuation 偏置，γ 固定为 `{1/1024, 1/256, 1/64, 1/16, 1/4}`。其他 4,321 个网络 F64 字及非网络字段受保护。程序生成没有 teacher、Gram、梯度或参数拟合；后续选择依赖行为反馈，不能称整个方法完全不使用数据。

实数共同平移保留 continuation 内部的首个最大值，但最终 Actor 使用保存的 F64 参数和 F64 输出。保存偏置共同下降也不能独自证明 continuation 胜者不变。功能资格中的预设反例成立：矩阵积为 `[1,1]`，原偏置为 `[0,3·2^-55]`，原输出均舍入为 1；减去 1/4 后输出为 `0.75` 和 `0.7500000000000001`，首个 argmax 改变，尽管两个实际保存偏置变化都精确等于 −1/4。

程序因此逐状态检查更直接的充分条件：**候选选择 continuation 时，必须等于原策略在该状态选择的动作**。在同一初始状态、同一受控转移 law、同动作的随机性耦合、完整有限可达图均通过此检查的条件下，可以归纳得到候选 continuation 路径是原策略 continuation 路径的前缀。包括最终 terminal 在内的调用次数逐路径不增加。边费用非负时，累计 continuation 边费用也不增加。这里的“前缀”不要求候选提前 terminal 等于原策略未来最终 terminal。

该证明不推出均值、CVaR 或完整 J 改善。测试对每个 law 的精确调用 PMF 再作检查是有用的交叉核验，但不能把有限图结果提升成实际市场的普遍结论。原信任球继续按 `Fraction(saved) - Fraction(before)` 的实际变化检查，不以理想 `3γ²` 代替。

## 四阶段信息流

1. `programs` 只接触去 nominal 的 learner checkpoint、固定 γ 菜单和源码。它保留零编辑原 gzip 字节身份，生成五条实际写回程序；没有 world、收益标签或测试 law。
2. `select` 只使用新的 16 个选择 world。所有五个程序均进入实际 Actor 评价；资格失败的原动作和 PMF 仍保留，不能静默替换为 E6。选择同时要求完整选择图的 prefix/score 资格和均值、pooled CVaR95、调用门。只有 J 严格超过 E6 才选程序，否则回退 E6；同分按预声明 γ 顺序。
3. `materialize` 在候选 seal 后才读完整原 checkpoint 和 nominal。它核对去除 nominal 后的模型语义与实际三个偏置字，比较完整/learner 模型的原 Actor 输出。下一阶段 packet 同时绑定 seal、物化回执与两份输出归档。
4. `evaluate` 验证封存与物化后才生成新的 64-world test seed。所有八个逻辑臂均被报告，包括 E6、零编辑、五个 γ 和封存 selected；只对完整 checkpoint 字节完全相同的臂复用动作。失败资格与原始 PMF 继续保留，不重选 γ。selected 任一语义门或任一 law 的均值/风险/调用门失败，只恢复研究 staging 副本；不可变候选和失败证据保留。

路径前缀资格按原 Actor 的实际动作与固定合法 mask 计算。每个 unique model/world 在所有 physical state 上调用原 predict，只有受保护的 representation 缓存；另有三个未缓存原 predict 比较。这不是未执行模型的残差分数近似。

## 统计、资源与回滚

主比较是 `semantic_selected − E6`，五个 γ 的比较是预声明探索项；没有同目标 Adam 臂，不能将本试验称为已证明替代传统训练。统计沿用 whole-world 配对 bootstrap：同一重采样权重用于所有臂和 law，重混合完整 PMF 后再算 CVaR；区间为条件于冻结选择的 pointwise 近似区间，没有同时显著性保证。

底层恢复要求当前 candidate 与 before 两端身份匹配，返回完整原 gzip 字节，并由 staging 原子替换后重新核验。源码保留零编辑完整字节身份以及 4,321 个未编辑词的逐位保护，含带符号零。未部署模型，未触碰交易或服务权限。

cloud wrapper 在导入 NumPy 前约束线程并在所有后续阶段核对真实 runtime。已审本地 fallback 对每阶段实际设置 CPU 45/46 秒、wall timer 60 秒、AS 1 GiB、单文件 4 MiB、单核 affinity 与 nice 15；输出归档各不超过 4 MiB，总输入不超过 8 MiB。限额失败只应报告未完成，不放宽预算或私下改源码重试。

## 已有功能资格的证据范围

资格文件报告的是已保存旧 TRAIN world 的 711 个 physical / 780 个 augmented state，五个 γ 全部通过 prefix/score 检查。六个 unique checkpoint 共 4,284 次原 predict，其中包括 18 次未缓存 probe；原 representation 编码 711 行。没有新 world、没有参数拟合、没有新 test 读取，也没有比较质量目标。当前 JSON 记录的 CPU 为 **1.949876186 秒**；它与口头早期估计应分开。

这些数据支持程序的真实写回和该旧有限图的功能资格，不构成新 16/64 world 的质量结果。本审查不要求重复此资格，也没有据此选择 γ。
