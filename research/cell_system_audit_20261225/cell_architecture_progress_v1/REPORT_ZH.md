# Hepta cell 系统：研究增量、架构判断与七类细胞开发出口

日期：2026-12-25（America/New_York）。本文件绑定本轮实际读取的源码、已发生的实验和待验收工作；目录、类型声明与一次数值改进分别记录。

## 1. 当前判断

Hepta 可以沿着 cell 为执行和学习单位的方向发展。现有的参数身份、私有状态、类型化端口、持久化所有者和普通 Reader 链路提供了可继续建设的基础。下一步应形成统一的 cell 生命周期及多种执行内核，并补齐实际消费者。超过现有 agent 框架的收益，需要同任务、同计算成本和同失败成本的比较；目前结果支持一个有界学习子任务的改进，还没有证明递归改进器本身越来越强。

工作顺序为：保留参数实际再消费 → 原生更新接入普通 Reader 与效果所有者 → 严格隔离历史写入并闭合成本尾部 → 多任务学习与保持 → 改进器跨代对照。每一步都需要能够拒绝候选的实际检查。

## 2. 源码和原始结果边界

重新读回的 main 为 `c85ff8b89a7111f5deb37e0c42434ab78dac2026`。产品增量分支为 `77db76adc3fde321d5b21cd4d3daac2f619e5225`；研究分支在本报告前为 `0580543d5af89d95f4df822f263dcd595851ace3`。研究结果不计为 main 的已部署功能。

产品增量的 22 个最终代码文件与 25 个证据文件已经逐项核对远端 blob、模式和长度。实际包测试为 593 通过、10 跳过、重试 0；之后完成限定范围的 fix 和 fmt，没有在这两步之后重跑测试。最终源码与实际测试源码的差异另存，没有倒填测试输入摘要。

研究增量的 85 个源文件、控制文件和结果文件已经逐项核对远端身份。原始失败与后续新方法结果均保留。细节见 [moment_reader_validation_v1/REPORT_ZH.md](../moment_reader_validation_v1/REPORT_ZH.md) 和产品分支的 [参数消费者报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/research/cell_system_audit_20261225/parameter_journal_next_use_v1/REPORT_ZH.md)。

`CellRoleV1` 实际有 11 个值：Representation、MemoryRead、Predictor、Value、Decision、Evaluator、Planner、Router、ActionProposal、Plasticity、Communication。源码明确将角色描述与运行时命令分开。GitHub 默认分支本次符号搜索返回的 14 个文件集中在 hepta-types；搜索结果本身不能证明所有角色已有运行时消费者。[源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c85ff8b89a7111f5deb37e0c42434ab78dac2026/codex-rs/hepta-types/src/cell_role.rs)

设计文档中的 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN 是七条功能谱系。它们与 11 个角色、细胞实例数、执行内核数分别建模。[仿生规格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)

## 3. 干细胞与分化数量

建议以共同执行契约作为干细胞层：稳定 cell 身份、版本化参数、私有状态模式、输入输出端口、状态转换、资源预算、学习许可和生命周期。模型与算子在契约之下可替换。这样才能同时支持有状态动力学、小型语义模型、持久记忆和确定性服务。

优先维持四个内核族：语义头、时间动力学、持久记忆、确定性服务。VERIFY 的确定性核验和 ACT 的效果提交保留明确运行语义。现有 Laya/共享主干候选可作为语义内核候选，但需要在同一端口、预算和任务集下比较；已有型号和参数量不构成最优性证明。[共享主干设计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/77db76adc3fde321d5b21cd4d3daac2f619e5225/docs/design/shared-stem-multimodal-ndu-fastpath.md)

七条谱系适合作为第一版可检验划分。运行时可以有很多同类实例，一个实例也可承担多个相容角色。新增类型或 split/merge 应由实际收益、干扰、通信和资源成本决定。比较四组结构：一个通用体加七类端口、七条固定谱系、连续能力配置、连续配置加 split/merge。预算包含编码、路由、通信、搜索失败、验证、发布和恢复。

