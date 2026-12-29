# HCSN 训练、解析编辑与比较基线：源码审查及修复

审查日期：2026-12-28（America/New_York）。基线提交：
`6f9c1d5adba582098378573a56cee66a112c15ec`。

本报告实际读取此提交下的训练、编辑、事件主体、资格程序及保存报告。
本轮新增执行限于既有三状态 MovingImplicit 编辑器的 CPU 行为验证；
历史大模型、GPU scan 和 native bridge 数值为保存证据的审阅。
本轮主线程取回的完整 HAR 结果在第 6 节独立聚合，没有重新训练或重挑 seed。

## 1. 结论与当前真实进度

**仓库已经超过“能否定义一个可微神经元”的阶段。** 它有连续通道、
实际状态递推、单步及有限时域逆控制、受保留约束的编辑、真实 checkpoint、
事件扫描与一阶反向、编辑后会话续算及原生消费者桥接。
当前关键是将不同模型的数学保证、任务能力与工程证据正确连接。

权重编辑能够替代明确线性接口和有限可达控制问题中的迭代 BP；
它没有自动解决未知表征、一般深层时序信用分配或全模态预训练。
当前真实 HAR 结果支持继续研究 HCSN 的任务表示，也显示其完整拟合
比同预算小型 GRU/Transformer 更慢。不能用 kernel 加速代替整网时间优势。

| 已核查对象 | 实际已有能力 | 适用范围 |
|---|---|---|
| [sequential preserved editor](../../tools/hcsn/sequential_preserved_edit_20261227/preserved.py) | 保留零空间、增广 least-squares、可达逆控制、真实 recurrence replay、原子采用 | 三状态 MovingImplicit；固定特征/物理/评价合同 |
| [supervised targets](../../tools/hcsn/supervised_target_edit_20261227/targets.py) | 外部平方目标投影到固定 head 输出空间，回溯到可达 pair | 单 cell、固定 affine head；没有隐含 teacher weights |
| [temporal targets](../../tools/hcsn/temporal_target_edit_20261227/temporal.py) | 因果状态与 raw controls、状态相关特征重算、共享权重兼容性及自由回放 | 有限时域、单 cell、固定 head |
| [当前事件主体](../../tools/hcsn/direct_stem_20261227/upstream/model.py) | 输入条件化 renewal，两状态 `(b, ready)`、稠密投影、共享 latent、typed heads | 同层 rates 不依赖同层上一 boundary，才可写成 affine scan |
| [直接构造三档证据](../hcsn_foundation_20261227/direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md) | 100,824,092 / 503,687,196 / 996,692,508 个真实 F32 参数及消费者、编辑和回滚 | 已知数值规则/DCT 赋权，不是同规模已学语义知识 |
| [编辑续算 v2](../hcsn_continuation_20261228/editing/RESULT_ZH.md) | head 采用、generation 前进、状态/游标保持、冷恢复及读回修复 | 单次 base→edited-head；v2 远端大规模执行不能由 v1 推出 |
| [原生 bridge](../hcsn_continuation_20261228/editing/native_bridge/RESULT_ZH.md) | producer→原 Rust projection/cache/SharedEncoderOwner/CellHead/borrowed Stem；保存资格 45/45 | tiny 新执行与 0.1B 保存回放分开；未安装普通产品路由 |
| [GPU scan](../hcsn_continuation_20261228/scan/GPU_RESULT_ZH.md) | 给定 affine coefficients 的线性工作量树与完整一阶伴随 | 内核比较；手写伴随仍是 BP |

三状态 MovingImplicit、早期参数场、paired-renewal 和两状态事件 stem
不是同一模型。一个分支的可逆 decoder、稳定性或任务结果，不能自动成为
另一分支的保证。当前事件主体为关联扫描明确移除了同层 previous-boundary
对 rate 的反馈；重新加入后，原 affine 组合公式和复杂度必须重新推导。

## 2. 本轮发现并修复的真实采用缺口

### 2.1 原行为

基线 `propose` 检查 `trust_radius`。`accept` 原先核来源、版本、锚点、
有限保留集和真实 replay，却没有绑定候选是否为它实际签发的对象，也没有
重验原始半径。公开的 frozen dataclass 可被 `dataclasses.replace` 构造替换对象。

