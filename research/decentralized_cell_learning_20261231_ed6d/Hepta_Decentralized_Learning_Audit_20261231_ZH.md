# Hepta 去中心化轨迹学习、权重编辑与 Neural Circuit 审计

R2 研究与开发续进版 · 2026-12-31 · 用户时区 America/New_York

## 一、结论和本次完成范围

**近期可行路线是：经授权的 Agent/MCP 可观察轨迹 → 版本化 Cell 局部学习 → 独立任务验证 → 当前 owner 采用 → 真实后继使用 → 分布式保管和工作资格。当前证据尚未证明用户越多就会自动形成更强 foundation model，也未证明权重编辑可以全面替代 BP。**

本轮没有停留在研究建议：完成了九臂冻结读出消融和独立数值复核，提交了 CI 修复及原始 Cell 操作来源绑定，继续追踪 Chain 的源码、依赖和验证身份。新结果说明，平方损失明显降低仍可伴随准确率退化；显式边际目标与有限保护有作用，但目前官方确认的净增益很小。

所有状态按实际证据记录。完整文件清单不等于每一行都经过语义审查；来源绑定不等于实际 scorer 消费权重；同机冷进程不等于独立 operator；推送不等于 CI 或生产资格通过。本文中的前序实验均标明，没有把旧运行重复计为本轮新实验。

本次续进实际始于 08:33:04 纽约时间（13:33:04 UTC）。未把尚未发生的 20 小时记为完成，没有设置每小时自动任务替代持续推导、实验和修复。

## 二、固定源码、清单覆盖和项目状态

| 截面 | Commit | 文件数 | Git blob 总字节 |
| --- | --- | ---: | ---: |
| hepta-private-ci 本轮研究基线 | `6cfe32e45411b6d7b7e9c7492ea76f368d882252` | 38,039 | 882,661,147 |
| hepta-private-ci 审计期间最新增量 | `8f002e40209b849d55f56a33a35f3e006a63bf70` | 38,563 | 912,828,170 |
| Trillionnium-Chain main 审计截面 | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 41,872 | 3,981,513,006 |
| Trillionnium-Chain 学习续接 | `ee99419a7c773f9d1ca1d940faf5bd7b0031915a` | 42,715 | 4,053,849,903 |

原三个基线清单分别由 285、424、435 个完整查询构成，保存每条路径、Git blob 和大小。Chain 学习截面的文件数和总字节与远端 CI source.json 一致。三树重复 blob 分组分别为 1,824、2,247、2,258；重复内容不自动意味着可删，因为路径可能属于不同版本证据或独立消费者。

Chain main 的 evidence 占 3,785,561,898 字节，学习截面占 3,790,292,929 字节；仓库体积主要来自证据，不能把体积增长视为能力增长。这两个固定树的 `.hia` 文件数均为 0，结论不覆盖其他分支或外部 HeptaRuntime。本轮没有删除其他任务的材料或 HIA 分支。

Hepta 已有原生 Cell、候选类型、分区状态、日志回放、checkpoint、owner、HeadLearningContract、统计合并和 typed circuit/router。上游七族、十一角色、十七绑定可继续使用。核心缺口在普通 Agentd 入口、真实 scorer 对指定 Cell 权重的消费、延迟 outcome、采用与回滚，以及跨来源净效用。

Chain 已区分运行、学习、发行与工作资格。前序 C28 checkpoint 长度/锁生命周期修复、90 项 Rust 检查和独立 fork 控制已发布；前序 native V2 的 21/21 与受控 QR→candidate→冷评价链条有原件。这些不是本轮重跑，也不是多 operator 网络证明。PR #1120 的 base 是 `fix/chain-owned-paired-readback-v12-20261227`，不是 main；prospective merge 与 head 具有相同源码树，旧 `cell.rs` 来源 pin 拒绝不只发生于 merge commit。

## 三、新的九臂实验与独立复核

### 精确对象和来源边界

本轮运行的是 **reflected operator**。归档 `native_original/network.rs` 声明 `hepta.hcsn.reflected-network.fixed-physics.8cell-166parameter.research.v1`，step 明确调用 `reflected_law_step`。166 个初始数值来自 seed 271、20 epoch Adam 的 absorbing-profile 训练结果；原训练使用 BP，不能把冻结其数值后的局部编辑称为从零无 BP 训练；固定来源 `tools/hcsn/reflected_network_20261221/fixtures/SOURCE.json` 明确声明这不是一个新的兼容 checkpoint。

因此，前 608 字节是从 absorbing 训练数值导入 reflected 运算的 76 个 body 参数。九臂之间这些数值、reflected 执行函数、8 个特征及 bias 全部冻结，仅改变后 90 个读出数值。**实验验证迁移数值初始化下的冻结 reflected 表示之读出目标；不证明原 absorbing checkpoint 被修复或保持，也不比较两个 profile 的同等训练效果。**

固定使用 256 条训练记录；历史开发集 1495 条已曝光；前 128 条保护记录仍是训练记录。所有候选在 08:57:33.032708 纽约时间封存，随后先核对旧 fixture 和原生特征，才下载完整官方 test。3498 行保留原序，无筛选、重采样或 seed 搜索。全仓更早历史是否使用过官方 test 未被证明，因此只称本轮未用于候选构造/臂选择的单次确认。

最终协议 SHA256 为 `3dbf84851d8437f6a6cdcfbd39bbd55c2ad0824154e4f240c761b7fed777a4f8`；审查前协议原件保留。两版均预先声明展示九臂描述性官方 test 分数，且只有 protected-margin 是主候选，禁止依据结果换臂。

### 所有结果，包括失败

| 方案 | 训练正确 /256 | 历史开发正确 /1495 | 官方 test 正确 /3498 | test mean CE | 修复 / 退化 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原数值起点 | 195 | 1135 | 2520 | 0.972613 | 0 / 0 |
| 复用 one-hot ridge | 181 | 1019 | 2333 | 1.875852 | 128 / 315 |
| 中心化 one-hot | 181 | 1019 | 2333 | 1.875852 | 128 / 315 |
| ridge 正温度 | 181 | 1019 | 2333 | 1.218609 | 128 / 315 |
| 训练 RMS 尺度目标 | 175 | 1001 | 2216 | 1.300626 | 118 / 422 |
| one-hot，λ=256 | 180 | 1066 | 2303 | 1.076603 | 49 / 266 |
| 无硬保护边际投影 | 196 | 1136 | 2514 | 0.972437 | 24 / 30 |
| **预指定：边际投影加保护** | **197** | **1135** | **2524** | **0.970122** | **25 / 21** |
| softmax CE 最后迭代 | 200 | 1127 | 2506 | 0.981068 | 67 / 81 |