开发组织上的建议映射为：PERC→Representation；MEM 包含 MemoryRead 及写入/保持/重置协议；PRED→Predictor；CTRL 组合 Value、Decision、Planner 与 Router；VERIFY→Evaluator；ACT 包含 ActionProposal 与效果协议；LEARN→Plasticity。Communication 是跨谱系端口和传输能力。此映射不修改枚举，也不声称已有规范提供了一一映射。

## 4. 七类细胞的实际进展与开发出口

| 谱系 | 本轮直接证据 | 下一步实现与验收出口 |
| --- | --- | --- |
| PERC | 固定编码和归一化身份已进入真实 Reader 实验；本轮验证的是既有传感器任务 | 冻结多模态编码 ABI、缺失掩码、时间戳和校准；比较共享编码与私有投影，计入完整编码和传输成本；每种模态有实际消费者 |
| MEM | 参数 journal/下一次消费相关产品修复通过受影响包完整测试；原 B 和历史原生运行原件已读回 | 完成 B 来源→新持久 E/F 所有者→普通 Reader→实际目标的链；分别核验 WRITE/HOLD/READ/RESET、重启恢复、重复投递；区分新 genesis 与旧 owner 恢复 |
| PRED | 固定候选在独立 V2 的 302 次真实 Reader 中通过预设门槛 | 扩展多步预测、校准和状态变化；与 GRU、对角状态空间等明确基线比较；单独验证 reset/first-passage |
| CTRL | 已读到 Value、Decision、Planner、Router 的角色与指标契约 | 将 belief、continuation value、风险和成本接入真实控制循环；以任务总效用、后悔、恢复和延迟评价；局部 Brier 不直接换算全局 NDU |
| VERIFY | 实际量化候选获得严格目标间隙上界；原始结果和外层退出已核对；新 Rust 隔离程序冻结 | 核验候选实际字节、来源、范围、成本与独立目标；完成真实内核和真实 A2 两层隔离资格；拒绝、未知、超时及误判均进入成本 |
| ACT | 历史原生 B 运行的外层退出及效果材料已核对 | 新候选经当前消费者形成固定 intent，再由效果所有者执行；记录提交前后状态、未知和恢复；直接算术输出不能代替普通 Reader 行为 |
| LEARN | 一次 moment-scaled ridge 求解、独立量化后验证、固定 V2 对照已发生 | 验证选中头实际下一次消费；再做多任务保持、局部信用和跨细胞干扰比较；最后评价改进器跨代能力 |

此表描述本轮证据覆盖，未把未重新执行的其他模块判定为不存在，也未以测试数计算项目完成百分比。

## 5. 已发生的数值改进与 HIA 数值要求

新方法用训练 T1 的二阶矩构造尺度，在固定盒约束下求解 25 维头。权重 ridge 约 `6.78e-10`，偏置 ridge 为 `1/1024`。原求解因旧的宽松验证上界未过阈值，仍保留为原始失败。随后对实际量化后的同一个候选直接计算盒约束法向残差，得到目标间隙上界约 `2.5890703302697703e-13`，小于固定门槛 `2^-30`。这一步没有再次求解，没有打开验证标签。

独立 V2 执行固定的 151 对窗口，共 302 次真实 Reader。全部预测持久写入后才打开一次 V2 标签。六个 subject/class 组的等权 Brier 从 `0.25000231079856844` 降至 `0.24717996602520115`，改进 `0.0028223447733673047`，超过原定严格门槛 `1/512`。平衡准确率从 `0.4956245779440029` 提升至 `0.6817004636122799`。这支持本次固定验证上的数值选择。

内部观察墙钟约 121.044 秒、整个 cgroup CPU 增量约 104.144 秒、峰值约 222.3 MB。外层原始退出 0，完成和持久终止已另行确认。物理写入字节仍为 unknown/null；最终写入与退出尾部未倒填到较早内部采样。本次没有续开 E、没有闭合旧 StudyChain、没有生产采用，也没有验证总训练时间对 BP 的优势。

Q24 的一个量化单位约 `5.96e-8`。直接把权重 ridge 编成 Q24 会得到零，破坏正定下界。HIA 实现需要有溢出界的更高精度定点、分块多字整数或有方向的区间界，并在最终量化候选上核验。

