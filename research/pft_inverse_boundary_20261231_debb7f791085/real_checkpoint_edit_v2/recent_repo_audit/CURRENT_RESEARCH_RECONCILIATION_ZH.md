# 参数场编辑与当前 Hepta/HIA 进度对照

## 本次固定的审计范围

本轮重新读取六个相关仓库的分支头，并核对 PFT 原始推导、当前 Cell 审计、HCSN 直接权重研究、R4 行为结果、原生 HIA 数值结果和 binary64 转换文档。精确提交、文件链接与逐字节摘要见 `PUBLIC_SOURCE_MANIFEST.json`。随后本线程已将固定 kernel 修复提交到 hepta-runtime `0ee15de1a14a4099605fee887ae1ea8540ec587a`。

hepta-private-ci 从原审计头至 `91a95f4` 前进 166 个提交；Git compare 返回 300 文件，已达到该响应的文件上限。这是已知覆盖边界，不能把当前这几份重点内容审阅称为全部 166 个提交逐行审完。Hepta 的对应增量为 4 提交、36 文件；hepta-runtime 在本线程修复前的对应增量为 1 提交、2 文件。

## 1. 原始 PFT 与输入/答案反演的对象

当前 PFT 源文的状态包含参数、优化器记忆和训练上下文；观测是指定 token-loss 面板与 momentum 投影，后向量是终端损失和运行费用的条件价值。原源文已有特定全耦合标量族的明确适定性条件，也使用伴随反传。它应按这些已写明的数学对象继续研究，不能换成“给一个 prompt 和答案就唯一恢复全权重”的另一命题。

本线程已提交的端点反演分析给出三个实质区分：一般时间参数场有端点不可辨识自由度；固定规范并有充分连续观测的局部图可以反演；正则化或最小物理范数给出一个指定的编辑解。这三者分别回答原权重识别、局部求解和构造目标，不应混写。完整推导及原源文读取记录在同研究目录的 `theory/inverse_theory_ZH.md`。

## 2. HIA 已有可用的数值与权重编辑证据

当前仓库的 [原生结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91a95f434195d249c56f75e8a0da54df0572452d/research/hcsn_stem_weight_programming_20261231/evidence/native/NATIVE_PUBLIC_RESULT.json) 记录 95 次新的原生调用：60 次 Q30 kernel 资格调用，以及 3 次 F32 patch 加 32 次 Q30 前向的集成调用。整数参考不一致数为零；18 个拒绝保持全部状态字节；12 个 F32 参数字发生变化，反向 patch 恢复全部 672 字节。三项 lease 检查均已关闭。

该集成覆盖 168 参数的 HCSN belief 模块与 1–64 个假设的有界 Q30 算法。两模型、每个 16 个观测的有限精度复核最大 F64 绝对误差约 3.97e-8，所用门为 1e-5。编译器仍由 Python 宿主运行，数值算术执行原生 HIA 机器码；没有静默 Python 算术回退。本线程读取并核对这些已发布结果，没有把它们计入自己新增的模型调用数。

因此 HIA 在确定性参数 patch、版本/状态绑定、失败保留和有界数值内核上已经有具体用途。把当前 catalog 的 54 个整数/布尔/字节操作误读成“不能实现任何数值算法”是不成立的。[binary64 文档](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/docs/HIA_AGENT_BINARY64_NATIVE.md) 还实现了十进制到 binary64 位模式的整数转换与舍入；这项能力应与 GEMM、GELU、SVD 和完整训练算子分别记录。

接到本次 Laya 权重编辑还需要 768 维读出或完整首层的实际数值内核、对应 FP32 运算顺序、物理范数门与全链成本。语言本身不会增加端点观察所缺少的信息。

## 3. Cell 学习接口已经推进，但尚未与此编辑问题端到端组成

当前 [Cell 审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91a95f434195d249c56f75e8a0da54df0572452d/research/cell_system_review_20261231/CELL_RUNTIME_AUDIT.md) 报告已发布的原生测试，并追踪 typed readback、Sparse eligibility 与实际 learning producer。不能把整个系统描述成没有学习生产路径。已读取的 ProgramCellConfigV1 是有界离散状态/阈值规则程序，拥有明确的输入、规则、输出和状态上限。

本次 PFT 分片统计需要在此基础上绑定相同父权重、同一投影基、同一目标与全局权重、完整分片 roster、各原始 source，以及不重复的共同 prior。现有 Sparse 专用适配不自动提供 Temporal/HCSN 的 eligibility；普通任务 outcome 到 credit、真实参数 patch、独立接受和冷启动下一次使用，也还需要按实际 owner 逐项接通。

单机逻辑 owner、编译器可运行或某一模块的单元通过，都不能代替两个真实节点对同一个新编辑问题的执行与回收结果。

## 4. 行为实验会否决只看算术正确性的结论

仓库 [R4 结果解释](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91a95f434195d249c56f75e8a0da54df0572452d/research/cell_system_review_20261231/R4_RESULT_IMPLICATIONS_ZH.md) 记录了 HCSN 与 EWMA 在高 hazard 家族质量门上的失败。这不能通过报告静态家族平均增益来消除。该面板已经被观察，后续需要新数据才能重新声称独立评估。

本线程的实际 Laya 特征同样没有合格独立 holdout。98 次实际完整前向足以建立端口、投影、保护和构造实验，但尚未给出跨来源实际任务收益。需要保留两个层次的结论：解析/数值正确是必要条件，端到端质量与成本是另一个必须通过的条件。

## 5. 正在落地的具体连接

本线程已将真实特征接到受保护软 L2 降维与 Typed 块统计，并实际发现数值投影误差及有理消元超限。新的源 Gram 验证在原限额内通过两份真实记录，主路径 PRICE 保护也已加入最终接受条件。完整首层权重只读提取已完成；后续扩展端口将使用外积 Jacobian 与 Hadamard Gram，并单独记录新端口、原预算和因子可实现性。

这些变更推进可执行的权重编程路径。下一阶段的验收对象是实际数值修复、完整块成本、相同质量门下的方法对照、独立新任务数据和物理多节点执行；不以更新调度器或延长实验运行时长代替这些结果。