CE 最后迭代未通过预定数值门，原样保留诊断结果，没有追加训练或放宽门。主候选准确率从 72.0412% 到 72.1555%，净增 0.11435 个百分点，通过的是预定“正确数严格增加”的弱门。`production_adoption_or_reward_authorized=false`。不能据此声称显著、无偏、跨任务或扣除成本后的生产收益。

重编译固定原生源码后，256 条拟合记录与 1495 条开发记录的旧特征/旧 logits 最大差均为 0，排除了本次数据顺序或参数布局实现错位。共同平移类别目标和正温度均保持每条 ridge 预测，却改变 CE；它们不能修复排序错误。有限控制支持“平方目标与分类决策错配”的具体诊断，不识别全部因果机制。

### 有限保护的推导与复算

将旧 logits 欧氏投影到真实类别对所有竞争类的边际至少为 1 的闭凸集合，得到 T；令 R=T−XW₀，求解：

\[
\min_\Delta\ \tfrac12\|X\Delta-R\|_F^2+\tfrac\lambda2\|\Delta\|_F^2.
\]

主候选对 92 个原正确训练锚点施加 828 条线性约束，保留至少原正边际的一半。λ>0 使目标严格凸，Δ=0 可行。对有限严格正边际集合，0<ρ<1 时，半径

\[
r=(1-\rho)\min_{i,k\ne y_i}\frac{m_{i,k}}{\sqrt2\|x_i\|_2}
\]

内的 Frobenius 球全部可行。因此，即使保护特征满秩，边际保护仍允许一个非零可塑邻域；它不同于要求所有旧 logits 完全不变。本数据 rank=9，充分球半径 0.01424831605；实际编辑范数 1.593301221 虽在球外，但全部约束通过，92 个原正确分类保留。

独立代码从固定权重和特征重新构造目标、约束与逐行预测，复现目标 98.01138419894724、最大约束违反 6.24e−14、最小实际保护边际 0.05821138480，以及官方 25 修复/21 退化和开发集 10/10。没有重新拟合候选，没有新增 body 前向。重建非负 dual 只用于固定 primal 验证，不伪称恢复原 SLSQP 内部乘子。

独立 stationarity 无穷范数 6.56e−7，以自身 3.55289 归一化后为 1.85e−7；原求解器使用不同归一化，两种 scaled 数不能混同。原始微小浮点约束违反和负 signed gap 保留，不能声称区间算术意义的精确最优。

另一个 Fraction 构造有 10 条精确条件核对：有限保护允许非零严格改进，但未受保护输入仍可能退化。它是一个构造，不是 10 个任务，也不声称新优化算法。仓库已存在二类动态边际保护，本轮增量是十类目标错配的固定消融和一次确认。

### BP 对照与完整成本

CE 使用 HIPS Autograd reverse-mode 与 L-BFGS-B，47 次迭代、54 次梯度求值；最终 scaled gradient 6.69e−7 未达原门 1e−7。独立解析梯度二范数约 5.16e−6，λ=1 强凸性给出的数值目标差距上界约 1.332e−11。原资格仍失败，但不能据此说 CE 远离最优或 BP 没有充分优化。

主 QP 使用 SLSQP、解析梯度和常量约束 Jacobian，57 次迭代、142 次目标求值；没有 body BP，仍有数值优化。单次完整子进程约 0.356 秒，CE 约 0.448 秒；未做重复稳定计时，不能据此给出全面速度优势。原 ridge 是复用解，其本次加载时间不是原训练成本。

候选构造新增 body 前向/反向均为 0；官方确认另做 3498 次原生前向、279840 步，约 2.152 秒；完整确认含下载和旧输入验证约 21.156 秒。特征、编辑计划、失败、通信、存储、部署和后继使用成本不能忽略。

## 四、最新文献与上游研究增量

