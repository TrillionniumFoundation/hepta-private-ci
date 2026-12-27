# PRED 的因果目标、延迟反馈与七类细胞接口

## 1. 结论与证据范围

PRED 应保留为七类功能谱系之一。它最急需补齐的是一条可核对的时间链：在截止时刻以前取得输入并冻结预测，在约定的未来时刻取得独立结果，将结果与原预测关联，再产生评价和学习信号。“两个数相减”本身不能替代这条时间链。

本文固定产品源码为 47067a56e3dfdb2196e694e8fbbd7bf5037cd43c。相关源码完整副本、逐文件 SHA256 与 Git blob identity 随本目录存档。这是源码审计、数学推导和待实现契约；没有调用生产 Sparse、Reader、HIA 或执行端点，没有读取新的评估数据。设计中的接口不计入产品完成度。

本轮源码事实：

- 原 Reader profile 的 prediction 通道明确固定为零；行为具有版本域和源码 identity，不能原地改义。
- Sparse 的 prediction 差值确实流入置信度、OOD 和弃权；它不直接进入当前 Sparse 的数值状态更新。
- 当前 hard top-k 不能直接套用统一收缩定理，详见同目录稳定性推导。

需要的架构扩展是因果预测记录、独立目标所有者与延迟关联器；保留原状态、参数、执行及提交所有者。没有必要因此推翻已经验证的 Reader、CJ04/CJ05、MEM 或 HIA ABI。

## 2. 当前实现的精确调用链

下列路径均指固定 commit，而非默认分支搜索摘要。

| 层次 | 当前实际行为 | 含义 |
|---|---|---|
| cell_sequence_reader_v1.rs | readout 域为 scalar-axis-zero-prediction.v1；把一个真实 Reader score 投到指定坐标；底层 prediction 必须为零 | 已有真实序列计算，没有未来目标 head |
| sequence_reader_provider_v1.rs | 不可变 feature sequence 与冻结 head 调用 evaluate_sequence_heads_v3；输出单 score 和零 prediction | 参数、输入、执行和输出来源可核对 |
| sparse.rs | 两向量都进入输入 identity；数值状态使用 drive、旧状态、阈值和抑制；残差是坐标绝对差最大值 | 有同次残差，未赋予它预测先于结果的事件关系 |
| runtime_types.rs::calibrate | 残差映射到 confidence/OOD，并合并稀疏度、投影次数和有效期 | 残差确实影响弃权 |
| cell.rs::decide_cell | 未弃权且资源允许时才选择合法最大正激活 | 影响选择不等于预测质量已验证 |

设同次调用向量为 \(d,p\)，实现使用
\[
e=\max_i|d_i-p_i|,\quad
c=10^6-\min(10^6,\lfloor10^6e/z\rfloor),\quad
o=\min(10^6,\lfloor10^6e/r\rfloor).
\]
\(z,r\) 来自 profile。仅在代数上令 \(p=d\)，这个残差项就给出 \(e=0,c=10^6,o=0\)，不论外部未来结果如何。其他稀疏度、投影、时效、资源条件仍存在；没有改变产品配置或声称获得权限。它说明外部预测评价对象必须独立于被评价的预测。

当前 profile 已声明零预测，因此这不是其原契约的违反。缺口是未来 PRED 路线所需要的新语义，不能靠字段名称补齐。

## 3. 近期神经科学的架构含义

Wang 等的 Nature Communications 2026 多模态循环模型及动物记录分析发现，表征与预测误差可分布式混合编码，而非全部固定到互斥专用细胞类。工程上可把七类作为可组合功能契约，不必成为七种互斥处理器。来源：<https://doi.org/10.1038/s41467-026-70347-w>。

Baumgarten 等的 Nature Communications 2026 人类颅内记录研究区分了事前预测与事后误差，并未发现两者严格分离于固定脑区或频段。工程启发是保留时间和信息来源的区分，同时允许同一数值 cell 承载多个读出。来源：<https://doi.org/10.1038/s41467-026-75359-0>。

以上是工程推论，不是论文对 Hepta 或七类数量的验证。生物证据不证明七类最优、无需梯度、能够 RSI 或优于现有 agent。本文不增加第八个“误差细胞”服务；误差可作为 PRED、VERIFY、LEARN 之间的带类型记录。

## 4. 三种目标分别命名

**同时刻跨模态重建：** 用当时可见的 \(x_t\) 估计另一模态 \(y_t\)。只要 \(y_t\) 不在预测输入内，便有有意义的重建误差。horizon=0 的成功不是时间向前世界模型完成。

