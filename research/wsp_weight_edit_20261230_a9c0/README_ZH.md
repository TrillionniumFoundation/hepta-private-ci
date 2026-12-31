# Hepta：实际权重、Weight-Space Programming 与 HIA 原生规划

任务日期：2026-12-30。设备观察时间采用 America/New_York。本文区分本轮新执行、旧结果回放和尚未闭合的生产条件。

## 一、当前得到的结论

已形成两个有实际工件支持的结果。第一，Pocket4 当前可核验的 PRICE 头在既定小幅末层预算内，解析编辑、置乱标签编辑和强梯度基线都没有改善预测类别；没有采纳任何候选。第二，HCSN 固定解析特征上的目标改进有效：一次间隔投影后的解析 ridge 达到 92.25%，进一步的解析交替优化达到 96.37%，并完成真实 HIA 写入。另已完成一次真实 161×10 HIA 求解、完整工件重载及 4993 行模型回放。

这些结果支持继续开发结构化权重程序。它们没有证明 Pocket4 交易收益改善，也没有把生产数据、模块语义、owner 或全流程激活条件全部闭合。

## 二、Pocket4 实际训练与权重

2026-12-30 23:51:28 的 Controller 快照为 COMPLETED=114、FAILED=2、RUNNING=0、ADMITTED=0，状态是 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`。守护进程存在，但当时没有训练 worker 在运行。可用内存 5,062,709,248 B，低于原 8 GiB 门槛；source readiness 为 24/24 `INPUT_UNAVAILABLE`。

每个原训练 job 从配置的 parent 重启 AdamW。114 个完成任务不能解释成 114 次连续累积改进。PRICE 使用 32 个历史独立行、4 epoch、64 optimizer step；ACT 辅助任务另外使用 40 行、80 step。原候选没有使用 PnL reward。

| 工件 | 实际结构 | SHA256 |
|---|---|---|
| Base | 170 tensor；321,908,995 个 F16 参数及 3 个 F32 buffer 元素 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| Parent | 4 个 scorer F32 tensor，2313 参数 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| Current 参照 | 6 个 F32 tensor，2379 参数，含 ACT 因子 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |

PRICE 是 LayerNorm(768) → 768×768 RowLoRA → exact GELU → 共享 scalar RowLoRA，而不是七个相互独立的类别输出头。ACT 两输出为 ACT/ESCALATE。模型没有已经核实的 First-Passage/Reset、Call/Put、Belief、Continuation Q、财富 NDU 参数地址映射。

本轮保留了原 `Linear(Linear(x,A),B)` F32 运算顺序。固定末层非零 scalar B 后，A 可表达全部 768 个有效行方向，rank 1 本身没有把方向限制成一维。真正限制是前层冻结和小幅范数预算。最后一层的共享 scalar bias 对七选项 softmax 相消，不能直接套用普通多类别头的逐类别 bias 修复。

原始观察和旧结果出处见 [Pocket4 checkpoint 审计](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/docs/research/wsp_checkpoint_20261221_a467/AUDIT_ZH.md) 及本轮 `pocket_frozen_head/audit/` 的带时间源核查。

## 三、Pocket4 的严格对照结果

新的 36 个候选包括八个家族各四个候选及四个无约束诊断。八个家族为直接 ridge、保留正确行的加权 ridge、置乱标签 ridge、同范数随机方向、CE/NDU Adam、CE/NDU PGD。全部使用前 16 行拟合、接续 8 行选择；8 个已选候选随后重放全 32 行。全部数据早已曝光，最后 8 行仅是回顾分区。

有效支持统一为 768 维，层相对预算 0.005、保守全局预算 0.0025；实际工件落盘后复核。每个梯度候选 128 步。PGD 带回溯，避免只用较弱 Adam 作为对照。它们比较的是冻结头部算法，不等于重新运行生产 AdamW 因子训练，也没有匹配各家族实际墙钟成本。

| 本轮 32 行对象 | 正确数 | CE | Brier | logscore NDU |
|---|---:|---:|---:|---:|
| Parent | 1/32 | 2.35270601 | 0.98367883 | -2.47140759 |
| Current 原训练产物 | 1/32 | 2.35042947 | 0.98297896 | -2.46899170 |
| Direct ridge | 1/32 | 2.33948560 | 0.97964300 | -2.45737472 |
| 置乱标签 ridge | 1/32 | 2.33948487 | 0.97963959 | -2.45737442 |
| CE-Adam | 1/32 | 2.34921630 | 0.98262691 | -2.46770134 |
| CE-PGD | 1/32 | 2.33948447 | 0.97964045 | -2.45737387 |
| NDU-PGD | 1/32 | 2.33948444 | 0.97964070 | -2.45737380 |

八个候选的 argmax 变化均为零。真实标签与置乱标签的编辑方向余弦为 0.9997383，direct 与 CE-PGD 为 0.9998665。概率损失下降几乎可以由置乱标签重现，不能据此宣称模型学到了正确的金融状态关系。

相同工件在另一次新执行的 226 行历史缓存回放中，parent、current 和八个候选全部为 10/226，argmax 仍未变化。直接编辑 CE 为 2.5222956341，置乱标签为 2.5222965551，相差约 9.21e-7。该 226 行曾是旧研究冻结的未来池，如今已经曝光；本轮仍是回顾验证。

本轮核对了完整 base/common/LayerNorm 身份链，并从缓存 h1 重算 parent 隐状态。不能把 current 的 h3 当成 parent 的 h3：两者原缓存最大差约 0.02821。父/current 基线回放误差分别约 9.54e-6/9.30e-6，低于预定 2e-5 容差。ACT 的真实 base 矩阵在恢复包中缺失，本轮 226 未执行 ACT 前向。

既有 480 行研究曾对 14 个不同工件得到完全相同的 28/480；旧 226 行研究对 14 工件加 base/parent 都为 10/226。它们是旧证据，未重复计为新方法成果，见 [原冻结未来评价](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/docs/research/wsp_checkpoint_20261221_a467/FUTURE_EVALUATION_ZH.md)。

在固定真实 hidden state 和当前半径的实数仿射模型中，31 个原错误均违反翻转 margin 的必要条件；最小必要范数约为半径的 44.5 倍。这个界不覆盖完整 F32 舍入、前层或 encoder 改动。实际 hidden state 的跨行残差比例为 0.55474，也不支持“encoder 完全没有状态信息”的结论。

第一层单独更新、末层单独更新、完整 current、去掉 LoRA 的预训练头都保持相同预测类别。无约束解析解虽然在拟合段达到 9/16，但后两段均为 0/8，末层相对改变量约 147.61，未物化或采纳。另列出的 TRAIN 类先验只是事后 sanity baseline，不在同支持集/预算内。

## 四、HCSN：先修正目标，再改进求解过程

这里使用的是仓库真实的 13 tensor HCSN/Pen 工件、430 个确定性模板、160 维解析特征和 161×10 独立读出增量。它是分类研究模型，不是 Pocket4 的 Laya，也不是已完成训练的通用 foundation model。原 TRAIN1000/VAL495 划分、特征、标准化和四档 lambda 都保持。

旧 Direct 已把原线性方程解到约 1.90e-17 的缩放后向误差，但测试质量明显不及 CE。进一步把同一个旧方程解得更精确，不能消除目标本身的失配。原目标要求同类样本接近同一套固定平滑 logits；它可能要求一个小型仿射增量抵消父模型原有的非线性分数结构。

R1 将每行父分数 s 投影到最近的目标集合 t_y-t_j≥log81。这个间隔足以使理想目标的真类概率至少为 0.9，同时保留未违反间隔的分数。投影通过排序活动集解析求解，全部 1000 行都核验 KKT；257 行无需改变目标。再用原 ridge 支持拟合 t-s，未增加 confidence 网格。

R2 则固定 128 步交替更新目标与参数。它优化

\[
f(\Theta)=\frac{1}{2n}\operatorname{dist}_F^2(S_0+X\Theta,C)
 +\frac\lambda2\|\Theta\|_F^2,
\quad C=\{T:T_{iy_i}-T_{ij}\ge\log81\}.
\]

每一步先解析求 T=P_C(S0+XTheta)，再复用 Cholesky 求解

\[
\Theta_{k+1}=A^{-1}X^T(T-S_0)/n,
\qquad A=X^TX/n+\lambda I.
\]

该过程无需自动微分或 encoder 反向传播，但必须准确归类：它也是 Theta-A^-1∇f(Theta) 的固定度量梯度映射，属于迭代参数优化。不能把显式梯度调用为零包装成数学上与梯度法无关，也不能把它计作一次直接编辑。

| 方法 | TRAIN /1000 | VAL /495 | 历史 /3498 | 历史准确率 | 历史 CE | 历史 logscore NDU |
|---|---:|---:|---:|---:|---:|---:|
| Parent | 819 | 407 | 2909 | 83.1618% | 0.563202 | -0.739325 |
| 原固定目标 Direct | 899 | 432 | 2987 | 85.3917% | 0.573266 | -0.699510 |
| 一次间隔投影 R1 | 947 | 460 | 3227 | 92.2527% | 0.282580 | -0.425815 |
| 类均衡间隔投影 R1 | 948 | 460 | 3228 | 92.2813% | 0.283126 | -0.426379 |
| 解析交替优化 R2 | 1000 | 486 | 3371 | 96.3694% | 0.129136 | -0.264923 |
| 原 CE 基线 | 998 | 488 | 3353 | 95.8548% | 0.168744 | -0.316133 |
| 原 NDU 基线 | 998 | 488 | 3354 | 95.8834% | 0.167560 | -0.313733 |

R2 相对 CE 在历史池多 18 个正确样本，同时 VAL 正确数少 2 个。它修复了 CE 的 57 个错误，也引入 39 个回归。所有方法的历史测试早已曝光，未提供跨种子、跨任务或新独立样本的稳定优势。旧 CE/NDU 是冻结工件重放，本轮没有重新训练它们。

R1 两个家族各四次拟合，生成8个完整工件，合计80次真实HIA块复制调用。R2 四个候选各128步，共512次解析块更新，生成4个完整工件、执行40次HIA块复制调用；其主要训练稠密乘加计费1,975,645,007，原CE/NDU每族为1,661,520,000。二者遵守同一20亿上限，实际成本不相同。R2 fit wall 10.7944秒，历史回放0.3061秒，未使用新encoder/GPU。

固定特征下该投影距离加 ridge 目标严格凸，精确更新在 A 范数下的收缩上界为 sigma_max(X/sqrt(n))²/(sigma_max²+lambda)。这说明唯一极小点和迭代收敛性，不说明固定 128 步已经精确最优。选中参数的最后 stationarity 范数仍为 0.04529，普通 F64 强凸 gap 估计为 4.20；这个宽界完整保留，没有用分类结果掩盖求解残差。

## 五、HIA 原生规划：实际阻塞和闭合过程

新的F32/F64 HIA内核负责检查view、预期旧字、范围和有限浮点值，再按最多64 KiB的loan分块写入；host包装器检查完整owner和canary。F32 host发布器限制整工件为16 MiB，当前验证对象是小型adapter；不能据分块成功宣称任意大LLM文件均已支持。

完整 HCSN 规划还使用原 packed Q28 161×10 求解内核。它有六个 loan，字节数分别为 65536、38792、12880、65536、51672、12880；没有把旧的小维度接口当成完整求解。

| 阶段 | 实际观察 | 计数与处理 |
|---|---|---|
| 首次真实输入 | 孤立小对角的 Q28 pivot=32768，低于65536 | 1次真实调用返回拒绝，输出保持；不改门槛 |
| R2 对角合同均衡 | 原小对角通过，index22的 pivot=59776 | 整数参考拒绝；0次native |
| R3 输入域核查 | A_scale=1会使151个输入超过±Q | 0参考、0native；不能把中间8Q误当输入域 |
| R4 固定细网格缩放 | A_scale=ceil(2^12 max|DAD|)/2^12=1.00048828125 | 完整参考通过后，1次真实native求解通过 |

R2 的阻塞还定位到实际表示关系 f22=0.75(f20-f0)，即第二时刻横向速度由两个位置决定。在原标准化 TRAIN 上，残差最大约4.44e-16。这个线性冗余解释了小 Schur pivot，不等于它在分类任务中就是错误特征。

R4 保留同一 lambda、变量顺序和全部内核门槛。DAD 的正则项严格是 lambda D²，输出按 Theta=D z_native·8/A_scale 恢复，没有把非正交变换后的正则重新写成 lambda I。缩放只依赖正常矩阵/RHS，未把已知解喂入一个虚假的 identity 问题。

完整参考的最小 pivot 为111509、最大受限操作数1479937978、1610项最大整数残差18，分别满足原65536、8Q和512门槛。实际调用返回ABI=0、Core=1，六个完整owner与独立整数参考逐字一致。

原坐标最大参数差0.001232335，低于冻结门槛0.006212227；缩放stationarity约1.842e-9。随后10次HIA复制生成全13 tensor工件，其他11 tensor逐位保持。开发1495行与历史3498行，共4993行，预测与冻结FP64参照零分歧；历史仍为3227/3498。

原生planner wall 0.3965秒；包含复制、保存、重载及四次完整forward的阶段wall为5.2208秒。独立逐pivot参考另花35.7592秒，其验证成本单列，不能隐去后宣称普遍训练加速。此成功针对R1固定目标；R2的128步交替规划仍是Python/SciPy，不能因其最终权重经HIA写入而称全循环已原生化。

## 六、最新 WSP 文献与实际复现

| 一手来源 | 对本项目有用的内容 | 本轮实际覆盖 |
|---|---|---|
| [Sparks of Weight-Space Programming，2026-11-02](https://rikiyat.github.io/blog/weight-space-programming/) | 根据结构、权重和工具反馈构造修改；作者报告对Qwen3.5-0.8B约0.016%权重的修改改善推理循环 | 阅读方法；未重现该大型语言模型实验 |
| [WeightLoop](https://github.com/limengran98/WeightLoop) | 编辑计划、执行、评价和反馈循环；同反馈、同支持的优化器比较 | 官方实现和有限例子审阅，未运行完整科学任务套件 |
| [WeightCode](https://arxiv.org/abs/2611.25476) | 可执行权重程序及结构映射的迁移 | 方法分析，未复制完整大模型基准 |
| [FWSP v4](https://arxiv.org/html/2611.34612v4) | 固定表示、前向统计、解析读出和保持约束 | 在真实缓存执行相关解析对照，不冒称完整复现未取得的官方代码 |
| [From Diagnosis to Repair，2026-12-09](https://arxiv.org/html/2612.14947v1) | 147次接受修复中146次集中在输出层；禁用bias编辑后定向微调与WSP平均收益接近 | 指导共享bias核查、置乱控制与强梯度基线；未复现全文所有模型 |
| [Weight-Space Programming as Compilation，2026-12-29](https://arxiv.org/abs/2612.46094)，[官方代码](https://github.com/ahmedehabb/wsp-compiler) | 确定性程序到权重的编译、拼接和裁剪 | 固定官方commit的有限复现、反例与修复，保留失败 |
| [REA](https://github.com/morluto/rea) | 结构化检查及可复查工具流程 | 工具组织参考，不将其当作已证明最优的权重算法 |

这些近期资料包括预印本和作者报告。作者的大模型数字与本轮实测分开。GPT适合根据结构、统计和干预结果提出权重程序；任意网络的浮点数并不保证唯一的语义解释或最优修复。

最新compiler复现发现两项实际错误：正容差裁剪会把hidden bias=5e-10、后续增益1e9形成的0.5输出删成0；非ReLU架构按ReLU裁剪也会改变输出。补丁限定受支持结构，并对可剪除上界使用精确非正条件。原版/修正版选定官方测试各5项通过，另有7项bias边界回归。

严格 `>` 与 `>=` 被降低为相同权重的边界问题仍保留：x=0.5时出现相同[5,5] logits，不能视为精确First-Passage/Reset实现。普通float64区间传播也不是向外舍入的全域证明。

受控拼接区分了空闲和活跃槽位：空闲槽通过64个布尔角点、512个随机裁剪点、512个非触发点、128个触发点的有限验证；活跃槽最小范数修改在512个非触发点改变7个动作。原工件到最终工件实际变更318/843，不能只数末次插入的20/843。原demo中的“PPO-like”是随机初始化模型，未冒称真实PPO checkpoint。

## 七、六类模块的权重级修复接口

仓库已有真实有限历史控制接口，不能说Continuation/NDU规划器不存在。固定审计提交31182cf7edf346edc69e7d24a798c2e5f8afc2a5的 `solve_research_moment_history_controlled_v1` 保留完整动作/观察历史，限制为两层决策加终端、最多145节点/68动作/144结果。原归档130项测试通过，其中7项新增历史测试；本轮读取原证据，没有将其计作新测试。

它尚未把实际HCSN、encoder、decoder、自然观察分布、执行费用和当前checkpoint接成一个系统，见[原生历史适配器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31182cf7edf346edc69e7d24a798c2e5f8afc2a5/research/ndu_portfolio_continuation_20261229/native_moment_history_adapter_v1/README.md)。

| 模块 | 有证据的状态 | 接入修复需要的具体契约 |
|---|---|---|
| 状态表示 | 真缓存已核验；HCSN有位置/速度线性冗余；Pocket4末层半径不足 | 固定观测、历史、时钟、normalizer和参数坐标；以可观察干预检验状态区分能力 |
| First-Passage/Reset | 本次Pen工件含erfc类首次到达代理和连续补充式reset代理，未实现离散首达事件reset；未证明交易工件对应完整事件系统 | 障碍、首次到达、离散观测与连续路径、重置状态、时间单位及边界用例 |
| Call/Put双通道 | 本次Pen工件的正反驱动及Pocket4的ACT/ESCALATE不能直接等同金融Call/Put | 固定通道状态、支付和符号含义；测试各自敏感度与联合决策 |
| Belief | 尚无当前工件可追踪的贝叶斯后验参数地址 | 观察似然、先验、归一化和历史更新；相同当前观测下保留不同历史belief |
| Continuation Q | 有限完整历史求解器存在，尚未连接实际模型 | 绑定动作条件转移、终值、费用、后续观察与网络输出 |
| NDU价值控制 | 本轮优化或评价的是logscore风险调整统计 | 区分预测分数与财富效用；使用一致的轨迹、费用、终值和信息结构 |

若两个历史在当前表示中完全相同，但应选择不同动作，同一确定性readout不能仅凭权重修改同时输出两种答案。应补充可观察历史或belief。允许改变encoder后，还要重查特征与标签联合统计，不能自动沿用旧缓存。

仓内[特征统计传输方法](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/31182cf7edf346edc69e7d24a798c2e5f8afc2a5/tools/parameter_field/FEATURE_TRANSPORT.md)已经处理严格线性关系H_new=HT及残差保留。GELU、Reset或其他非线性变化一般还需要H^TU、U^TU、U^TD等新交叉统计；低秩权重改动不保证低秩激活变化。

## 八、NDU 推导的范围

本轮概率统计为F(u)=mu-beta sqrt(epsilon+Var_p(u))，u是标签log-probability。固定p_i>0、sum(p_i)=1、epsilon>0、beta≥0时F凹，全域坐标单调的充要条件为

\[
0\le\beta\le\min_i\sqrt{p_i/(1-p_i)}.
\]

均匀16行时上界1/sqrt(15)，本轮beta=0.1满足条件。因此固定仿射读出下，NDU与凹log-probability组合为凹函数；加正ridge后的负目标严格凸。同一beta用在1000或3498行不满足这个全域条件，不能机械推广16行证明。

真实金融NDU还需要策略财富、实际费用、滑点、库存约束和终端支付。静态风险调整与逐时递归准则必须明确，不能给分类logscore改名。解析算子正确说明指定输入/输出的数学关系正确；状态、费用、目标和动作契约仍决定端到端结果。

## 九、生产数据源与独立未来评价

原生产source的故障链已定位：collector没有得到QUOTE，工具socket连接失败；gateway等待Execution readiness超时；Execution以 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID` 退出并自动重试。最后已核实的authoritative quote仍是2026-11-03 23:59:12.990。