2026-12-30 的一手预印本 [A Systematic Study into Weight-Space Programming](https://arxiv.org/abs/2612.48142)展示权重解释和部分特征构造潜力，但所测最强视觉/语言程序仍依赖数据拟合，且未胜过 BP。它不是普遍不可能性定理，也不是全面替代证据。[When Agents Can Rewrite Model Weights](https://arxiv.org/abs/2612.44245)说明必须控制截断、重试和生成行为修复，避免把释放既有能力直接解释为新推理能力。其余已核方法和官方梯度步骤见后面的完整文献分析。

固定 6cfe 的上游增量也保持原成功与失败：数值 belief 面板 1536 条记录中基线/候选同为 1362 正确，8 个修复/8 个退化，若干预定分组门失败；新增 95 次 native 调用是算子资格与集成检查，不是 95 个用户任务。单 Cell rate-control 原件有真实闭环，但不能替代多 Cell 质量。barycentric 面板 12 个场景的所有最终 T=1.2 检查失败，原负结果保留。上述为本轮读取的上游证据，未重复执行或冒称新增成功。

适宜继续推进的是任务分工：解析参数反演、固定表示回归、局部程序修复可直接编辑；表示学习、开放域能力和长期控制保留梯度及混合路线。是否替换某个环节，以同数据、容量、质量门和全部成本为准。


## 审计期间追加的 main 增量：8f002e40

本轮开始后的 main 又前进 82 个提交。最新固定增量截止 `8f002e40209b849d55f56a33a35f3e006a63bf70`，root tree 为 `ae046234e2d10aff4a9f1a4c23c769aff8696939`。完整清单为 38,563 个文件、912,828,170 字节；相对 6cfe 新增 524 个文件，修改 15 个既有文件，没有删除。根节点加上 78 个新增完整 tree 查询，与已有完整树的不可变子树身份共同恢复全部路径。清单压缩原件另存，不以 GitHub compare 的前 300 项代替全量覆盖。

以下是本轮读取并核对固定 Git blob 的上游成果，不计为本轮重新运行的实验。

| 方向 | 已取得的结果 | 仍保留的边界 |
| --- | --- | --- |
| CTMC 状态生成元 R5 | 原定 12 案例、36 检查点全部通过；15 个顶层检查通过。细网格对原参考的误差上界最大约 0.00143437；所有 36 点的 CTMC 上界严格低于对应旧 R4 下界 | 原 R4 的 15 个失败保留。R4 还计算新参考，R5 复用参考，不能用总耗时相除宣称加速。全空间/全时间扩散误差仍单列 |
| R9 两 Cell 静态构造 | 实际 F64/F32 字段均通过原门；q 约 0.162918；固定点分量误差上界约 1.06e−12 / 1.26e−6 | 保存字段的条件构造，没有运行新的耦合网络或异步消息面板 |
| R10 活动时钟编辑 | 实际存储 c 保持，分别计算时钟 s，使物理 rate 接近 2/5；F64/F32 原误差门通过 | 不应期 h 没有随 s 缩放；不是直接把旧 rate 除以 s。无新 ODE 或网络执行 |
| R9/R10 独立复核 | 282 项整数/Fraction、字节与回执检查通过；保留第一版哈希转录失败 | 复核原保存数据，不是重新证明原 ODE 或解析 Lipschitz 条件 |
| R11 双观测识别 | 固定金融场的 12 项检查通过；m=1.8、v≈5.60262，J=m v_c−2v m_c≈24.13842>0，Jacobian determinant≈1.00893 | 一个 rate 不能区分漂移和活动时钟；增添长期 Fano 后得到局部双参数可识别性，不等于所有参数或有限窗口观测可识别 |
| R11 有限逆域 | 独立保存算术七项门通过，正漂移半径约 3.33e−6；有精确可读入的目标域 | 后续固定半径 1/5000 只完成静审，尚不计实际资格；实际准入使用精确 Fraction 端点 |
| R12 rate/Fano 联合编辑 | 固定目标、最多 18+2 次 solve、F64/F32 实际存储复算和 owned-process 包装合同已冻结 | 当前固定树无科学结果，新科学记录为 0；预算上限不是已做的次数 |
| HIA 64-hypothesis numeric bank | 完整 896 个 F32 数值进入实际 x86_64 HIA kernel，81 次 owned native 调用，独立 Fraction 整数差异 0；最大 F64 分量差约 1.58e−6，过预定门 | Python 为宿主，数值更新无 Python fallback；整流程 49.56 秒含两次 build，不能作为 kernel 速度。零 redraw 下被 Q30 舍为零的正 prior 不会恢复，不保证全时域误差 |
| typed Cell 历史 eligibility resolver | 9 个源文件（含测试）已进入 main；原历史动作、权重、generation、NDU action subject 经既有 governed resolver 重新核对 | 113 个 Neuron scoped 检查与 reduced workspace 的 7 个相关测试；另 6 个后续 bootstrap 检查未随本次源码发布。普通 Process JSON 仍走 legacy Sparse 路径，host 须显式选择 typed route |

rate/Fano 的核心关系是

\[
r=\frac1{h+s m(c)},\qquad F_\infty=s^2v(c)r^2,
\qquad \frac{F_\infty}{(1-rh)^2}=\frac{v(c)}{m(c)^2}.
\]

当右端对 c 严格单调，先解 c，再由 s=(1/r−h)/m(c) 解时钟。这是解析算子结构能够支持直接参数编辑的具体路径；它仍受模型、域、存储格式和实际求解误差约束，不能跳到一般语义权重可直接反演的结论。

R6 已给出离散吸收角点的严格反例，否定当前核对所有 x 与所有趋零时间的统一旧推断；不否定固定 36 点。R7 的全时间积分资格核目前为冻结源/静审阶段，科学执行 0。HIA 金融值场 R11 已实际构造并独立检查 Q58 表，但其 source 登记为 UNKNOWN，尚无该算子的 native 面板。新增 numeric-bank 的原生资格不能转授给这个值场或整套训练框架。

准确的一手入口（全部固定到本次 main 截面）：

- [CTMC 与原 R4 全部 36 点比较](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/hcsn_free_boundary_audit_20261230/figures/ctmc_r5/RESULTS_AND_COMPARISON_ZH.md)。
- [R9/R10 独立保存结果复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/cell_system_review_20261231/r9_r10_saved_review/R9_R10_SAVED_RESULT_REVIEW_ZH.md)。
- [R11 双观测实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/rate_variability_20261231_r11/RESULTS_ZH.md)及[有限逆域](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/rate_variability_20261231_r11/finite_inverse/run_v1/RESULTS_ZH.md)。
- [R12 固定资源与执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/joint_rate_fano_edit_20261231_r12/RESOURCE_CONTRACT_ZH.md)。
- [完整 numeric-bank 原生 HIA 资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/numeric_bank_native_20261231/README.md)。
- [typed Cell 历史动作 resolver](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/research/hcsn_rsi_continuation_20261231/cell_resolver/README_ZH.md)。
- [R6 静态审阅及角点边界](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/ctmc_first_passage_bound_20261231_r6/ROOT_STATIC_REVIEW_ZH.md)、[R7 当前状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/ctmc_uniform_bound_20261231_r7/README.md)、[HIA 金融值场状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8f002e40209b849d55f56a33a35f3e006a63bf70/tools/hcsn/hia_feedback_field_20261230_r11/README_ZH.md)。


## 五、完整架构、理论与 HIA 分析

以下保留已经核对的理论与架构；前序测试本次未重复运行。新增实验及 profile 来源边界以本版第三节为准。新 HIA 和 typed resolver 资格见上一节。

### 三、轨迹接入与系统分层

可实现的近期路径是：经授权捕获可观察输入、输出、工具调用与结果，形成版本化轨迹；将它们映射到固定表示和明确监督目标；在预算内产生 Cell 候选；独立验证未来任务和旧能力；由当前 owner 采用；记录真实后继使用。可见行为能监督工具选择、参数构造、局部预测和技能组合，不能假设有权读取其他 Agent 的隐藏推理，也不能凭有限轨迹唯一复制其内部权重。

推理、学习和发行应采用不同节奏。快路径执行 Agent 与私有状态更新；中路径做局部 Cell/organ 适配和候选评价；慢路径做 base release、版本资格与发布。每次 token 或工具动作等待链确认，会把通信与确认成本放在最敏感的交互路径上。Chain 的既有 operating boundaries 已区分这些节奏。依据：[执行与学习边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md)。

来自不同 teacher 的轨迹需要共同可观察目标、来源版本、任务上下文和真实 outcome。相同维度、相同模型名称或相同 action 标签，不能证明隐藏表示坐标兼容。初期应优先共享固定 encoder 与 feature contract，在小型可塑参数块上累积信息；异构表示适配、长期状态、策略目标变化和普通入口接线应分别验收。

相关一手先例包括[Agent Lightning](https://arxiv.org/abs/2608.17528)的harness/训练分离与[Fed-SE](https://arxiv.org/abs/2512.08870)的异构Agent轨迹学习。这些机制为接入架构提供参考；其中使用梯度训练的收益仍应按其实际方法记账。

### 四、固定表示下为什么可以无 BP 学习

令固定特征含 bias 为 x_i∈R^d，目标为 y_i∈R^p，读出矩阵 W∈R^{p×d}，先验 W₀ 固定。一个具体目标为

\[
J(W)=\sum_i\|Wx_i-y_i\|_2^2+\lambda\|W-W_0\|_F^2,\qquad\lambda>0.
\]

定义 S=Σ_i x_ix_iᵀ，T=Σ_i y_ix_iᵀ，则

\[
W^\star=(T+\lambda W_0)(S+\lambda I)^{-1}.
\]

同一个表示、目标、单位、先验和版本合同下，不相交分片的 S/T 直接相加等于集中统计，正则先验只加入一次。现有 HeadLearningContractV1 已绑定 encoder、feature schema、normalization、target units、objective、prior、generation 和 action IDs；精确去重与明确 action permutation 也已有接口。不同合同不能静默合并。依据：[native 合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-neuron/src/head_learning_contract.rs)、[既有 QR 摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/parameter_field/MERGEABLE_READOUT.md)。

实际应解线性系统或使用 QR/SVD。标准 RLS 在固定目标下与批量解等价，不需反向穿过 encoder。直接平均本地权重一般错误：两个仅含bias的合法样本 (x,y)=(1,1)、(1,0)，λ=1、先验0，本地解1/2和0，平均1/4，正确全局解1/3；重复加入先验则错误地得到1/4。

完整数据损失还需要逐动作常数项 c_a=Σ_i y_{i,a}²：

\[
L(W)=\operatorname{tr}(WSW^\top)-2\operatorname{tr}(WT^\top)+\sum_a c_a.
\]

原始特征为零、增广偏置坐标恒为1的两个样本，目标(+1,−1)与(0,0)的 Gram/RHS 相同，最小残差却为2与0。前序研究轮次 native 补丁补齐这项；Q24 单位权重、最多2¹⁶行、每目标绝对值≤8×2²⁴时，每动作能量≤2⁷⁰，i128足够累积。它不是所有后续权重乘法的自动溢出证明。

保护旧 key K₀ 时，令 N 为 K₀ᵀ 零空间正交基，将编辑限制为 Δ=ZNᵀ，即 ΔK₀=0。当旧 key 满行秩，可塑空间耗尽，完全保留要求下只能零修改。表示缺失也无法靠 readout 补足。encoder 变化后，旧 key 保护范围和统计量含义都要重建；只有明确线性传输等特殊结构能直接搬运旧摘要。

Q、reset 或 NDU 的目标依赖策略时，上式只求一个固定快照的回归子问题，不等于整个策略迭代已经收敛。完整公式、RLS 推导和反例见 [权重编辑研究附件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/appendices/weight_editing_review.md)。

#### 固定策略的无 BP critic：进一步明确了可用合同

经典 LSTD 提供另一条具体路径。对固定策略转移 P、0≤γ<1、stationary 分布 d、D=diag(d) 和 C=ΦᵀDΦ≻0，定义 A=ΦᵀD(I−γP)Φ。Jensen 与 stationarity 给出 ||Px||D≤||x||D，进而

\[
\frac{A+A^T}{2}\succeq(1-\gamma)C\succ0.
\]

因此固定策略的投影 Bellman 方程可直接求解。分片统计为 Σφ(φ−γφ′)ᵀ 和 Σφr；它们可以相加，但前者一般不对称，不能静默复用现有监督 Gram，亦不同于普通 Bellman-residual least squares。总体矩阵可逆不保证有限样本经验矩阵可逆或数值稳定；经验矩阵仍可能奇异或不满足相同正定界，需要另设采样、条件数与求解残差要求。

前序研究轮次精确核对一个 off-policy 反例：P=[[0,1],[0,1]]，D=diag(0.99,0.01)，Φ=(1,2)ᵀ，γ=0.9，投影迭代增益909/515>1。该 D 非 stationary，所以不满足定理；其直接线性方程仍有唯一解。这个反例只否定“γ<1就自动收缩”，不否定所有 off-policy 解。

固定 f7/cd0 的 codex-rs 源码中，Bellman train 目前是 target builder/兼容别名，另有 tabular target 均值和完整状态 moment-NDU backup；未发现明确的 LSTD 接口。以上合同也不自动适用于非线性 NDU、actor、混合用户策略或变化 encoder。完整源码核查与推导见 [固定策略审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/lstd_review/fixed_policy_review.md)；经典来源为 [Bradtke 与 Barto，Machine Learning 1996](https://all.cs.umass.edu/pubs/1995_96/bradtke_b_ML96.pdf)。

#### 在线运行：时间对齐与固定先验

具有相同表示、目标、逻辑时刻单位与遗忘因子beta的来源，若在t_c形成统计，合并到T时应将Gram、RHS和目标能量都乘beta^(T−t_c)。逐样本指数相加得到集中权重beta^(T−tau_i)，因而在互不重叠样本条件下严格等价。该逻辑时刻需要明确定义，不能直接混用各机器墙钟。

若H_t=G_t+lambda I、C_t=B_t+lambda W0，固定先验的递推必须包含：

\[
H_t=\beta H_{t-1}+x_tx_t^\top+(1-\beta)\lambda I,\qquad
C_t=\beta C_{t-1}+y_tx_t^\top+(1-\beta)\lambda W_0.
\]

直接衰减H/C会连同先验一起衰减，求的是另一目标。一维例子lambda=1、W0=1，初次样本x=1,y=0；下一时刻无新观测、旧数据衰减beta=1/2时，固定先验解为2/3，遗漏刷新会得到1/2。前序研究轮次7项Fraction精确控制一次通过，包含时刻对齐、重复事件拒绝与该反例。它是合同层等式与构造控制，没有改变原生V1单位权重接口。见[推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/online_decay_merge/THEORY_ZH.md)与[原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/online_decay_merge/RESULT.json)。

### 五、最新权重编辑成果如何解释

官方实现确认 ROME 的 compute_v、MEMIT 和 AlphaEdit 的 compute_z 在目标向量构造中使用 Adam/backward。最终权重写入的闭式解不代表整条编辑流程没有 BP。MALMEN、GRACE、WISE 也有各自训练或梯度步骤，完整成本应计入。已核一手实现与引用见 [文献审查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/appendices/weight_editing_review.md)。

| 一手来源 | 核对结果 | 对 Hepta 的意义 |
| --- | --- | --- |
| [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/) | 某 Qwen 小模型通过少量权重修改大幅改善循环；Gemma 小模型对照改善很小 | 优势依赖模型与故障，必须加生成修复对照 |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 从规则/少量演示生成可复用权重程序，安装新计算 | 不能断言 WSP 只能修旧能力；结构化计算安装值得推进 |
| [SELFWRITE](https://arxiv.org/abs/2611.29513) | 五代自写低秩编辑有有限测试改进 | 支持有限递归编辑探索，不证明无限 RSI |
| [ALTER](https://arxiv.org/abs/2612.16706) | 先梯度 LoRA 学新任务，再无梯度编辑缓解遗忘 | 表示学习与编辑可以互补 |
| [When Agents Can Rewrite Model Weights，v2](https://arxiv.org/abs/2612.44245) | 48个匹配会话；重试截断响应可解释部分既有提升 | 同预算比较解码、重试和 harness 修复 |
| [MapWSP](https://arxiv.org/abs/2612.45923) | 困惑度改善未可靠迁移，四个编辑中三个准确率下降 | 代理分数改善不能替代跨任务效果 |

近期条目按作者报告处理，前序研究轮次没有独立复现这些完整大模型实验。Hepta 应分别测量解析估计、程序安装/修复、一般表示学习和长期控制，不用一种任务的结果为其他类别关单。

普通 RLS 每样本一般需要 O(d²+pd) 工作和存储；线性层 SGD 每样本可为 O(pd)。解析解可能减少迭代与反向存储，但单步并不自动更便宜。encoder 前向、编辑规划、保护空间维护和全部失败尝试同样要计成本。

### 六、前序研究轮次64组数学控制

两种分布各32种子，6客户端、24维特征、3输出、672条训练记录、2,048条合成评估输入。第二分布特意让各客户端仅观察不同特征子块，是异质性反例，不是对所有联邦学习方法的排名。

| 指标 | 实际结果 |
| --- | ---: |
| 合并统计与集中批量解最大差 | 1.5543e−15 |
| 在线 RLS 与批量解最大差 | 1.4433e−15 |
| 给定保护 key 最大变化 | 4.164e−16 |
| 16维全部保护后 | 编辑为0，相对新编辑残差1 |
| 仿射特征拟合 XOR-sign | MSE 1.0 |
| 加乘积特征后的同一问题 | MSE 6.25e−18 |

| 分布 | 合并统计求解平均测试 MSE | 本地权重平均 | 按样本数平均权重 |
| --- | ---: | ---: | ---: |
| IID | 4.0239e−6 | 4.0918e−5 | 9.4012e−6 |
| 分离特征支撑 | 4.0288e−5 | 0.69380 | 0.71085 |

这是标准 NumPy float64 数学 oracle，不是新算法。native Q24 由独立 Rust 测试验证。本节没有运行 BP、网络或真实用户训练。全部种子与验收条件保存在 JSON 中，移除不符合仓库风格的 future import 后根线程重新运行，7项验收仍全部通过。


### 七、高效 Neural Circuit 与组织形成

每条边需要明确表示版本、端口维度/单位、事件时序、reset 规则、可用状态、拒答语义、成本与副作用权限。向量长度相等不能代表语义一致。

已有原生 router 与 typed graph 可以作为执行层。高频耦合边优先本地，远程边使用稀疏事件或批量统计；路由器应能拒答、回退和记录因果引用。专家划分与新边应由实际任务误差和成本决定，不能以增加 Cell 数或连接数本身当作进步。依据：[CellCircuitRoutePolicyV1](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-intelligence/src/cell_circuit_route.rs)、[typed circuit](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/codex-rs/hepta-automation/src/circuit_v2.rs)。

循环连接需要额外稳定性条件。若非负影响界 G(t) 对所有允许图都满足同一个正权重向量 v 与常数 q<1：

\[
G(t)v\le qv,\qquad v>0,
\]

则相应加权无穷范数给出共同收缩界。对相同输入、模式与更新/读取调度的两条轨迹，它控制的是增量误差，不要求所有模式具有共同固定点。若要进一步证明到同一个静态点收敛，还需要共同固定点。不同输入、读取时刻、reset分支或参数编辑引起的差异须单独纳入有界扰动。各图单独谱半径<1不足以保证任意切换稳定；已有2×2反例保留在原证明中。

具体令0≤q<1，事件t将状态t更新为t+1，读取延迟为0至D，每个滑动B事件窗至少更新每个坐标一次，初始历史包含−D至0，归一化扰动不超过R。设S=R/(1−q)，M0为初始完整历史中归一化误差超过S的最大正部。仓库已有完整历史证明给出

\[
H(t)=\max_{t-D\le s\le t,i}\frac{e_i(s)}{v_i}
\le S+q^{\lfloor t/(B+D)\rfloor}M_0.
\]

q=0时约定0^0=1。一个B窗覆盖全部当前坐标，再经过D事件才能让旧历史退出，所以不能只检查当前状态便宣布整个历史已经收缩。这个速率用逻辑事件数计量，尚不提供墙钟时延或吞吐保证。显式B+D与扰动形式归于仓库既有推导；经典背景为[Bertsekas 1983](https://www.mit.edu/~dimitrib/Distr_Comp_Fixed.pdf)。

前序研究轮次新增六个精确控制：B=1,D=2,q=0时当前状态在t=1归零而完整历史到t=3才归零；共同q=1/2但不同固定点可产生4/3↔2/3；reset两分支导数均1/2而跨边界增益无界；同一初始历史的不同合法读取时刻产生1/2新差；向上Q16系数量化会把严格小于1的乘积推到1；持续偏置1/8在q=1/2下达到1/4误差半径。六项一次执行通过，用于检查适用边界，没有替真实运行系统测出全域增益或网络调度资格。

若编辑相对冻结参考映射在整个合法域的归一化差异不超过ε，可在上述条件下取R=ε，得到ε/(1−q)半径。动作保持还需相同action语义及读出误差界η，并要求原最佳动作间隔大于2η。有限样本残差不能建立全域界，隐藏状态稳定也不保证任务收益。精确Memory恒等坐标的增益为1，应作为具有独立不变量的记忆子系统处理，不能为套用严格收缩式擅自添加遗忘。

执行记录分开保留：早期固定f7的gain_bounds单测11/11；上游Colab morphology原面板15项；前序研究轮次新增精确控制6项。前序研究轮次没有复跑上游15项面板。依据：[固定f7 gain_bounds](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/hcsn/cell_graph_20261229/gain_bounds.py)、[28份原件及完整独审](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/circuit_delta_review/CIRCUIT_DELTA_REVIEW_ZH.md)。

组织形成应具体化为可撤销的建边、分裂、重复子图提取、低贡献边移除与保性能压缩。持续的误差集中且已有专家无法低成本覆盖，可以触发一个 Cell 拆分候选；独立任务确认新增效用和旧能力保留之后，再由 owner 更新路由。固定图、随机图、学习图需要在相同任务和总预算下比较，记录真实时延、通信和失败成本。

共享表示下的可加统计可以支持并发学习；不同策略、异构 encoder、不同单位和不同目标的统计不能直接混在一起。来源增加只有带来新的可靠信息且系统能表示和利用它时，才可能形成质量增长。

#### 复用七族，按任务决定可塑结构

| 族 | 主要任务 | 优先更新对象 | 验证重点 |
| --- | --- | --- | --- |
| Perception | 多模态与工具状态表示 | adapter、schema projection、必要时stem | 区分度、漂移与下游迁移 |
| Memory | 检索/写入/遗忘 | key/value、索引和写门 | 冲突、过期、回放、权限 |
| Prediction | 状态/失败/首达预测 | 解析状态参数与局部读出 | 校准、时间和reset语义 |
| Control | continuation value、NDU与预算 | 固定目标epoch下的Q/value模块 | 长期结果、目标变化、费用 |
| Action | 工具选择/参数/技能 | 策略head和程序块 | 真实协议与环境成功 |
| Verification | outcome和保留评价 | 校准器与评价规则 | 与编辑器隔离、泄漏与去重 |
| Learning | 编辑、分化与压缩 | 结构化编辑程序和资源分配 | 独立验收和失败回滚 |

不必预先固定一个永久最优的细胞种数。共同stem按版本稳定，局部plastic blocks可并发学习，再经较慢的压缩或表示迁移吸收知识。旧统计在新表示中的含义必须重新建立。HCSN的状态/首达/reset归纳偏置适合哪些具体任务，由实际比较决定。

### 八、Proof-of-Useful-Work 与规模收益

服务完成、能力改进和工作资格是不同判断。按合同完成评估的 NoUpdate 也可能获得基础服务费；额外改进奖励必须依赖冻结的未来对照、旧能力保护和成本。执行算子正确、生成新权重、退出码为零或重复投票，都不足以直接证明新增有用能力。Chain 原始学习 join 对完整 PoN-funded evolution cycle 仍记录 HOLD_NO_GO；采用与结算必须由各自当前 owner 确认。依据：[学习 join](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/CELL_LEARNING_ITERATION_JOIN_V2.md)。

可以把配对净收益写成

\[
D_j=U_j(candidate)-U_j(baseline)-\beta\Delta C_j.
\]

当 D 在 [a,b] 中且独立性等前提成立，针对固定采样分布平均期望净收益，一次确认的一侧 Hoeffding 下界为

\[
\bar D-(b-a)\sqrt{\log(1/\alpha)/(2n)}.
\]

反复自适应尝试、重复看同一保留集、复制轨迹时，不能照用同一 n 和 alpha。持续风险账本应保存暴露、来源分量、依赖、失败和预算。不同 ID 不证明独立用户；记录摘要不能证明老师标签真实。

完整成本包含 teacher/工具结果、encoder 前向、编辑规划、失败候选、统计/子空间维护、验证、CPU/GPU、存储、网络、部署和后继服务。只测冷进程 CPU 不足以证明净收益。现有 Chain 已区分这些对象，但本地账本和有限 source 配置尚无真正多 operator 全生命周期证据。依据：[工作边界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/development/specs/pon/HEPTA_OPERATING_BOUNDARIES_V1.md)、[来源与效用](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8ec1f0edb1258f0a66386e58aba0ddc1a3df585c/scripts/dev_clustered_usefulness.py)。

更多用户可能增加独立经验，也会增加重复、相关性、冲突与验证成本。HeadLearningContractV1/HeadStatisticsV1 最大64维输入、16动作的 Gram/RHS 为84,240字节，目标能量最多加256字节；65,536个 Digest32 裸 ID 另需2MiB，集合和来源元数据还有开销。既有宽词表 QR 摘要约51.6MB。应实测网络和有效覆盖，不能声称摘要所有部分均与样本数无关。

轨迹学习应获取可观察功能和技能，而非假设唯一还原老师权重。可逆 A 给出 Wφ(x)=(WA⁻¹)(Aφ(x))，内部坐标不唯一；有限轨迹以外更有未识别行为。缺失知识、隐藏状态和反事实动作效果需要额外覆盖。

新的 foundation model 需要在断开原老师的推理中处理跨来源、跨工具族、跨时间和未见组合任务，保留旧能力，学习新表示，并具有扣除通信/验证/路由成本后的规模收益。专家并列和教师蒸馏可以是中间形态，最终称谓由能力证据决定。

### 九、HIA 的作用与实现优先级

HIA 适合统一端口 ABI、确定性数值、资源预算、机器身份、版本切换和回滚。优先对象是矩统计、稳定 QR/Cholesky、低秩投影、范围/范数检查、候选编码、状态迁移及路由核。解析结构使这些对象更容易检查与编译，但不会自行产生监督信号或解决表示缺失。

当前不能把所有 HIA 能力一概记为未执行。新 fixed-gain CMOV 已有 scalar refinement 与冻结 workload 的真实 native 调用：798次返回和226次 abort probes。它也明确 adopted=false、outcome=unchanged、net_optimization_benefit_proved=false。Q24 field/phase、borrowed-buffer 与该 scalar 候选的资格范围不同。

488f的新26-op radius-switch已有21,087个唯一输入的独立u64解释器与独立Fraction oracle对照：4,576次返回、16,511次trap、0不一致；512个冻结输入已包含其中，1,024项组合检查另计。native_admitted、native_executed、agentd_qualified、universal_equivalence_proved均为false。此前19-op affine的17,112例解释对照复用了builder的期望规格，不能称两份独立规格；其原生尝试亦未取得成功资格。CMOV的native证据不授予这些新算子相同资格。量化后的增益乘积、输出再次输入的范围，以及真实消息队列和owner均需独立检查。见[HIA增量核查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6ba82576e0edd5ba975faaeca48975f9369d46c5/research/decentralized_cell_learning_20261231_ed6d/research/circuit_delta_review/CIRCUIT_DELTA_REVIEW_ZH.md)。

前序研究轮次目标能量补丁属于现有 Rust 模块，不冒称 HIA 重写完成。迁移应保留同语义参考和失败门，测完整消费者路径，再决定采用；单算术核速度不足以推断训练框架整体优势。依据：[HIA CMOV 原件](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/cell_system_review_20261229/continuation_7ecbb/graph_gain/hia_fixed_gain_cmov/README.md)。


## 本次实际修复与发布记录

### 九臂研究：已发布并独立读回

独立研究分支 `feature/hepta-readout-objective-20261231-ed6d` 已发布为 [`f659b930b90670ae7411a67f9e21f108ba2a056f`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f659b930b90670ae7411a67f9e21f108ba2a056f)。固定父基线为 6cfe，四个可审提交分别保存协议、方法、确认/复核和完整结果，全部九臂、原失败、计时与固定权重保留。根节点 compare 核对为四个提交、102 个改变文件；主候选完整参数由发布代理回读，匹配原 SHA。原始102文件归档独立保存，两者文件集合不同。

### CI 修复：PR #8906

[PR #8906](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8906) 已包含两个正常前进的提交。

| 提交 | 修复 | 实际验证 |
| --- | --- | --- |
| [`d6fad47b48f63e8f2d6a85afd294cafff2801ae8`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d6fad47b48f63e8f2d6a85afd294cafff2801ae8) | 完整/增量 Starlark 使用同一选择函数；排除误入的 JSON/log；空列表不启动等待 stdin 的 buildifier；Windows checkout 前设置 core.longpaths | 新增 3 项原失败回归修后通过，原 32 项通过；完整清单 251→245，恰排除 6 个非 Starlark 文件；固定 Ruff 与 6 个 workflow job 的 YAML 检查 |
| [`d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d2ab3bfd541bb2c07c84a686a71428ed0ec1c7dc) | native test/clippy 选择 codex-v8-poc 时启用 sandbox feature，与既有校验过的 sandbox 库一致；保留 linked-library 断言和双变体 canary | 48 个依赖选择测试通过；新增回归含 4 个子情形；固定 Ruff 通过 |

本地未运行原生 Windows。V8 原生资格尝试在 staging 阶段先后遇到缺失对象、wrapper 环境变量、临时目录配额和下载连接重置，原失败均保留；最后使用独立 TMPDIR 后仍在下载阶段连接重置，6 个 native V8 测试和 clippy 没有执行。远端 canary 总状态成功，但展开记录发现此次只执行 metadata，两项原生构建 skipped；blocking CI 尚待执行和结果。不能将总状态成功写成原生构建测试已过。

### 原始 Cell 操作来源：PR #8907

13 文件增量已推送为 [`fbf9eacdde38cb38e25299cc312661ca800f697b`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/fbf9eacdde38cb38e25299cc312661ca800f697b)，tree `24b28415d311c9c931f3a13c100d4ec71896d1e7`，分支 `feature/cell-operation-provenance-20261231-ed6d`，打开 [PR #8907](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8907)。远端 compare 读回为 identical，ahead/behind 均为 0。

旧风险是把当前共享 journal head 用作原操作身份：另一分区推进后，同一操作的来源会漂移。新实现按 scope、operation、request 对完整有界 journal 重放，返回原 commit frame；从原冻结 definition 和 Cell 输入重建 request。Agentd 显式绑定完整一一候选映射、Action/Abstain 语义、原 frame/definition/epoch/request/checkpoints/model_output/objective/run/episode，再在现有唯一 writer lock 内重新验证来源并沿原提交路径写入。

验证包括跨分区推进、原操作重放、改变 request/映射、旧签名、冷重开、损坏后缀、source reset 和丢失 ACK。Neuron 417/417、Agentd 6/6，均 0 skip；Agentd 是 1 个新增集成测试加既有 fixture/boundary 检查，不能说 6 个新测试。第一次 tuple-variant 编译错误和 TMPDIR 配额失败原件保留；成功运行使用进程专属 TMPDIR。

随后限定 `just fix -p codex-hepta-neuron -p codex-hepta-agentd` 与 `just fmt` 均 exit 0。按 AGENTS，fix/fmt 后没有重跑测试。13 个测试前源哈希逐一匹配原件；最终 13 个源文件逐一匹配 ROG 哈希。9 个文件字节变化为格式、等价表达式布局、re-export 排序及新增测试中两处末次使用的冗余 clone 删除；断言、条件和签名字段未变。额外 Clippy 的 compaction 文件改动已另存后恢复，剩余 diff 恰好 13 个路径。

完整 patch 57,115 字节，SHA256 `5c59cc9aa4eb0ee961c4d1e5e71cf9680e0628ad84198987b1095080a2b2dc38`。该来源绑定保证已选择 Decision 与原 Cell 选择一致，**并不单独证明生产 scorer 消费了这些权重**。现有 robust 普通消费者的来源修复在独立目录推进，没有借用这里的测试资格，也没有新建平行 daemon provider。

### Chain C29：有限维护与未知执行状态

已核 158 个唯一输入、174 项声明、146 个闭包文件和 6 个可达 Cargo crate；相比旧合同仅主 Cargo.lock 身份变化，没有扩展 crate/path 范围。旧合同/roster 保留，新版本明确列出遗漏和新增控制。某完整命名 runner 包含本次未执行的研究模块，因此不声称其整套 roster 已通过。

fuzz lock 正常依赖维护先离线失败，随后在线 workspace 更新成功，仅新增 socket2、checkpoint-store、checkpoint-types 和一个既有依赖记录；原 `cargo fetch --locked` 和 `metadata --locked` 成功。主 lock 未改，没有开展模糊攻击或密码学攻击研究。

原 key `chain-c29-source-commit-and-functional-gates-ed6d-v1` 同参数协调恢复为 job `1a2cc87c8d2-13a23-4e1d`，`reused=true`、`launch_state=launch_unknown`，错误为 Remote launch outcome unavailable。正式 status 返回原远端 helper 目录缺失；首次 Mac 只读 scp 时 source-commit.json 和 source-validation.json 尚不存在。未知不等于未执行或已执行，不能捏造新 source SHA 或测试通过，恢复必须保持原身份及历史效果的不确定性。

随后通过正式 process_retire_unobserved 在原 launch lock 下保留不可变 fence，状态 retired_unobserved、future_original_launch_fenced=true；历史执行和效果仍为 unknown，不能据此说从未执行。先只读核对 HEAD 仍为 ee994、index 空、恰 15 个候选路径且 SHA 全部匹配冻结清单，再启动一个新的明确任务，原退休请求不重放。

新 source 已形成 `3a73a665400a33dfbb79c9168b548c4dbb6cc405`，父为 ee994。实际限定门为 22/22 当前输入、15/15 完成协议、44/44 来源、206/206 项目边界，全部通过；原 fetch --locked、两个 Cargo metadata、pon-node fmt、diff 和 preflight 通过，source 工作树干净。85/30 项 roster 是静态清单，不是完整研究 runner 的执行计数。精确 metadata 子提交为 `f47dd87a23cb8ab9793c5afcb94f21e2d468a70f`；staged/child pre-commit、pre-push 与 V29 structure-only 通过。owner Clippy 在 C 编译阶段因 ROG /tmp 配额退出101；正在用任务专属TMPDIR对相同源码恢复验证，未把环境失败写成已通过。远端发布结果单独记录；旧 cell.rs pin 与全环境资格仍不混为已过。

## 剩余 blocker 与关闭标准

| 优先级 | 工作 | 当前状态 | 关闭需要的实际证据 |
| --- | --- | --- | --- |
| P0 | 必需 CI 与环境资格 | 两个 Hepta 修复已推；原生 V8/Windows 与 Chain 个别路径仍未闭合 | 固定提交上必需 job 真正执行通过，原失败有单独解释和修复 |
| P0 | 原 Cell 操作来源 | 13 文件已推，有限验证完成 | 保留本次提交/测试/格式原件；远端 required CI 单列 |
| P0 | 普通消费者使用指定权重 | robust 路径已定位，独立修复中 | 普通入口真实 scorer 消费指定版本，跨分区重放来源稳定，RunStart/receipt 语义保留 |
| P0 | C29 source 与验证配对 | 原请求正式fence并核现态；新source/metadata及限定门已形成，Clippy受临时目录配额阻断 | 相同源码Clippy恢复、精确提交对远端发布；历史未知保留 |
| P1 | 真实 Agent/MCP 轨迹闭环 | 有可复用合同，未取得完整真实用户证据 | 授权可观察轨迹、真实 outcome、分区、撤销、采用及后继使用 |
| P1 | 任务效用与遗忘 | 九臂消融完成，唯一主候选只小幅净增 | 新冻结来源/任务、与本次选择隔离的确认、保留和全部成本 |
| P1 | 多 operator 演化 | 同机/冷进程不能代替 | 独立保管、发现、加载、权限、撤销和持续服务联合记录 |
| P1 | Circuit 自组织质量 | typed executor 与条件稳定界已有 | 同预算固定图/随机图/学习图，真实质量、时延、通信与结构贡献 |
| P1 | HIA 完整消费者资格 | 局部算子范围不同 | 同语义源、量化后检查、native 执行与 Agentd 全链路成本 |
| P2 | 一般性替代 BP | 仅特定子问题可替代 | 包含表示学习、多任务、同质量和全成本的强基线 |
| P2 | 新 foundation model | 尚未成立 | 教师断开、未见组合、跨域迁移、长期保持及有效规模曲线 |

同一官方 test 已曝光，后续不能继续在其结果上调参后再称独立确认。真实轨迹采集和多 operator 的授权、效果与结果也不能用合成 fixture 冒充。代码测试、任务收益、参与者独立和结算完成各需自己的证据。

## 证据、源码与阅读入口

新九臂原件包有 102 个文件，3,458,698 字节，SHA256 `60cdab3f89908ec1072982919b196b4d19bf4a1bf9b53e3b4dcd024b05879fc5`，ROG 与 Mac 原件已一致。包括全部九臂、失败资格、固定权重、原生特征、官方源数据、逐行预测和实际回执。后续 dual/CE 诊断与报告独立保存，不伪称包含于较早封存包。

根独立结果 4,712 字节，SHA256 `9cda5ac669f6ea1bcacc7d996fc8148efbbb49270bcfb8dbef7ba7d4add4160c`；原确认 RESULT.json 为 53,596 字节，SHA256 `0f85bc74698fe70d21f1f927eb526a92496466ce47fbcdae863f2de2882f695c`；主候选完整参数 SHA256 `6a7e4caa00bb7445f42b061ad976107f414d2271a1c8f0ee455de2c41fe28d96`。根验证 0.061 秒是脚本内 wall，不是完整进程成本。

详细九臂报告、理论、协议历史与精确来源在 `research/readout_objective_alignment_20261231/`；总体续进证据包保存三份源码清单、CI 修改/回执、有限边际 Fraction 构造、独立重算源及结果和来源修复发布记录。原件、修改、解释与资格分别保留，后续更新不覆盖原实验失败。