本轮实际运行原代码：保持原 feature、旧状态、目标 pair 和版本，
在当前锚点/保留点/任务序列没有覆盖的权重方向加 `[10, 10]`。
旧接受器仍返回 `accepted`。问题是超出明确半径的候选沿用旧诊断通过采用；
并不是要求有限保留锚点自动覆盖所有未见输入。

| 原版本实际观测 | 数值 |
|---|---:|
| proposal 检查过的半径 | 1.0 |
| proposal 诊断更新范数 | 0.1802775637551689 |
| 替换候选实际更新范数 | 14.143284625573845 |
| 保留动作泄漏 / replay 漂移 | 0 / 0 |
| 锚点 pair 最大误差 | 5.693223670277803e-13 |
| 任务损失前 / 后 | 0.0004883994173816179 / 4.878077770267786e-24 |

原观测及旧实现 SHA 保存在
[PRESERVED_ADMISSION_BEFORE_FIX.json](PRESERVED_ADMISSION_BEFORE_FIX.json)。
它来自修复前实际运行，不是当前代码的新结果。

### 2.2 第一轮修复进入实际调用路径

修复直接进入 `tools/hcsn/sequential_preserved_edit_20261227/preserved.py`：

1. 编辑器保存签发对象、原始不可写权重及 `propose` 实际使用的半径。
2. `accept` 拒绝替换对象或改变的权重，独立计算实际更新范数。
3. 半径不读取候选 `diagnostics` 中的自报值。
4. 待采用候选默认最多 32 个；`discard` 释放候选而不改模型；成功采用清空旧候选。
5. 数值求解期间若模型版本改变，签发阶段拒绝旧状态候选。

保留来源/版本、真实 replay 和异常时不变的 state 行为。这是进程内合同，
不是跨进程 owner、授权或防御任意 Python 内存改写的机制。

| 修后实际执行 | 结果 | 新证据 |
|---|---:|---|
| 原编辑器行为套件，增加三个回归 | 12/12 | [PRESERVED_EDITOR_QUALIFICATION.json](PRESERVED_EDITOR_QUALIFICATION.json) |
| 单步监督 target 调用路径 | 12/12 | [SUPERVISED_EDITOR_QUALIFICATION.json](SUPERVISED_EDITOR_QUALIFICATION.json) |
| 有限时域 target 调用路径 | 30/30 | [TEMPORAL_EDITOR_QUALIFICATION.json](TEMPORAL_EDITOR_QUALIFICATION.json) |
| 替换、权重改变、正常/重复采用、异常重试、discard | 6/6 | [PRESERVED_ADMISSION_REVIEW.json](PRESERVED_ADMISSION_REVIEW.json) |

检查覆盖有重叠，不能相加成独立科学样本。整轨迹资格实际执行 272 个 cell
step、3,211 次隐式根方程求值、0 次 cell VJP；其工作账明确未计逆几何、
SVD、失败 target trial 和 I/O，不能据此算训练加速。上述结果绑定第一轮修后源码，
历史资格文件保持原样。

### 2.3 第二轮：回调期间的候选替换与撤销

第一轮在进入 replay 前绑定了权重，但后续代码仍从公开的 `candidate.theta`
读取待回放/提交值。此次在真实 evaluator 完成一段 MovingImplicit 回放后，
用 `object.__setattr__(candidate, 'theta', changed)` 替换该字段，实际复现了
两种时序：旧权重回放结束后替换、新权重回放结束后替换。两种情况原代码均
接受并提交范数 **14.143284625573845** 的更新，而 admission metrics 仍记录
先前校验的 **0.1802775637551689**，签发半径为 **1.0**。

第二种情况尤其直接：实际 replay 已使用原签发权重，提交却使用了另一份数组。
此外，在第二次 evaluator 回调中调用公开 `editor.discard(candidate)`，旧代码
仍然采用已撤销候选。这是签发合同与提交快照的一致性缺口。它不涉及防御任意
Python 内存攻击的承诺。