本轮实际读回的 HIA catalog 提供整数/布尔、受检查算术和所有权/借用等 Core 合约。所读 direct backend profile 外部入口为整数/布尔标量、至多一个标量/unit 返回值。目录支持与原生资格分别记录。backend 动态观察的原请求指向 x230 上一个已不存在的 Python 路径，原进程状态为 launch failure/127；没有据此声称 native 可用，也没有修改全局配置。原生 MEM 的另一个实际已绑定入口另行验证。

## 6. 本轮推导：局部学习怎样连接全局 NDU

以下是带明确前提的结论，用于设计工程门；没有假定 Hepta 已满足所有前提。

### 6.1 局部好编辑可以组合成坏编辑

设固定评价分布上的全局效用为 U(theta)，细胞 i 的编辑 d_i、近似梯度 h_i。整个编辑线段内，对角 Hessian 块范数不超过 L_i，交叉块不超过 kappa_ij，且 ||grad_i U-h_i||≤epsilon_i。二阶积分余项和 Cauchy–Schwarz 给出：

```text
U(theta+d)-U(theta)
>= sum_i h_i^T d_i - sum_i epsilon_i ||d_i||
   - 1/2 sum_i L_i ||d_i||^2
   - sum_{i<j} kappa_ij ||d_i|| ||d_j||.
```

再扣除候选完整增量成本 C(d)，所得下界大于零才保证净改进。证明为将梯度换成 h 后对误差逐项上界，并对 Hessian 二次型的各块上界；交叉项出现两次，抵消余项前的 1/2。

明确反例：U(theta1,theta2)=-(theta1+theta2)^2/2，初值 (1,1) 的效用为 -2。单独给任一分量加 -3，效用变成 -0.5，提高 1.5；同时实施两次编辑，状态 (-2,-2) 的效用降到 -8。七类细胞分别获得局部改善，不足以推出联合发布后的全局改善。

工程出口为冻结联合候选、测实际交叉干扰，或采用带状态/参数版本约束的分组更新。未知 Hessian 或误差界不能填零。非光滑、离散及含外部效果的策略需要实际有界实验，不能直接套用光滑证明。

### 6.2 局部 eligibility 的遗漏项

精确灵敏度 E_(t+1)=J_t E_t+B_t，局部近似 Ehat_(t+1)=D_t Ehat_t+B_t，则：

```text
e_(t+1) = J_t e_t + (J_t-D_t) Ehat_t.
||e_t|| <= rho^t ||e_0|| + delta M (1-rho^t)/(1-rho),
```

第二式要求 ||J_t||≤rho<1、||J_t-D_t||≤delta、||Ehat_t||≤M，由第一式递推展开而得。信用向量范数若不超过 C，梯度误差上界为第二式右侧乘 C。时间常数、跨细胞耦合和信用分组因此直接影响编辑步幅。全局标量 NDU 乘每个局部 trace 的方向仍需单独验证。

first-passage/reset 含事件时刻变化，省略事件导数不能声称上述光滑递推精确。定点舍入候选也需要离散运行核验；连续近似与真实整数执行的误差分别保留。

### 6.3 RSI 应测改进器本身

令 I_g 为第 g 代改进器，M_b 为公共起始模型，B 为完整预算。在全新独立任务块上比较 I_g 和冻结 I_0 从 M_b 出发的净增益，形成配对差 D_gb。公共起点、任务、预算和评价相同；失败搜索及验证开销包含在净增益中。

简单可证明门：预先定义的任务效用在 [0,1]、归一化完整成本在 [0,1]，则每臂净分数在 [-1,1]，配对差在 [-2,2]。改进器冻结后取得 n 个条件独立新任务块，Hoeffding 单侧下界为：

```text
LCB_g = mean(D_gb) - sqrt(8 log(1/alpha_g)/n).
alpha_g = 6 alpha/(pi^2 g^2), g>=1.
```

按代错误概率之和不超过 alpha，条件界加并集界控制跨代误判。每代样本数和检查时点必须预先固定；边看结果边停止需另用适合停止规则的序贯界。这个简单界可能需要很多独立任务块，不能以同一主体的重叠窗口虚增样本数。