**时间向前预测：** 使用截止时刻 \(\tau\) 以前的信息产生 \(\hat y_{\tau+h}\)，\(h>0\)。输入序号、采样时间和允许的信息集合必须冻结。后来的 \(y_{\tau+h}\) 只能进入评价/学习，不能回填原预测输入。

**条件于行动的预测：** 估计明确行动或政策条件下的未来结果。记录行动提案、实际获准行动和实际执行结果；三者不同便不能混为相同干预。观察相关性不自动提供反事实因果识别。

原 UCI HAR 同窗口分类方案继续按原预注册执行；重命名 classification score 不会产生时间向前或干预预测。

## 5. FrozenForecastV1

记录从原执行链的实际输出创建，初始权限保持 DENY_ALL，绑定：

- 原 agent、run、principal、cell lineage 和参数 generation；
- 原输入 identity、source frontier、实际观察时间及截止序号；
- transform、encoder、head、readout profile 和目标 schema；
- horizon 类型、数值、单位、采样容差及缺失规则；
- 原预测值、数值格式、执行 receipt 和资源成本；
- 原单调时钟/墙钟用途和可比较边界。

horizon 不能是无单位整数。最小 profile 分开定义“未来第 k 个有效事件”和“经过 h 微秒”，禁止互换。采样语义和执行期限分别使用适合的时钟；跨启动恢复不能伪造连续性。恢复可以重读已提交结果；unknown 执行不能用新请求 identity 悄悄替代。

## 6. IndependentTargetV1

独立目标所有者接收真实观测，核对 schema、单位、来源、时间窗及缺失状态，不能从 forecast 数值复制“真值”。保留原 observation identity 和来源引用。转换只使用事前固定的 target transform，并记版本与成本。

评价端不允许用参与候选选择的模型自身输出作外部真值。蒸馏或自监督目标另设 profile，不报告为独立外部任务成功。

缺失、延迟过界、来源不一致、顺序有歧义分别记录。缺失是 censored，不是误差0，也不是自动成功或失败；预先定义覆盖率和缺失处理。迟到结果可成为历史观测，不能延长已到期执行许可。

## 7. ForecastOutcomeJoinV1

关联器复用 durable owner、追加日志及独立 witness 的模式。它管理记录关联，不接管参数写入、推理执行、行动授权或全局 NDU。

\[
\text{Frozen}\to\{\text{Observed},\text{Censored},\text{Conflicted}\}.
\]

Observed 保存原 forecast、原 target 和残差。相同 pair 的重复请求返回原提交结果，新增模型执行数为零。不同目标按事前 schema 判断是合法多维组成还是冲突，不能后写覆盖前写。

- 预测只使用 cutoff 内信息；target 满足事前 horizon 和容差。
- 原参数已不再 CURRENT，仍可评价它过去的表现。
- 评价历史不能给旧参数新的执行权或晋升权。
- 当前参数能否学习该记录，由原参数所有者和学习 profile 判断。
- 跨 owner 复合流程需要持久工作流，不能把数次单独成功叫作原子事务。

## 8. 新校准 profile

分别定义内部一致性残差、已成熟未来预测残差、独立校准统计、未获结果时的事前不确定性。它们可共同影响 CTRL/VERIFY，但不能混为无类型的 confidence。

当前线性变换可作为声明的启发式分数；固定数据、分箱规则、样本单位和方法的实际观测才支持经验校准率解释。校准版本绑定目标 schema、horizon、transform、head lineage 和数据分割。目标、频率或参数族改变，不能未经适用性检查沿用旧 profile。最终评价数据不用于反复调整阈值。

## 9. 延迟学习：历史误差与当前梯度分别记录

固定映射产生 \(\phi_t\)，事前参数为 \(\theta_t\)，未来结果为 \(y_t\)。历史质量必须使用实际冻结的 \(\hat y_t=\theta_t^\top\phi_t\)。

结果到达时若当前参数为 \(\theta_s\)，且特征映射未变，可用保存的同一 \(\phi_t\) 重算当前训练梯度：
\[
g_t(\theta_s)=(\theta_s^\top\phi_t-y_t)\phi_t+
\lambda(\theta_s-\theta_{\rm parent}).
\]
这无需把未来结果送进原编码器，也不能把 \(\theta_s^\top\phi_t\) 冒充事前预测。固定线性读出下，重算比传播旧梯度更直接；实际成本仍须测量。

若 encoder、Q/K 映射或 target transform 改变，旧 \(\phi_t\) 不自动代表新特征或导数。应保持原映射 lineage、采用有证明的兼容转换，或按事前规则重放原输入。“保存了 eligibility”不等于任意网络修改后的精确梯度。