修复前的实际结果保存为
[PRESERVED_CALLBACK_BEFORE_ADMISSION_V2.json](PRESERVED_CALLBACK_BEFORE_ADMISSION_V2.json)，
其中 `expected_implementation='vulnerable'`；其 `passed=4` 表示三个缺口及
一个正常对照都按预期复现，**不表示旧版本安全通过**。复现程序为
[check_preserved_admission_v2.py](check_preserved_admission_v2.py)。

本轮直接修改同一个 `AtomicEditor`：

1. 签发记录保留候选字段引用的独立快照，同时保留原 `checked_theta` 与半径。
2. 更新范数、保留动作、锚点控制、新权重回放和最终提交全部使用编辑器持有的
   `checked_theta`；不会再重新取回候选字段作为提交权重。
3. 每次外部 evaluator 返回后，复核候选字段仍是签发字段、同一签发记录仍存在；
   字段替换、`discard` 或失效记录均以
   `issued_candidate_changed_during_evaluation` 拒绝。
4. 保留既有 source/operator/generation 终检。正常采用后的
   `state.theta` 与 evaluator 检查过的签发快照是同一对象。

新增两条行为测试覆盖四个回调情形：旧/新回放中的权重替换、公开 discard、
signature 字段改变。第一项在首次回调后就拒绝，不继续用变化候选进行第二次
回放。签发字段引用校验限定于本 API 的不可变候选合同，不将 frozen dataclass
或进程内锁描述成隔离任意 Python 反射写入的安全边界。

| 本轮实际执行 | 结果 | 独立新证据 |
|---|---:|---|
| 编辑器全部行为测试，含新增回调回归 | 14/14 | [PRESERVED_EDITOR_QUALIFICATION_ADMISSION_V2.json](PRESERVED_EDITOR_QUALIFICATION_ADMISSION_V2.json) |
| 单步监督 target 实际调用 | 12/12 | [SUPERVISED_EDITOR_QUALIFICATION_ADMISSION_V2.json](SUPERVISED_EDITOR_QUALIFICATION_ADMISSION_V2.json) |
| 有限时域 target 实际调用 | 30/30 | [TEMPORAL_EDITOR_QUALIFICATION_ADMISSION_V2.json](TEMPORAL_EDITOR_QUALIFICATION_ADMISSION_V2.json) |
| 两种权重替换、discard、正常精确快照提交 | 4/4 | [PRESERVED_CALLBACK_REVIEW_ADMISSION_V2.json](PRESERVED_CALLBACK_REVIEW_ADMISSION_V2.json) |

| 轮次 | `preserved.py` SHA256 | 证据含义 |
|---|---|---|
| 第一轮采用修复 / 本轮复现前 | `b5cb44cf9b136431d75dc81197d5161274d3e180762336d988a62dacc86b1e68` | 第2.2节历史资格仍有效；本轮额外复现了其回调期间缺口。 |
| 第二轮采用一致性修复 | `25cb0cd52357935221b09d9b00c8eaedd13840520a45c6dfaee066d00fa8491d` | 本节 `_ADMISSION_V2` 三条调用路径与修后复现均绑定此源码。 |

本轮有限时域调用仍为 272 个真实 cell step、3,211 次隐式根方程求值、0 次
cell VJP；其有限覆盖和未计工作与第2.2节相同。历史 JSON 未覆盖。
本地 checkout 的基线 HEAD 仍为报告开头的 `6f9c1d5...`；新增结果使用实际
源码 SHA 区分工作树修订，不能把 JSON 的 `base_commit` 当作已包含本轮修复的
Git 提交身份。后续 Git 推送身份由集成提交另行记录。

## 3. BP、事件导数与连续通信

EventProp 在 2021 年已对硬阈值 LIF 给出事件精确梯度；2025 年 DelGrad
与延迟 EventProp 又覆盖权重/延迟及递归多事件设置。[R1–R3]
HCSN 不能把“离散 spike 完全无法 BP”当作比较前提。

可测试的优势是连续 margin/risk/boundary 是否改善信用信号，解析更新
是否减少积分工作，状态结构是否改善实际任务。保留 hard reset/跳变时，
仍需处理事件时间和导数跳跃；全部软化后，需要用兴奋性、再生、恢复期
和脉冲形状证据确认其 spiking 机制。

隐式边界 `F(b, theta)=0` 的局部导数为