实验出口包括未来任务正净增益、旧任务保持、固定强基线比较，以及 I_g 相对 I_0 的增益提升。当前三主体 V2 不构成改进器层面的独立 meta-run 证据。

## 7. 最新原始研究对应的实验

| 已核对研究 | Hepta 实验入口 |
| --- | --- |
| Francioni 等，Nature 2026，Vectorized instructive signals in cortical dendrites | 比较全局标量、按细胞/参数组分解信用、打乱信用；计入向量生成与通信成本。生物结果不直接证明 Hepta 梯度规则。[原文](https://www.nature.com/articles/s41586-026-10190-7) |
| Ellenberger、Haider 等，Nature Communications 2026，Backpropagation through space, time and the brain | 对比局部动力学、现有 eligibility、精确小系统导数和 BPTT，量化遗漏项。[原文](https://www.nature.com/articles/s41467-025-66666-z) |
| Wang 等，Nature Communications 2026，Model-agnostic linear-memory online learning in spiking neural networks | 验证动力学分解的在线内存和梯度误差，明确线性相对哪个维度，计入参数和交互成本。[原文](https://www.nature.com/articles/s41467-026-68453-w) |
| He 等，Nature Neuroscience 2026，Human hippocampal ripples coordinate planning sequences and compositional representations in neocortex | 比较 MEM→PRED/CTRL 的有预算目标相关重放、随机重放与无重放；神经观测不代替 AI 因果实验。[原文](https://www.nature.com/articles/s41593-026-02291-3) |
| Dohare 等，Nature 2024，Loss of plasticity in deep continual learning | 比较低使用单元刷新、adapter 更新和冻结主干，将可塑性恢复与遗忘分开测量。[原文](https://www.nature.com/articles/s41586-024-07711-7) |
| Rossbroich、Zenke，Nature Communications 2026，Encoding local error signals by breaking the balance of excitation and inhibition，12月8日接受稿 | 将局部兴奋/抑制失衡作为信用控制候选，与直接误差向量比较；该来源当时为接受稿。[原文](https://www.nature.com/articles/s41467-026-79423-7) |
| Darwin Gödel Machine，ICLR 2026 会议论文 | 比较候选档案、多样性搜索与冻结改进器，保留失败修改成本，用未来任务测跨代能力。[会议原文](https://openreview.net/pdf/98932dd098fa5b83419746439f3e35a4e3cf54a3.pdf) |

## 8. 继续执行的阻塞与出口

1. 写入隔离：Python v1/v2 原始失败保留；v2 FD3 实际指向只读 libffi.so.8.2.0，尚未到内核查询。新 Rust 程序与 A2 共用同一 syscall 源，先通过三情形、16 项历史修改拒绝和线程/子进程继承，再通过真实 A2；不放宽 fd 检查。
2. 参数再消费：新作用域直接读取原 V2 ArtifactOwner CURRENT/selection，再进行一次普通 Reader；核对字节、预测、原 owner 未变及退出。复用已预测窗口证明消费一致性，不算新泛化。
3. 原生学习闭环：真实 B 来源→新 E/F 所有者→11 次声明原生调用→普通 Reader→独立评价→固定目标。不能从旧 payload 重建旧 authority。
4. 完整成本：现有 Colab 成对测量观察到常数开销下降；逐前缀全目录扫描仍为二次访问量。增量缓存要求控制器唯一写入者、历史不可变和最终尾部同时成立，不能用 mtime 或一次 inotify 观测替代。
5. HIA：解决 ridge 下溢、累计溢出和精确舍入；区分有效 native 入口与失效的工具后端路径；逐项保留语义、编码、运行和消费者证据。
6. 七谱系与 RSI：等预算结构对照、保持、跨细胞信用及独立未来任务块；类型与文档之后，仍以消费者和任务净收益验收。

可迁移训练和科学批处理优先使用 HeptaRuntime Colab/Kaggle。本机内核隔离与持久所有者资格需要在相应宿主执行。每次修改、失败、执行和发布均绑定实际来源，不按运行时长计完成度。
