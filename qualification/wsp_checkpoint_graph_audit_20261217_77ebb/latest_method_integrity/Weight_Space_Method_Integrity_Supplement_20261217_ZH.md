# Weight-Space Programming 方法完整性补充审查

日期：2026-12-17。核对范围：四项作者一手材料、已经完成的原始工具库复现、fit53 研究 checkpoint 的既有受控实验，以及本次追加的 WeightLoop 官方 CPU 测试。本报告没有读取本轮 Fresh128 的实验输出，没有按其结果选方法或修改候选。

## 结论

当前准确的成果名称是：**上游工具库与官方 CPU 工作流复现，加上真实 Hepta 研究 checkpoint 的受控适配实验**。四篇工作的完整论文实验均不能标记为“已全部复现”。

尤其需要区分三个事实：闭式求解仍可能使用监督目标；不用反向传播不等于不用反馈或拟合；参数写入后重载成功不等于已经完成由新模型选择下一批真实实验的连续闭环。

## 一、原方法—本次完成—缺口矩阵

下表的论文结果全部是作者报告，不是本任务重测所得。论文版本与仓库提交分别记录，避免把当前软件示例当成原论文的全套实验。

| 工作 | 原方法的必要步骤与作者报告范围 | 我们已经实际完成 | 尚缺部分与可用措辞 |
|---|---|---|---|
| **Standard Library**，arXiv 2612.22773v1，12 月 14 日 | 在有激活探针预算、禁止未计量前向的 WeightBench 中，Agent 调用五类静态代数原语；比较 raw、hints、SDK、CLI、MCP，并检查完整轨迹。作者报告 20 任务、222 个验证通过运行，另保留超时和 quarantine。[P1] | 原仓库提交 ca2afba7 的 19 个文件按 Git blob 核验；原数学、guard、14 条 CLI 和 9 个 MCP 工具测试已跑；24 固定种子 SwiGLU 算子对照已完成。fit53 还直接调用原 nullspace_linear_patch。[H1] | 未重跑 20 任务的 Agent 会话、相同模型/提示/预算及评分轨迹。可称“作者原语与接口测试复现”；不能称论文 benchmark、API 成本比或模型分数独立复现。Hepta 完整前向评价不受 WeightBench 的禁前向协议约束，二者评测制度不同。 |
| **WeightLoop**，arXiv 2611.07319v2，11 月 14 日 | 固定编辑程序从原始 θ₀ 与累计反馈重算总更正；在反馈折上选择、全反馈重拟合、写入原生参数并重载，再由更新模型选择下一批实验。四项原生科学任务与 Adam 共享反馈、可写坐标、验证规则；作者报告误差降低 5.10–18.56%。[P2] | 本次追加原提交 cbd76b57 的 17 文件闭包：18/18 原测试通过，官方 planted CPU 示例通过原生重载断言。Hepta 已有独立的冻结候选、完整 Actor 与双 law DAG 验证，但不是作者四项任务的运行。[H2,H3] | 未重新生成作者 LLM 编辑程序、未运行 GEARS/PhaseNet/ClimaX/FNO2d 原数据和适配器、未完成由更新模型驱动真实下一批测量的闭环。官方结果表重算也不能代替这些科学拟合。 |
| **WeightCode**，arXiv 2611.25476v2，11 月 26 日 | frozen LLM 构造可复用程序 p(W,I)，允许前向/激活；8 次外部检查与保留条件选程序；在独立训练网络上重新执行程序，并做机制干预、连续能力安装。主协议排除输出目标梯度优化、有限差分优化及 label-derived target solver；部分探索另列。[P3] | 我们保存了可重放编辑程序、对照、参数与输入身份；做了模块干预和完整 Hepta 任务评价。这些是独立 Hepta 适配。 | 未执行其 SCAN/BabyAI/ImageNet 原程序与原测试集，未做跨独立训练 checkpoint 的程序迁移。我们的监督 ridge、Bellman/安全集合约束 QP **不属于其主协议复现**。同为 8 次 validation checks 不能抹去信息、目标、可写参数、LLM 规划与计算预算的区别。 |
| **Sparks**，作者文章 11 月 2 日，11 月 12 日补充 | 这是能力现象集合，作者明确不是统一编辑算法。不同实验分别允许原始权重阅读、Python 或有限前向。Qwen 实验用训练集练习题和 10/25/50 次前向预算，定位两个 MLP 层的循环方向后编辑；作者报告 MATH-500 7.9%→48.1%，并保留 Gemma 未确立提升的结果。[P4] | Hepta 的输入依赖诊断、删除 charge 列、反事实副作用及补偿属于相似研究思路；我们没有运行其 Qwen 或游戏实验。 | 未按作者日志重建 Qwen 修改、采样参数与全部评测，也未重做其他七组实验。不能借其分数声称 Hepta 收益，或把 Qwen 的有限反馈实验写成“只看权重零反馈”。REA 只可作为逆向工具架构类比，不能当作这四项工作的共同算法名。[H1] |