\[
\partial_\theta b=-F_b^{-1}F_\theta,
\]

要求 `F_b` 非退化。相切、根分支切换、无根、多根与接触端点须单独检测。
平滑通道也不自动避免长时域梯度衰减。手写一阶伴随属于 reverse-mode BP，
不能仅因未使用自动求导 tape 就改称完全无 BP。

## 4. 现有无 BP 编辑已经解决的数学问题

以下结构仓库已有实现，不是本轮新算法。含截距设计矩阵为 `X`，
保留键为 `K`，目标 raw controls 为 `D`，`Q` 列张成 `ker K`：

\[
A=XQ,\quad R=D-X\Theta_0,\qquad
\Delta\Theta=Q\arg\min_B\{\|AB-R\|_F^2+\lambda\|B\|_F^2\}.
\]

代码通过增广 least-squares 求解，先测不可达残差，再检验真实误差和 replay。
满秩保留、冲突目标、超半径和近似零空间泄漏已在旧套件覆盖；本轮补的是
采用时的签发身份和独立半径检查。

有限时域版本还区分每个下一状态物理可达和同一共享权重能实现整条控制。
后者要求残差逐列属于 `range(XQ)`。在矩阵满行秩等条件下，
`T <= dim ker K` 才提供充分容量；重复 feature 行可能使任意小的可达
target 都无法共享实现。见[现有推导](../../tools/hcsn/temporal_target_edit_20261227/THEORY.md)。

这是有内容的 BP 替代：固定 head、平方目标、有限时域、可达 inverse 和
足够设计容量下，从监督输出构造真实控制更新。它没有直接解决一般非线性
head、任意损失、深层共同特征学习、任意新任务或全模态预训练。

## 5. 最新权重编辑研究与完整成本

ROME/MEMIT/EMMET 面向已有表示中的知识更新；最终线性插入可以闭式，
但目标 value 的发现仍可能需要梯度优化。[R4–R5] 直接改权重并不消除
知识来源、表示学习与目标发现成本。

| 原始研究 | 已核验内容 | HCSN 可借鉴部分 |
|---|---|---|
| AlphaEdit，ICLR 2025 | 保留子空间约束 | 固定接口局部保留；新状态/分布仍需回放 |
| MEMOIR，NeurIPS 2025 | 稀疏残差记忆与编辑干扰控制 | 将增量知识与基础动态表示分开 |
| SPHERE，ICLR 2026 | 顺序编辑的权重几何与保留稳定性 | 监测连续更新漂移 |
| MoEEdit，ICLR 2026 | 专家更新中的路由稳定 | Cell 分化/专家编辑时保持路由合同 |
| NeuralDB，ICLR 2026 | 门控神经 KV 记忆与编辑容量 | 避免把固定状态当作无限事实记忆 |
| MobiEdit，ICLR 2026 | 手机 NPU 量化 forward-only 梯度估计 | Razr/Hexagon 上受限局部编辑 |

这些是文献 [R6–R11] 的结果，不是本仓复现。MobiEdit §2.2 仍迭代
优化 value；§2.4 说明更多迭代会侵蚀墙钟优势，最终系统结合量化、NPU、
缓存和早停。BP-free 不等于 optimization-free，也不等于无条件更快。

ICML 2026 的 *Memory Savings at What Cost?* 比较前向/零阶方法与
activation-checkpointed BP，指出省 activation 可能交换成更多计算。[R12]
完整时间应按相同质量目标统计：

\[
T=T_{\rm representation}+T_{\rm target}+T_{\rm statistics}
 +T_{\rm solve}+T_{\rm replay}+T_{\rm admission/load}.
\]

统计量首次建立与复用分开；失败候选、旧任务回放及 O(P) 主体身份遍历
不能删除。当前 0.1B 编辑续算已记录这些遍历，不能仅用小 head 求解时间
对比另一方法的完整训练。

## 6. 本轮取回的完整 HAR 实测

读取 [TEST.json](har/TEST.json)、[SUITE.public.json](har/SUITE.public.json) 与
[SELECTIONS.json](har/SELECTIONS.json) 后重新聚合。七臂×三次，共 21 次
拟合和全部测试均标记完成；suite 墙钟 811.936443 秒。设备为 AMD Radeon
890M，Torch 2.13.0+rocm7.14.0；API 中 `cuda` 不表示 NVIDIA。

