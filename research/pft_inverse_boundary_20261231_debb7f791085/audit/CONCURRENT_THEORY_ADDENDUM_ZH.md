# 并发端点与观测一致性理论补充审计

2026-12-31。固定 hepta-private-ci 提交 [5b62ef98451d809948b9cb8844b3e9df99b565a4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5b62ef98451d809948b9cb8844b3e9df99b565a4)。父提交为 e029ba61a8de688f6f6818db37c917d352f2cf4b（本轮同步结果）与 fb8d288dbbd2b29f27eaee1b016c8f20cf52a5e7（并发理论）。与第一父比较，仅新增19文件、2,158行，零修改、零删除；没有覆盖本轮q、结构和同步结果。

本项只读清单，完整选读README、两篇核心理论及发布manifest；不重做其独立审阅、有限代数或任何模型实验，不修改已完成主报告。发布manifest声明打包阶段新增科学执行为0。

## 新内容及其适用条件

- **完整端点与预条件固定点分开。** 对 T(z)=z+A(y−F(z))，固定点只推出 A(y−F)=0；A须在允许残差空间上单射，或另外检查全部原始残差。矩形A可以抹去不相容残差。若可微观测J有非零核，则DT在核方向等于恒等，不能把局部低维收缩推广到完整开放权重邻域。源文另明确区分argmax排序和随机采样的似然信息。[端点理论，第1—2节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b62ef98451d809948b9cb8844b3e9df99b565a4/research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1/endpoint_retention/THEORY_V1_ZH.md)
- **分片必须绑定共同完整输入。** F₁(z)=2z、F₂(z)=z、A=(1,−1)时，同输入映射为零；混用上一拍F₁和本拍F₂、恒等项，得到 zₖ₊₁=2(zₖ−zₖ₋₁)、zₖ₊₄=−4zₖ。每片延迟一拍也不够；这改变了算子，并非原收缩定理失败。允许异输入须额外计入逐观察Lipschitz界乘|A|及版本偏差，不能用抵消后的q代替。[一致性理论，第2—4节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b62ef98451d809948b9cb8844b3e9df99b565a4/research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1/coherence/COHERENCE_THEORY_V1_ZH.md)
- **观察精度与目标不确定性另计。** 该包保留原A的精确有理代数结果：‖A‖∞=66873.4353157200321484140511；在2⁻⁴⁸网格、1e−14更新误差门下，统一充分观察误差约1.2297e−19。这是带明确单位和算术假设的充分预算，不是实测误差或每项必要条件。目标误差还通过‖A‖∞/(1−q)放大，并要求两个固定点都在同一保证盒内。本文引用既有结果，未重算。[一致性理论，第5—6节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b62ef98451d809948b9cb8844b3e9df99b565a4/research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1/coherence/COHERENCE_THEORY_V1_ZH.md)
- **端点解与任务保留分开。** 唯一局部端点必须自行通过保护阈值；换求根器不能改变相容性。源文给出加权最小范数、核空间预算、无范数预算的线性Farkas判据，以及适配范数的二阶界；零保护梯度仍可能伴随二阶退化。这些条件用于提交门，不构成独立留出或长期NDU收益。[端点理论，第3—6节](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b62ef98451d809948b9cb8844b3e9df99b565a4/research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1/endpoint_retention/THEORY_V1_ZH.md)

## 与本轮结论的关系

本轮七维A与中心Jacobian均为方阵，已核‖I−AJ₀‖∞<1，因此AJ₀及A可逆；新文中的矩形预条件反例不推翻本轮完整七观察的局部根与后验距离结论。它强化了推广到更多原始约束时需要额外残差检查的边界。

本轮异步复核已经逐事件确认所有观察及owner恒等项使用同一混合输入，符合新文的一致性要求。共同输入可以是带有合法读龄的完整混合向量，不要求所有坐标来自同一历史时刻；禁止的是不同观察各自另选完整输入却沿用原算子界。

本轮同步CPU 0.905547秒、结构CPU 1.102200秒的同设置负对照保持不变。README另引Colab基线CPU 12.715542秒，与本轮本地21.556816秒是不同执行和硬件，不能合并计时或推算算法加速。它引用的四个控制损失增加来自另一window编辑，不能移植为clean_d2的任务损失。[并发README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b62ef98451d809948b9cb8844b3e9df99b565a4/research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1/README_ZH.md)

README中的共同快照/缓存V2仍为独立待实际回执的方法；Pythia V3是编码与绑定预检，checkpoint/model/forward/optimizer均为0。两者均不补成真实模型编辑、网络收益或独立Outcome。源文明确保留真实多主机、任务保护、HIA具体原生语义和完整成本义务。因此本包增加了可执行的理论条件与反例，**不改变端点不足、局部成功不等于任务收益、七逻辑owner不等于物理去中心化，以及同步更快的本轮结论。**

## 19文件清单

下列路径均相对于 `research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1/`；清单与commit比较一致。[固定发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/5b62ef98451d809948b9cb8844b3e9df99b565a4/research/pft_stable_transport_20261230_9712/boundary_and_cells_theory_v1/PUBLIC_DELIVERY_MANIFEST_V1.json)

1. `PUBLIC_DELIVERY_MANIFEST_V1.json`
2. `README_ZH.md`
3. `coherence/COHERENCE_THEORY_V1_ZH.md`
4. `coherence/EXACT_COHERENCE_BOUNDS_V1.json`
5. `coherence/PEER_REVISION_V1.json`
6. `coherence/derive_coherence_bounds.py`
7. `coherence/peer/INDEPENDENT_MATH_PEER_V1_ZH.md`
8. `coherence/review_snapshots/COHERENCE_THEORY_BEFORE_PEER_V1_ZH.md`
9. `endpoint_retention/THEORY_V1_ZH.md`
10. `endpoint_retention/peer/PEER_IDENTITIES_V1.json`
11. `endpoint_retention/peer/PEER_V1_ZH.md`
12. `endpoint_retention/peer/PUBLIC_DELIVERY_MANIFEST_V1.json`
13. `endpoint_retention/peer/RELATED_SOURCE_IDENTITIES_V1.json`
14. `endpoint_retention/peer/REVISION_ACCEPTANCE_V1_ZH.md`
15. `endpoint_retention/peer/source_evidence/LEGACY_GUARD.json`
16. `endpoint_retention/peer/source_evidence/REVISION_DIFF_V1.patch`
17. `endpoint_retention/peer/source_evidence/THEORY_REVISED_V1_ZH.md`
18. `endpoint_retention/peer/source_evidence/THEORY_V1_ZH.md`
19. `hcsn_async_cells_v1/fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json`

直接选读的Git blob：README=`c31d4d4c94a7b611e2732e94a08e7ce845d322a2`；端点理论=`efa45fc8d2522be6c18968edca64ffd42b1cb0fc`；一致性理论=`7f29cc9613b68b82e8c45dee018909bf620c84fe`；manifest=`008e3a536c2aed6efc77135cf2fd78eb51236575`。这些身份与commit文件列表一致；此补充不声称重验其余15文件的全部内容。
