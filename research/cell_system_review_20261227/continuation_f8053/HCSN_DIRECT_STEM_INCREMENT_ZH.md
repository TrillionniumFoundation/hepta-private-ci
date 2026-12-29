### 5.4 新主线已具备三档直接赋权事件骨干与真实 GPU 资格

固定 main `19483cdcabd83d29644c86a4ff642085303072c8` 已把 `143a05e…` 的事件 HCSNStem 架构复用为三档可物化模型：实际参数分别为 **100,824,092、503,687,196、996,692,508** 个 Float32，包含每层四个稠密矩阵、输入投影及七个四维读出。它保留每坐标的 `(b,ready)` 更新状态；32 维输入和七族名称对应显式数值探针。参数由解析正交基与更新动力学契约直接赋值，构造不用标签、梯度、随机权值或 GPU；这新增了真实矩阵骨干，参数量不表示已学到同等数量的知识。[S15]

构造器逐片写入完整张量；消费者核对源、清单、全部载荷字节、类型、形状及计数，在 CPU 上完整覆盖空存储后才返回模型。它没有重新推导每个权值公式，元数据也不能单独证明历史执行过程。三个小规模构造测试通过，其中 37,212 参数实物检查点完成往返与分块一致性，Float32 输入投影和读出的逆关系最大误差约 **3.11×10⁻⁸**；这与后续全尺寸执行是不同层次的证据。[S15]

进一步逐项读取三份实际 GPU 结果，而非只看进程汇总：三档均在 **AMD Radeon 890M** 上完成只读验证，冻结输入形状为 **[4,6,32]**；全部 **104、128、160** 个线性站点被调用。顺序、并行和逐步执行、因果前缀保持、有限历史影响、冷加载、受保护的局部 ACT 读出编辑及回滚均通过相应检查。CPU/GPU 输出最大绝对差约 **2.38×10⁻⁶**。外部资格子进程墙钟分别为 **10.67、26.11、52.58 秒**，包含加载、校验、编辑、传输及多次前向，不能当作单次推理速度。[S16]

这关闭了“三档真实参数能否完整构造、装载并进入数值计算”的缺口。对限定输入和初态，由实际 Float32 系数行范数独立算出的实数域隐藏态上界约 **6.191、6.534、6.774**，均低于 8；它不自动涵盖任意长浮点累积误差。数值探针不是语义预测器，有限锚点编辑与非零历史影响也不等于新知识泛化或长期有效记忆。新结果明确没有任务质量、校准、NDU 效用或生产准入主张，因此不能沿用旧训练分支的质量分数；完整事件骨干的 HIA 执行、七族真实任务收益、学习保持与 RSI 交叉评估仍须分别完成。[S15–S16]

## 固定源索引

- **S15**：[直接赋权事件骨干的设计、构造及证据边界，固定 19483cd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/DESIGN_AND_PROVENANCE.md)；[构造资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/CONSTRUCTION_QUALIFICATION.json)；[解析赋值构造器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/tools/hcsn/direct_stem_20261227/program.py)；[严格装载消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/tools/hcsn/direct_stem_20261227/consumer.py)。
- **S16**：[全尺寸外部资格进程成本，固定 19483cd](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/full_scale_execution.json)；[0.1B 实际 GPU 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.1B_cuda.json)；[0.5B 实际 GPU 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/0.5B_cuda.json)；[1B 实际 GPU 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19483cdcabd83d29644c86a4ff642085303072c8/research/hcsn_foundation_20261227/direct_stem/remote_evidence/qualification/1B_cuda.json)。三档为同一冻结有限输入合同的数值资格，并非独立任务效果样本。