协议采用 UCI HAR 九通道、128 时点，训练/验证/测试按主体分离，
5,646 / 1,706 / 2,947 窗口。梯度臂固定 15 epoch/675 步；ridge 四候选；
验证选择及温度校准后才测试。当前 HCSN 是 35,078 参数，不是 0.1B。

| 方法 | 平均测试准确率 | seed 样本标准差，百分点 | 完整拟合子进程中位秒 | 平均原始交叉熵 |
|---|---:|---:|---:|---:|
| HCSN 全模型 BP | 87.6485% | 1.5296 | 112.9600 | 0.50996 |
| GRU | 87.7616% | 0.7651 | 39.6110 | 0.34673 |
| Transformer | 86.5400% | 0.7711 | 36.8572 | 0.42201 |
| LIF surrogate BP | 84.3117% | 1.9423 | 54.5885 | 0.42329 |
| HCSN 固定主体、解析头 | 84.3909% | 确定性重复 | 6.6309 | 1.30170 |
| HCSN 固定主体、AdamW 头 | 73.5098% | 0.3532 | 8.6859 | 0.91456 |
| 原输入统计、解析头 | 75.3648% | 确定性重复 | 2.4697 | 1.42182 |

标准差不是置信区间；三 seeds 不足以宣布总体优越。两解析头组的重复
不算三个独立表示样本。时间含子进程启动、候选/验证/存盘等完整拟合范围，
单独 test 阶段另记，不能把列名误写为纯 forward/backward kernel 时间。

明确支持的观察：全模型学习的 HCSN 比其冻结主体解析头高 3.2576 个百分点，
说明这里进一步学习主体有用；解析头以较低成本达到另一质量点。
HCSN 与 GRU 平均准确率相近，却约用 2.85 倍拟合时间；
对 Transformer 约用 3.06 倍时间。当前没有同质量训练速度优势证据。

评价也应保留不利维度：HCSN 原始平均交叉熵高于 GRU/Transformer/LIF。
验证选择的温度在 test 并不必然改善 NLL：HCSN 平均由 0.50996 变为
0.52827，GRU 由 0.34673 变为 0.42017；这些结果不能删去。
HCSN ridge 的校准平均交叉熵为 0.50730，表明准确率与 logit 标度需分开评价。

解释仍有缺口：全部 HCSN 臂调用 `analytic_body`，没有同构随机初始化，
所以不能把结果单独归功于 DCT 构造。七臂没有 Call-only、risk-only、
标准平滑激活替换、固定/条件化边界或现代 SSM。应另立追加冻结协议，
保留原七臂，避免看到 test 后修改原对照。

优先追加结构消融、事件间隔扰动、超训练长度状态追踪、多键检索和顺序编辑
容量测试，再进入真实 Cell 的观测→预测/记忆→行动→环境反馈任务。
行动改变后输入不同，不能套用“相同后续输入下状态保持”的结论。

## 7. Transformer、现代 SSM 与 HIA 的公平位置

直接比较应包括 Mamba-2/3 和 Gated DeltaNet。Mamba-3 已在 ICLR 2026
正式发表；Log-Linear Attention 和 Sparse State Expansion 处理固定状态
容量及检索问题。[R13–R16] 流式状态成本是 HCSN 候选优势，但不是独占优势。
固定状态线性时间更新不意味着能无损保存任意长历史；特殊函数、求根和
设备同步也可能使解析单元落后于高度优化的矩阵乘法。

仓库保存 scan 证据：最长 `1×8192×128`，树＋手写伴随 30.581 ms，
旧并行 136.837 ms；最短尺寸新实现 5.894 ms，旧实现 5.471 ms，新版更慢。
该比较不含通道、稠密投影、损失和优化器，因此仅证明该 kernel 的成本变化。
来源：[GPU_RESULT_ZH.md](../hcsn_continuation_20261228/scan/GPU_RESULT_ZH.md)。

HIA 可融合通道、状态更新、JVP/VJP、线性求解及事件调度，明确状态布局、
精度、近似域和生命周期。应对同一算法/精度测实际 CPU/GPU/NPU 调用链，
计入 fallback 和 host/device 搬运；语言本身不产生新表征或任务收益。