### 两项容易混淆的协议细节

**WeightLoop 不是全框架无梯度。** 官方平方误差分支使用解析正则最小二乘，smooth-MAE 分支使用带显式梯度的 L-BFGS-B；功能 MLP 的 multilayer 分支还用有限差分构造局部响应。我们的官方示例最终选中 output 分支，不能因此概括其他路径。它的两个 static-reference 原测试还分别运行解析求解和 Adam。[P2-code,H2]

**WeightCode 的主论文与当前应用默认值应分开。** 论文一般编辑上限是参数数目 20%，二维及以上张量的相对 Frobenius 限制还具有任务例外；当前 README 描述应用默认 5% 和另一组发布流程。复现应跟随指定论文任务的原配置，而非混用最新 CLI 默认值。公开的 SCAN 命令会重建原程序输出；ImageNet 快速命令主要核读已编辑模型与前 500 图，作者明确它不重新运行编辑程序。[P3,P3-code]

## 二、补齐的 WeightLoop 原软件复现

本次只执行两个作者命令的等价 PYTHONPATH 形式，无 pip 升级、无源代码改写、无新 LLM 调用。NumPy 2.3.5、SciPy 1.17.0 满足作者依赖；BLAS 单线程。17 个原文件共 62,820 字节在执行前后均与固定 Git blob 一致。

| 检查 | 实际结果 |
|---|---|
| 原 unittest | 18 通过，0 跳过，0 失败 |
| 官方 CPU 示例 | 75 条反馈、3 折选择、150 条 query；选中 output_lambda0.1_radius1.0 |
| 写入与重载 | 改变 128 个输出权重；作者原 np.array_equal 断言通过，最大重载误差 0 |
| 示例 query MSE | 0.00464080644959493 → 0.001958806046622593 |
| 资源 | 两命令总 wall 1.3199 秒、子进程 CPU 1.2605 秒；冻结上限 75 秒 wall / 60 秒 CPU |
| 科学边界 | 作者明确植入可恢复信号的合成示例；没有真实四任务科学拟合，没有 Hepta 新数据 |

原命令输出、原始/更新 NPZ、反馈 NPZ、作者 report、源文件及逐字节 manifest 均已保留。示例中的回归误差改善不能作为 WeightLoop 对真实任务、Hepta 或全部训练算法更优的证据。[H2]

## 三、Hepta 受控实验究竟支持什么

之前的 24 种子 SwiGLU 对照支持“特定冻结门、固定可写向量和二次目标下可直接求解”。其精确闭式解与 256 步 Adam 的 test J 配对差为 +0.001045±0.001254 SE，没有支持闭式解质量胜过 Adam。test 保持约束仍有失败；同预算指各 8 次 validation 检查，不是相同墙钟、完整 BP 或 Agent 总成本。[H1]

真实 fit53 的首轮八臂在同一个冻结 hidden/head 代理目标上比较 exact 与 projected-gradient；它没有训练整个 Hepta 网络或对真实端到端 NDU 做 BP。旧测试上两者的动作/价值一致，应报告“该受控目标下没有质量优势”，不能扩大成所有直接编辑都等于或胜过传统训练。[H3]