## 10. 必须使用旧梯度时的漂移界

固定同一记录、特征和正则化锚点，令
\[
F_t(\theta)=\tfrac12(\theta^\top\phi_t-y_t)^2+
\tfrac\lambda2\|\theta-\theta_{\rm parent}\|^2,\qquad
L_t=\|\phi_t\|^2+\lambda.
\]
梯度差为 \((\phi_t\phi_t^\top+\lambda I)(\theta_s-\theta_t)\)，故
\[
\|g_t(\theta_s)-g_t(\theta_t)\|
\le L_t\|\theta_s-\theta_t\|
\le L_t\sum_{j=t}^{s-1}\|\theta_{j+1}-\theta_j\|.
\]
这是同一固定目标的结论，不是在线总体回报下降定理。

若 Q24 旧梯度误差不超过 \(\epsilon_q\)，当前格点通过最近点投影得到
\(\theta_s+d=P_{K\cap\Delta\mathbb Z^p}(\theta_s-\eta\widehat g_t)\)，且原点
\(\theta_s\in K\cap\Delta\mathbb Z^p\)，比较投影点与原点的距离得到
\(\widehat g_t^\top d\le-\|d\|^2/(2\eta)\)。平滑性给出
\[
F_t(\theta_s+d)-F_t(\theta_s)\le
-\left(\frac1{2\eta}-\frac{L_t}2\right)\|d\|^2+
\left(\epsilon_q+L_t\|\theta_s-\theta_t\|\right)\|d\|.
\]

因此需要 \(\eta<1/L_t\) 才使本界二次系数为正。\(d=0\) 不是严格改进；
量化、漂移或目标切换都可能使下降条件失效。量化目标测量还须计入误差界。
若正则化 parent 更换，梯度差另加
\(\lambda\|\theta_{{\rm parent},s}-\theta_{{\rm parent},t}\|\)。

已冻结 A1 的 \(L\le1057/1024,\eta=1/2\) 给出系数至少 \(991/2048\)。
延迟漂移项必须额外加入，不能直接复用无延迟结论；A1 原算子及资格样本数不因本文改变。

## 11. HIA 下一片实现顺序

1. 纯数值有界残差：输入冻结 forecast、独立 target 及确认的关联，输出 signed/unsigned residual、loss和资源计数。目标所有权、CURRENT、提交、授权继续由 host 管理。
2. 有限 eligibility 缓冲：容量、字节数、过期和逐出规则固定；逐出产生 censored/expired，不制造误差0。HIA 不隐式 I/O 或扩容。
3. 固定特征下重算当前线性读出梯度，经实际 proposal、验证、CURRENT、Reader 消费及回滚。历史 score 不变；新参数和成本另记。
4. 再研究多 horizon、分布式或行动条件预测，比较同信息/同预算基线、覆盖率、校准、误差和任务回报。

## 12. 资格验证计划

当前执行数为零。未来逐项验证：forecast先冻结、错误horizon拒绝、来源/transform不符拒绝、缺失记censored、相同join重放0新forward、历史旧head评分不重获执行权、历史误差与当前训练梯度分离、Q24边界与失败零写、真实CURRENT→Reader→forecast→target→join→proposal→CURRENT链，以及全部失败/等待/迁移成本。

## 13. 七类功能接口

| 谱系 | 本片职责 | 不自动推得的能力 |
|---|---|---|
| PERC | cutoff内输入、固定特征、模态身份 | encoder已端到端学成 |
| MEM | 原预测、eligibility、目标引用 | 日志完整等于检索质量高 |
| PRED | 明确horizon的事前值/分布 | 同次残差等于未来预测 |
| CTRL | 按效用、成本、不确定性选行动 | 局部loss下降等于全局NDU提升 |
| VERIFY | 来源、时间、关联、数值界和评价 | 检查通过等于事实正确 |
| ACT | 获准行动和实际结果identity | proposal等于已执行 |
| LEARN | 参数修改、验证、应用和回滚 | 改权重等于改进改进算法 |

同一cell可承载多个读出profile；调度、kernel、权重可共享。角色数是架构假设。完成最小因果链后，比较通用同质cell、固定七类、连续profile、有界分化的同预算结果。

## 14. RSI判定

RSI要求改进程序 \(I\) 被改为 \(I'\)，在未参与选择的未来任务上，计入全部探索、验证、回滚和资源成本，显示持续的改进能力。head更新、分裂安装和局部梯度正确性解决必要问题，不单独证明这个递归命题。本文新增设计尚无实际链和任务对照，不计入产品完成度。