闭式标量激活与函数空间 neural operator 也应分开。若借用 operator-learning
理论，需要定义输入/输出函数空间、非局部作用及离散化收敛，不能只因
单个函数有解析式就继承一般逼近定理。[R17]

## 8. 原始文献

访问日期为 2026-12-28。文献结果和本仓结果分开。

- **R1** Wunderlich & Pehle, *Event-based backpropagation can compute exact gradients for spiking neural networks*, Scientific Reports, 2021. https://pmc.ncbi.nlm.nih.gov/articles/PMC8213775/
- **R2** *DelGrad: exact event-based gradients for training delays and weights on spiking neuromorphic hardware*, Nature Communications, 2025. https://pmc.ncbi.nlm.nih.gov/articles/PMC12420821/
- **R3** *Efficient event-based delay learning in spiking neural networks*, Nature Communications, 2025. https://pmc.ncbi.nlm.nih.gov/articles/PMC12644660/
- **R4** Meng et al., *Locating and Editing Factual Associations in GPT*, NeurIPS 2022. https://proceedings.neurips.cc/paper_files/paper/2022/hash/6f1d43d5a82a37e89b0665b33bf3a182-Abstract-Conference.html
- **R5** Gupta et al., *A Unified Framework for Model Editing*, Findings of EMNLP 2024. https://aclanthology.org/2024.findings-emnlp.903/
- **R6** Fang et al., *AlphaEdit: Null-Space Constrained Knowledge Editing for Language Models*, ICLR 2025. https://proceedings.iclr.cc/paper_files/paper/2025/hash/29c8c615b3187ee995029284702d3f43-Abstract-Conference.html
- **R7** Wang et al., *MEMOIR: Lifelong Model Editing with Minimal Overwrite and Informed Retention for LLMs*, NeurIPS 2025. https://proceedings.neurips.cc/paper_files/paper/2025/hash/809a560bf60984be05180c071c352eaa-Abstract-Conference.html
- **R8** Liu et al., *Energy-Regularized Sequential Model Editing on Hyperspheres*, ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/f11417063995b5f848e935fefd98bd32-Abstract-Conference.html
- **R9** Gu et al., *MoEEdit: Efficient and Routing-Stable Knowledge Editing for Mixture-of-Experts LLMs*, ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/da8abfd153886b745278b40b5df0be93-Abstract-Conference.html
- **R10** Fei et al., *Scaling Knowledge Editing in LLMs to 100,000 Facts with Neural KV Database*, ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/73cadd87a4070ad4d836e9cacac22670-Abstract-Conference.html
- **R11** Lu et al., *MobiEdit: Resource-efficient Knowledge Editing for Personalized On-device LLMs*, ICLR 2026, §§2.1–2.4. https://proceedings.iclr.cc/paper_files/paper/2026/file/2b35d186908df6fa14a51ba1cae9dc4e-Paper-Conference.pdf
- **R12** Panchal et al., *Memory Savings at What Cost? A Study of Alternatives to Backpropagation*, ICML 2026. https://proceedings.mlr.press/v306/panchal26a.html
- **R13** Dao & Gu, *Transformers are SSMs: Generalized Models and Efficient Algorithms Through Structured State Space Duality*, ICML 2024. https://proceedings.mlr.press/v235/dao24a.html
- **R14** Lahoti et al., *Mamba-3: Improved Sequence Modeling using State Space Principles*, ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/8abd2043b71a074278d5f687947bff9c-Abstract-Conference.html
- **R15** *Log-Linear Attention*, ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/939a9a2604f13729a4ec36ad25d10c60-Abstract-Conference.html
- **R16** Pan et al., *Scaling Linear Attention Capacity with Sparse State Expansion*, ICLR 2026. https://proceedings.iclr.cc/paper_files/paper/2026/hash/d3b8ce5e27b1c622d1b3da22b215e59b-Abstract-Conference.html
- **R17** Kovachki et al., *Neural Operator: Learning Maps Between Function Spaces With Applications to PDEs*, JMLR 24(89):1–97, 2023. https://jmlr.org/papers/v24/21-1524.html