当前baseline、restart checkpoint、配置、OMS journal以及部署二进制的内容身份与12月25日完整E5审计相同。原accepted submission缺少符合合同的完整execution或严格零成交取消终态。逐文件一致支持沿用该确定性诊断，但不等于跨文件原子快照或每次daemon invocation环境均已证明。原六分支诊断修复已存在，本轮未重复计作新修复，见[既有诊断](https://github.com/TrillionniumFoundation/heptatrader/blob/51bb798efd594d556bd13e6ba0c64b165986656a/research/pocket4_catchup_telemetry_20261225/pocket4_current_diagnosis/DIAGNOSIS.zh.md)。

本轮还冻结了八候选的新只读WATCH评价协议，限定PAPER/watch-only/trade-disabled、40分钟上限。后续回执记载2026-12-31 00:44:02 America/New_York，原prepare在读取缺失的SDK owner资格结果时停止；预期原件SHA为 `6e29b76284ea99e29473fb844d2b9fa4c943e557d04e89ad290ecc6b540daecc`。该任务目录有界检查的47份owner JSON均不匹配。

00:50:13的精确路径复核确认新scope的配置、状态、runtime、native prefix和runner均未创建。新broker连接、报价、未来目标、订单、取消请求均为0；这个计数只描述本任务。原错误路径诊断及更正均保留。没有通过改expected SHA、伪造资格、删ledger或跳过E5启动采集。单任务目录未命中不等于全系统原件不存在，进一步恢复查询单独记录。

HeptaRuntime当前可发现的七个物理host中没有直接可调用的Colab/Kaggle入口。这不说明用户没有云账户。本轮适合复用已取得的缓存，在单CPU线程完成小型读出、线性代数及HIA验证；没有新encoder/GPU训练。

## 十、原生子系统的完成范围

| 环节 | 已执行的内容 | 当前边界 |
|---|---|---|
| 检查 | 真实模型目录、张量、运行时路径、缓存和内容身份 | 未把所有命名数学模块映射到当前实际权重 |
| 规划 | Pocket固定头的解析/梯度对照；HCSN目标改进；161×10 HIA真实求解 | 完整交替循环仍使用Python/SciPy；原生数值域只验证了声明目标 |
| 编辑 | F32/F64旧字检查、分块复制、完整adapter/NPZ物化 | F32发布器整工件16MiB上限；生产大模型路径未覆盖 |
| 验证 | 完整模型重载、未改张量逐位检查、真实前向、置乱/随机/强梯度对照 | 现有研究池均已曝光；未测真实财富收益 |
| 失败恢复 | 8次离线父输出精确恢复；异常/空选择回归；发布不确定性留存 | 不含进程崩溃安全的生产owner/CAS、在途执行及在线权重切换 |

F32发布器修复了三项真实缺陷：错误F64实例可能把非有限F32写入；发布后异常缺少恢复记录；旧实现先读全文件才检查大小。修复后先做有界读取、固定F32 wrapper/ABI/ELF绑定、独立有限值检查，并保留intent、pending和发布状态不确定的恢复记录。

独立portable R2包含14项检查、12次真实原生调用，全部通过；其中两次专门复现旧实现错误，不能计成新实现成功。调用方又修复了输入pins换源、候选异常后selector滞留及合法None选择失败。8个真实Pocket候选的9次native调用与使用替身的控制流故障注入分别计数。

现有native REA/MCP模型检查、有限patch/restore能力可以作为组织基础；本轮扩展实际研究内核及全工件验证。已验证的是可运行研究子系统，不是已经安装进全部生产Agent的自主权重更新服务。

## 十一、剩余目标与真实状态

| 目标 | 当前状态 | 下一项能够改变结论的工作 |
|---|---|---|
| 实际checkpoint、训练与缓存身份 | 已核验，并完成实际工件回放 | 新输入或新模型出现时重新绑定内容身份 |
| Pocket4既定小预算读出修复 | 已完成对照，未获得类别改善 | 先恢复新数据与执行状态，再研究有语义约束的表示/前层改动 |
| HCSN解析编辑优于旧固定目标 | 已有实际正结果 | 在未曝光样本、多个种子及其他任务上复现；保留每次回归 |
| HIA完整固定目标规划 | R4真实161×10问题通过 | 将交替目标投影和多轮求解接入原生循环并重新测量数值与成本 |
| 独立未来评价 | 新WATCH尚未启动，新增未来样本为0 | 恢复原owner资格工件并按原门槛验证，然后运行冻结协议 |
| 生产source与E5 | 原始终态证据缺口仍存在 | 恢复可验证execution或满足合同的严格零成交取消终态 |
| 六类数学模块到实际权重 | 当前PRICE/ACT工件未建立完整映射 | 绑定状态、时钟、事件、belief、动作、费用、终值和输出语义 |
| 财富NDU与端到端收益 | 本轮没有真实收益改善证据 | 完整轨迹评价、费用和库存约束、与原基线同期比较 |
| 生产自主编辑与自动回滚 | 离线编辑和受控异常恢复通过 | 真实owner/CAS、进程崩溃恢复、在途执行一致性与在线激活验证 |

这些剩余项具有不同性质。Pocket4小预算无效已经由对照回答；不能把没有提升再包装成“多训练几次”的执行计划。原owner文件和执行终态属于需要真实原件的证据缺口。新独立评价、跨任务稳定性和生产集成属于仍需实际完成的实验与工程工作。

## 十二、交付与证据组织

HeptaRuntime原生内核和发布器已推入main，发布器固定审阅版本为 [aa477e92f51562b90824619d19287f32532156f4](https://github.com/TrillionniumFoundation/hepta-runtime/tree/aa477e92f51562b90824619d19287f32532156f4/research/wsp_native_chunks_20261230_a9c0)。研究源码、聚合结果与本报告位于 [hepta-private-ci研究分支](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/codex/wsp-actual-weights-20261230-a9c0/research/wsp_weight_edit_20261230_a9c0)。保护分支通过正常PR流程接收变更；PR与CI最终状态另附发布回执，不在本文预先宣称通过。

| 相对目录 | 内容 |
|---|---|
| `pocket_frozen_head/` | 实际冻结头、36候选、8个工件、审计、独立审阅和调用方修复 |
| `pocket226_retrospective/` | 226行回顾回放源码、身份核验和完整聚合结果 |
| `pocket_watch/` | 冻结新WATCH协议与原prepare阻塞回执 |
| `hcsn_analytic_projection/` | 一次目标投影方法、实际拟合及工件验证 |
| `hcsn_alternating_projection/` | 交替方法、推导、结果及其梯度映射解释 |
| `hcsn_alternating_projection/review/` | 独立数学、协议与计数审阅 |
| `hcsn_native_planning/r2/`、`r3/`、`r4/` | 原生规划中的真实拒绝、修正和完整成功 |

公开仓库只包含源码、方法、聚合结果及内容身份。实际模型、逐样本特征/标签/输出、设备原始记录保存在私有Library归档；本轮未把它们推入公开GitHub。各归档保留执行协议、输入pins、原始返回、命令收据和文件manifest，失败尝试也保留。

临时执行环境发生过存储重置和离线。已归档的原件通过Library恢复并核验；没有用新运行覆盖旧失败。R4主归档的47个原文件已逐项恢复，包含真实native owner、完整checkpoint与前向结果。额外exact residual audit的完整原JSON在归档前丢失；仅保留源码和明确标为工具输出转录的观察，不能冒称恢复了原始精确分数收据。R4主结论只依赖完整保存的主实验材料。

本报告列出的秒级/分钟级实验是实际执行时间，没有把等待、离线或计划计成20小时研究，也没有宣称全部生产blocker已经闭合。