随后 charge 删除、safe-set 修复和 2×2 Belief/witness 消融具有更强机制针对性。旧单世界修复在旧 32 测试世界出现退步，因此设计集保持不是泛化证明。2×2 在 33 个已暴露设计世界、13,452 状态中找到一个实际候选：两种 witness 规则给出同一模型，两 law 均为 0 退步状态、304 改善状态；训练部分 Belief 校准略退也保留。该结果支持特定参数族与设计集的可行性，不支持所有新世界、完整 NDU 或线上部署安全。[H3,H4]

本补充不引用正在进行的 Fresh128 数值；其结果须由原预注册报告单列。

## 四、下一步一个具体推导方向

建议研究**带严格曲率余项的 safe-set 联合编译器**：保持 charge 列为零，不先把 Belief 固定死，而在同一 196 维 head 中联合优化 B49 与 Q147。对 sigmoid/tanh 的局部线性项加有证明的二阶外包；安全 witness 只需压住 unsafe 动作，其他安全动作可获胜。

这可以把此前全局 Lipschitz/切线近似带来的过保守，换成有局部信赖域的凸二次内近似。它仍可能不可行，也不是寻找所有安全策略的全局最优解。扩展到 W1 时必须另冻参数族、显式控制 hidden 曲率和 head×hidden 交叉项，不能把扩大后的族继续叫“196 维”。

完整公式、终端对终端的系数 2、浮点系数误差与 DAG 安全范围见配套推导。该方向仅为本次理论产物，经过独立纸面核对，未运行新 solver、Actor 或 seed。[T1]

## 来源与证据

- [P1] [Standard Library v1](https://arxiv.org/html/2612.22773v1)，§3–5；[官方代码固定提交](https://github.com/Exorust/wsp-toolkit/tree/ca2afba7a241038b22952af3921e6131fb4e285f)。
- [P2] [WeightLoop v2](https://arxiv.org/html/2611.07319v2)，§2–3；[官方复现要求](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/docs/REPRODUCIBILITY.md)。
- [P2-code] [static_reference.py](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/programs/static_reference.py)、[functional.py](https://github.com/limengran98/WeightLoop/blob/cbd76b57e6ecfc0be0fda3c797146cb06e82f7be/weightloop/functional.py)。
- [P3] [WeightCode v2](https://arxiv.org/html/2611.25476v2)，§3 与附录 A.1；[P3-code] [官方仓库固定提交](https://github.com/Gen-Verse/WeightCode/tree/297c24db4b63c09a78d3552ac5f90865eaf95c9a)。
- [P4] [Sparks 作者原文](https://rikiyat.github.io/blog/weight-space-programming/)，实验 8 和 Response to Comments；[原始日志固定提交](https://github.com/RikiyaT/lm_understand-logs/tree/4d09ba6d6a7e891dd8063974dfe81b3d78e3494f)。
- [H1] 既有《Weight_Space_Programming_Literature_and_Primitive_Reproduction_20261217_ZH.md》，SHA256 f9e0fb57dc544c69ab6c0e5a706b339f892af98a1ce47283087598e7c42621c1。
- [H2] 本补充 evidence/weightloop 的 EXECUTION_FROZEN、SOURCE_MANIFEST、EXECUTION_RECEIPT 与原始输出；运行 receipt SHA256 8327826ea3dc50eb3bedd1cc8ddda34881df49bebf33c25f20039be75ffdd7a5。
- [H3] 已归档 fit53 首轮八臂与固定第九臂报告；第九臂报告 SHA256 72d8f63eb9e78e5b0eed5e461c222ba2c1303448d03ab46df11d2a9d06b3e064。
- [H4] 《Joint196_Belief_Witness_Factorial_20261217_ZH.md》，SHA256 7da13f120aae7c8bdce4f1be6eba7b15954ff2b377464195cba59f3568ae3ae2，CI commit 254173071bc5d342c3e4db177205869274a27321。
- [T1] 本次配套《Joint_State_Belief_Q_Conservative_Compiler_Direction_20261217_ZH.md》；数学推导，无新增实验结论。
