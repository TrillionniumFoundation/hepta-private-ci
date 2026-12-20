# Hepta 七类分化细胞、仿生架构与 RSI：源码审计及研究推进

日期：2026-12-20。审计对象：TrillionniumFoundation/hepta-private-ci。

## 核心结论

**Hepta 可以沿现有 DecisionCell 方向建设以细胞为基本计算与学习单位的 agent 系统；当前证据支持工程可行性和若干有限学习机制，不支持已经实现真正 RSI，或已经全面超过现存 agent 范式。** 更有希望的研究目标，是让系统具有持续状态、可归因的局部可塑性、按任务分工的动态组合，以及可验证的“改进器自身改进”。给传统工具调用流程换上细胞名称，不会自动产生这些能力。

**第一版干细胞建议：一个稳定公共契约、两种可训练计算模板、七类责任谱系。** 两种模板分别是共享表征上的无状态 head/adapter，以及拥有私有时间状态的 temporal kernel。精确计算、检索、规则和工具执行服务继续复用现有确定性通路。七类保留 PERC、MEM、PRED、CTRL、VERIFY、ACT、LEARN；类型数量、细胞实例数量和网络参数规模分别决定。现在没有证据说明生物学要求恰好七种，也没有理由为了仿生外观马上扩张到几十种。

**架构需要集中整合计算、学习与产品调用，保留已有 owner、版本、日志和恢复机制。** 原仓库的愿景已经强调 backend-neutral DecisionCell、共享权重与私有状态，以及参数、路由、结构三类不同变化；本次建议是在这条主线上收敛实现。[D1–D3]

从当前源码看，项目的优势集中在版本、记录、数值执行边界与恢复基础。
下一阶段最需要增加的是可用表征、确实改善未来任务的学习器、真实产品调用
以及长期评价。七类职责负责组织这些能力；细胞数量本身不作为进步指标。

**最新实验改变了下一阶段的方法优先级。** 独立校准后的 Coupled8 整体 NLL
为 0.6699，但新任务为 0.6964，仍略差于 uniform 的 0.6931；普通 26 维
replay logistic 分别达到 0.5693 与 0.5940。共同校准后 Independent36 也
优于 Coupled8。因此应先补强普通条件读出、replay 与真实任务评价，再检验
复杂局部可塑性和自动分化的额外收益。实验全部原始结果与负结果均保留。

## 1. 审计覆盖与版本

| 对象 | 固定版本或实际范围 |
|---|---|
| Rust 主线 | `9b849ab60cb26677831b3fcac409317093e9585e` |
| 七细胞研究基线 | `bbc1d3ba26768390803356f3a08dd6136f175581` |
| 运行前冻结的联合学习协议 | `bc3950357477a3af5ec51362eec58513a5a2205b` |
| 原生 HIA 编译器 | Hepta `ef784f65c50bcc3c72ffffbb715caadcf0f96b44` |
| 主线完整目录清单 | 12,636 个 tracked entries；其中 codex-rs 10,416 个；49 个直接 hepta-* crate 目录 |
| 完整 Cargo 清单 | 239 份 Cargo.toml 全部读取/解析；含 237 份 package manifest、233 个不同 package 名；Hepta 命名前缀的 70 份包含应用、扩展、研究和快照，不等于70个产品模块 |
| 深入审读 | 39 份关键源码/执行文档，另读 7 份原始愿景与学习规范；七细胞研究代码及本次新增路径分别追踪实际调用 |

目录清单覆盖整个固定主线；这不等于已经逐行审完全部 12,636 个文件。本轮没有重新执行整个 Rust workspace 或目标主机 Agentd，也没有把旧报告中的运行当作本轮新实验。完整路径、blob 身份、符号检索和精读来源都保存在证据包中。

补充的完整 Cargo 清单确认，49 个直接 Hepta 目录之外还包括 memory/prompt/governance 扩展、浏览器及界面应用。共同 types/contracts 是依赖集中点；因此公共 ABI 的改动应有版本兼容策略。清单与依赖声明不代替构建或真实 caller 核验，完整解析结果另存。

主线确实具有 Cell/Neuron 数值计算、journal/CAS、共享 encoder 接口、worker bridge、plasticity owner 和有限 terminal 学习通路。完整主线树没有 `.hia`、`.hepta` 或 `scripts/hepta_cells/`；七谱系 Python/HIA 研究的成熟度与主线产品成熟度必须分别记录。[D4–D7]

### 最影响判断的主线缺口

1. `AgentdNeuronOwner` 已有实现，但主线 implementation map 与执行 dossier 仍把接入 daemon run lifecycle 列为待完成项；本次检索未找到实际产品构造入口。
2. `CellUpdatePortV1` 提供学习候选接口和预算/状态检查，本次发现的具体 Learner 实现是测试实现；接口存在不能代替七谱系实际训练器。
3. `hepta-cell-population` CLI 是 identity encoder 与无状态 affine heads 的 Q24 reference consumer，逻辑细胞名不自动赋予记忆、时序或学习。
4. `PopulationSparseConfigV2` 有真实数值机制，durable 状态仍沿 V1；需要有版本的迁移与恢复，而不能把 V1 记录按 V2 重解释。
5. HNMF 的 `allReferenceGapsClosed=true` 同时限定 reference 范围，明确 `productionActivationClaimed=false`。文档/reference 闭合不等于整个研究与产品目标闭合。

原始文档整体没有声称七谱系生产学习或 RSI 已完成。两处具体文字已落后于源码：NEURAL 规范仍称五个 Cell API 不是现有导出符号；Cell execution 文档未更新公共类型定义已位于 hepta-types、adapter 负责 re-export/admission 的分工。报告将其列为同步项，避免把接口存在性与产品调用混为一谈。[D1–D4]

## 2. 从 cell 系统到 RSI，需要分别证明什么

建议把目标分成四个可以独立验收的层次。

| 层次 | 实际应发生的变化 | 不能代替它的现象 |
|---|---|---|
| 持续运行 | 同一任务的状态、时间、版本和工具结果可延续、恢复 | 只保存聊天记录或重放脚本 |
| 持续学习 | 新数据改变适当参数，在未来任务上增加净收益并测量旧任务影响 | 更新过权重、训练损失下降 |
| 结构分化 | 在相同信息、参数与总成本约束下，分工/路由/增减单元改善任务表现 | 多建几个 cell 名称或多给参数 |
| 递归改进 | 改进器的变化提高后续改进的质量、成功率或成本效率，并能迁移 | 固定搜索算法多运行几轮、仅被改模型变强 |

记任务系统为 $S$、改进器为 $U$、总预算为 $B$。一个有意义的 RSI 比较是：
把旧、新改进器分别放回相同干净起点 $S_0$，在未参与改进器选择的新任务族上，
比较 $U_t(S_0;B)$ 与 $U_{t+1}(S_0;B)$ 的净任务质量；再交换起点，区分
“起点更强”与“改进机制更好”。预算应包含候选生成、训练、测试、失败、搜索、
迁移和后续推理，而不只包含某一个 forward。评价定义与确认任务不能被同一个
候选同步改写。

仓库已有有限改进程序的实际执行和选择，并非完全没有 improver；当前搜索
空间仍是预声明的两轮阈值、行数、缩放等变异。它是可用的工程起点，尚未
证明跨任务改进机制不断提升。[D8]

比较对象也应更新。GEPA 已将轨迹反思与候选组合用于 prompt 优化；HyperAgents
把任务程序和改进程序一起纳入可编辑系统，并报告跨域元层迁移。后者仍明确
限定为有限基准、固定任务分布和冻结基础模型，没有建立无界或自加速改进。
因此 Hepta 应保留普通参数学习、普通候选搜索、prompt 进化和可编辑元程序
这些强对照，再检验状态化细胞与局部可塑性的额外价值。[R1–R2]

## 3. 干细胞选型：共享协议，保留两类计算能力

共同契约至少应表达输入表征身份、活动/时间状态、局部信用痕迹、长期参数、
慢巩固/调制状态、优化器与数据游标，以及模型/拓扑/运行时间的独立版本。
这些信息分别决定“在算什么”“是哪次运行”“依据什么学习”，不应挤进
一个容易被任意字段变化污染的 model id。

| 模板 | 初始落点 | 适合职责 | 首要验证 |
|---|---|---|---|
| S：共享表征 + 私有轻量 head/adapter | 保留 frozen encoder 的可测基线；局部 affine/低秩/门控头 | 表征读出、记忆读出、价值、路由、校准 | 真正 encoder 执行、表示充分性、负迁移、总参数与缓存/复制成本 |
| T：私有状态 + 时间核 + 局部读出 | 现有 GRU 为对照；对角、多时标、二维旋转状态核逐项比较 | 时间预测、工作记忆、事件历史、资格痕迹 | 实际 elapsed/missingness、非均匀采样、稳定性、checkpoint/优化器恢复 |

两种模板是第一批实现，不是“固定小模型可以解决所有任务”的声明。基础
模型的语义生成能力可以通过现有共享 worker 保留；cell 的分工逐步下沉到
能够实测的轻量计算与学习。原仓库列出的若干 encoder 候选只是实验候选，
尚不能从名称或模型卡推断哪一个已经成为部署最优干细胞。[D9]

选型还应先检查表征是否包含任务所需信息。令 $Z$ 是共享表征、$H$ 是可用历史，
对任意二分类或多分类读出 $q$，期望 log loss 满足
$\mathbb E[-\log q(Y\mid Z,H)]=H(Y\mid Z,H)+\mathbb E\,\mathrm{KL}(p\|q)$。
因此如果两个需要不同动作的输入被 encoder 与可用历史映成同一状态，
增加下游细胞数量不会恢复已经丢失的信息。应把“表征不足”“信用分配不当”
与“调度或容量不足”分开诊断；必要时允许共享 encoder 或 adapter 改变，
并将这种变化作为影响整个 population 的新版本评价。

### 最小动态干细胞的可执行研究规格

建议把一次细胞状态写为 $(h,e,w,m,o)$：活动/工作状态、局部信用痕迹、
长期参数、慢调制/巩固状态、优化器与数据游标。共享 encoder 产生 $z_t$；
状态核更新 $h_t$；私有 readout 产生预测；反馈到达后再更新适当的 $w$。
其中数据时钟、推理步数与学习步数是三种不同量，不能用一项递增计数替代。
“局部更新”必须说明它是共同目标的精确梯度、截断近似，还是另一个局部目标，
不能仅因为使用了 eligibility 变量就宣称完成全局信用分配。

对 PRED 的下一项可检验模板，取二维块
$F_j=-\lambda_j I+\omega_j J$，其中 $J=\begin{pmatrix}0&-1\\1&0\end{pmatrix}$、
$\lambda_j>0$。它的齐次演化为
$A_j(\Delta)=e^{-\lambda_j\Delta}R(\omega_j\Delta)$。
对任意有界外部驱动 $\|B_jz(s)\|\le b_j$，变分常数公式给出

$$
\|h_j(t+\Delta)\|\le e^{-\lambda_j\Delta}\|h_j(t)\|
  +\frac{b_j}{\lambda_j}(1-e^{-\lambda_j\Delta}).
$$

所以精确状态被 $\max(\|h_j(0)\|,b_j/\lambda_j)$ 控制，允许不规则时间间隔。
这比简单地每个事件加上同样大小的输入更明确：后者在事件密度任意增加时
没有相同的时间连续有界保证。该推导限定在线性受驱块；readout 学习、非线性
门控和网络组合需要各自分析，并不由此获得整个 agent 的稳定性。

HIA 实现应另记录系数量化和每步舍入。若实现误差满足
$E_{k+1}\le q_kE_k+\epsilon_k$，才可以沿实际时间序列累计误差；只有进一步
具有统一 $q_k\le q<1$、$\epsilon_k\le\epsilon$ 时，才得到
$E_k\le q^kE_0+\epsilon(1-q^k)/(1-q)$。极短间隔、近无衰减块、量化矩阵
的范数以及溢出/clip 都需要实测，不能把实数收缩界直接套到整数程序。
以上参数在对应演化段内固定；跨学习段改变参数时，还需统一衰减下界和驱动界。
这是一项待实现和比较的具体研究规格，尚未计为本轮已经完成的 HIA PRED 算子。

### 多少种细胞

第一版保留七责任谱系。同一谱系可以有大量实例；同一计算模板也能承担不同
职责。主线的 11 个 CellRole、HNMF 的七个记忆 population、49 个 crate 与
这里的七谱系属于不同分类维度，数量不应相加或强求一致。

只有当两组任务出现可复现的梯度冲突、反馈时延差异、状态时间尺度差异或
资源服务需求差异，且 split 在新确认窗口中优于同参数普通条件模型、共享头、
复用/合并方案，才增加实现种类。兴奋/抑制、慢调制和资格痕迹首先作为模板
内部或横跨模板的机制研究，不直接追加成业务职责上的第八、第九类。

2026 年单细胞研究将分子、形态、电生理和投射共同用于类型定义；这提示
软件 cell 类型也应由计算、状态、连接和可塑性组合定义。它没有给出软件应有
七类或任何固定数量的结论。[R3]

## 4. 当前七谱系的真实研发进度

关键区别：`population_closure.py` 有真实七职责的有限数值工作流；
`StudyOwner` 的持续学习实验只用 MEM/PRED 两个真实可塑组件，其余五项为
冻结 dot 占位。因此后者应称“两模块学习运行于七谱系注册框架中”。[D5–D6]

| 谱系 | 本轮追到的实际行为 | 尚缺的核心能力 |
|---|---|---|
| PERC | 有共享特征接口；closure 中为二维 identity head，真实输出给后续组件 | 原始文字/图像/声音/视频到可用表征的真实执行与跨模态任务评价；不是输入向量拼接即完成多模态感知 |
| MEM | 局部 affine 读出训练、候选 bundle、采纳后加载；新研究为 11→2 头 | 可追溯的情景检索、语义巩固、干扰/容量/重访保留；小读出学习还不能代表完整长期记忆 |
| PRED | 完整 episode 的 GRU BPTT/Adam、状态与优化器 checkpoint；本轮补 timed population | 不规则真实事件中的预测校准、长期状态有效性，以及完整 HIA 时序训练 |
| CTRL | dot 合并 MEM/PRED margin 后选二元动作 | 学习策略、规划、资源分配及从全局结果到局部更新的可靠信用分配 |
| VERIFY | 检查二元 action 与绑定字段存在；ACT 再核对原已提交验证记录中的实际 partition/request | 任务真实性/程序正确性的独立证据，学习型校准与误接受评价；不能把 schema 合法性当任务成功 |
| ACT | 真实 ToolCell/local ledger 调用、重复恢复；示例明确 external_effects=0 | 在真实任务环境中的行动成功、失败回读与恢复；有限本地二元动作不能代表通用工具能力 |
| LEARN | 触发 MEM/PRED 两更新点、生成候选、评价进程及 owner 采纳；另有有限 improver | 学习规则、数据选择、训练目标和改进器在新任务族上的净提升 |

EVAL 保留独立评价职责，不把它混算成第八个可训练谱系；VERIFY 可以参与
任务内检查，但候选的最终判断仍应使用未被该候选共同改写的评价条件。

## 5. 最新研究怎样转成具体工程假设

下表区分论文机制与本项目建议。论文结果不自动成为 Hepta 的效果证明。

| 原始研究 | 可转化的机制假设 | 具体验证落点 |
|---|---|---|
| gBTSP，Nature Communications，2026-11 | 秒级 eligibility 与 plateau 信号可分离延迟信用；论文也指出深度/循环会限制快速学习 | LEARN/MEM：与同预算 SGD/BPTT 对照，改变反馈延迟，报告方向误差、旧任务与更新成本。[R4] |
| 多时标旋转 SSM，Nature Communications，2026-11 | 时间细胞样响应可来自预配置的多时标旋转状态；论文的简单任务也允许随机结构获得较好结果 | PRED：固定参数/状态容量，对比 GRU、对角核、实数 2×2 旋转核和随机初始化，不凭神经相似性选赢家。[R5] |
| Dendritic target propagation，Cell Reports，2026-04 | 兴奋/抑制分工与树突区室可产生局部误差信号 | LEARN：将输入、活动与误差信号显式分开，比较近似更新与真正共同目标梯度；不直接宣布无需 BP 即解决信用分配。[R6] |
| iTDS，Nature Communications，2026-03 | 较慢的输出相关信号调制更新 | MEM/LEARN：与零调制、普通正则、replay 做匹配消融，检验保留收益而非只看训练更平滑。[R7] |
| Astrocytic multiday trace，Nature，2025-10 | 首次经历形成慢痕迹，重访与调制信号共同触发后续稳定化 | MEM：研究慢 consolidation state；不据此立即添加一个业务“胶质细胞”类型。[R8] |
| Time–magnitude reward map，Nature，2025-06 | 未来收益同时有大小与到达时间的不确定性 | PRED 输出收益—时间分布，CTRL 再按固定 NDU 偏好与预算决策；分开检查分布校准和偏好选择。[R9] |
| 异质可塑性规则进化，ICLR 2026 | 不同局部规则可以得到类似行为，规则结构不是唯一答案 | LEARN：有限候选规则族、同数据/搜索预算和新任务确认；完整计入元搜索成本。[R10] |

这些建议优先落在“可观察到什么、哪一状态更新、哪一算子运行、怎样判定
有用”上。仿生性可以提供结构与归纳偏置，但是否值得增加系统复杂度，应由
同信息、同预算的任务实验决定。

## 6. 架构重构的具体边界

保留现有单 owner 写入、不可变制品、请求版本固定、journal/CAS、retry/readback、
预算与恢复基础；将学习器接进这些通路，避免另建一套运行时。集中改六处：

1. **真实产品入口。** 将选定 population 接入 daemon 生命周期，实际完成
   request→backend→state commit→cold recovery。不能以新增 trait 代替调用。
2. **公共数值 ABI。** 对 Python/Rust/HIA 分别声明 dtype、shape、量化/舍入、
   overflow/clip、时间单位、状态布局和异常；只对同一个算子 profile 声明一致。
3. **三种变化分开。** 参数更新、路由/终止策略学习、拓扑增减各有数据和验收。
   路由选择已存在节点，不等于系统自己创造了新细胞结构。
4. **版本与运行状态分开。** 模型/encoder/head 的身份不随无关的 clock boot
   变化；旧请求保留原模型、原 clock、原游标，新请求按新版本开始。
5. **可恢复的状态迁移。** V2、split/merge 和新时序模板明确迁移或重置规则，
   保留旧请求所需版本，并以真实重启后的输出与状态为验收。
6. **共享服务、私有状态。** cell 是逻辑计算单位，不是一台进程、一个数据库
   或一份基础模型副本。测量 batch、队列、公平性、常驻/瞬态内存与真实复制；
   一个共享 Arc 或内容摘要不等于整个跨进程路径零拷贝。

这里的版本固定可以与动态分化共存：新 episode 可选择新模型和拓扑；运行中
episode 如需迁移，应在明确的状态提交边界完成转换，并保留可恢复的旧版本。
还需检验单 owner 的提交吞吐，避免把每个微小数值操作都变成独立的持久事务。
是否采用批量提交、共享执行队列与分层 checkpoint，应由真实负载下的时延、
恢复语义及资源测量决定；本轮没有虚构该路径的生产吞吐数字。

以下是建议的职责关系，不能当作当前生产部署图：

```mermaid
flowchart TD
    P["PERC：共享表征"] --> M["MEM：记忆与巩固"]
    P --> Q["PRED：时间与结果预测"]
    M --> C["CTRL：策略与资源选择"]
    Q --> C
    C --> V["VERIFY：任务内检查"]
    V --> A["ACT：执行与回读"]
    A --> F["环境结果与延迟反馈"]
    F --> L["LEARN：生成学习或结构候选"]
    L --> E["独立 EVAL 与选择"]
    E --> O["既有 owner：版本与采纳"]
    O -.-> M
    O -.-> Q
    O -.-> C
```

## 7. 本轮新推导与真实执行

### 7.1 时间状态进入 Population

新增 PopulationTimedComponent。模型身份包含 bundle、维度和 values/mask/elapsed
编码；执行绑定另存 episode、clock owner/domain/boot 与 start_us。真实 elapsed
与缺失掩码进入原时序核，恢复时拒绝换成当前时钟；旧请求在模型采纳后仍保持
原版本，新请求使用新版本。它仍是事件更新模型，不自动等于连续时间生物动力学。
clock 与 origin 由宿主声明；采纳目标分区沿既有规则重置隐藏态，未执行活流
状态迁移。旧请求仍保留自己的原版本和状态。[D10]

20 项 population/session/group 行为测试、2 项 request-port 回归通过；另一代理
独立重跑 4 项 timed 测试通过，包括冷子进程恢复。完整日志的来源与可得范围
均在交付中注明。

### 7.2 MEM/PRED 共同信用信号

分别训练两份 CE 再相加 logits 会重复计算相关证据。共同 margin $m+q$ 应使用
$\delta=\sigma(m+q)-y$，将同一误差经各自 Jacobian 分配给 MEM/PRED。本轮
实现先用固定 Q0 更新 MEM，再用实际 M1 输出更新 PRED，保留完整 Adam 和
父参数身份；通过全部 GRU 参数有限差分、零 offset 回归和真实 owner 采纳测试。

运行前固定 8 新种子×3相关条件，三方法采用相同普通四组合选择。全部 fit
封存后才在新进程生成确认面板。

| 方法 | 每候选训练 dense MAC | 平均确认 NLL |
|---|---:|---:|
| Frozen | 无适应；共有 warmup 另计 | 1.2594602271 |
| Independent8 | 621,408 | 1.1449451840 |
| Independent36 | 650,976 | 1.1368896909 |
| Coupled8 | 651,216 | 1.1011124185 |

主要对照是近等 MAC 的 Independent36：平均差 **-0.0357772724**，8 seed 中
**6 改善、2 变差**。两方法成本只相差 240 MAC，约 0.0369%；这里的 MAC
不包括标量、优化器和 I/O，不能当作总能耗。结果是描述性合成研究，不是
显著性或长期优势结论。旧任务均值 0.9977579037→0.9769160935，新任务均值
1.2760214780→1.2253087434；个别 seed 的退步完整保留。

**更关键的质量限制：始终输出 0.5 的二分类 NLL 为 ln(2)=0.6931471806，
低于全部方法的平均损失。** 这项事后基本参照不改变原主比较，但说明目前
的相对增益还不能证明预测器有可用质量。本轮随后在新种子上加入相同概率
校准及普通线性/replay基线，结果见7.6；原确认数据未再用于调参。

第二份独立 GRU 前向实现复算了 384 个确认 panel×arm 分数和 576 个 gate
组合分数，最大 NLL 差约 8.9e−16。对固定 peer 的完整双 logits MEM，
$L\le\|[X,1]\|_2^2/(2n)$；全部 24 个训练面板满足步长条件，最大 ηL 为
0.1833402421。这只支持 MEM 子步的训练下降，不覆盖 GRU Adam 或未来任务。
详细证明、反例、逐 seed 结果和重现命令见仓库 coupled_fresh 文档。

### 7.3 HIA 真正计算局部梯度与权重更新

原生核在 Q12 输入/Q24 权重上执行对角 projected LMS/SGD。Python 提供样本
和缓冲区，梯度及更新由 HIA 内核计算。固定 B3 编译器从源码重建 B1/B2/B3，
三代字节一致；B3 直接生成 ELF，再由 GNU ld 链接，没有 LLVM fallback。

实际 v2 检查共 **364 次 native 调用、11,370 个成功坐标、25 项零写拒绝**，
所有成功坐标与独立 Fraction oracle 相同；64 步冷续接的每个权重向量一致。
量化与精确实数轨迹最大差 2.1874e−7，低于该序列已推导的 1/524288 上界。
这验证有限对角更新，不代表整个 dense head、GRU/Adam 或七细胞训练已原生化。

A→B 控制使用相同输入、符号相反的 teacher 且没有任务上下文。学 A 后 loss
约 3.94e−15，改学 B 后 B 约 3.28e−14、旧 A 为 0.1857501975。单一权重
无法同时零损，平衡联合 loss 为 $(w^2+a^2)E[x^2]/2$，最优 w=0，最低值
恰为初始 0.0464375814。此结果是顺序适应和冲突控制，不是可用调参消除的
一般 retention 缺陷。

### 7.4 给定上下文后的分化对照

追加固定 A→B→A 协议：两路 cell 各 8 个权重，与普通 context-conditioned
16参数线性模型配对；上下文在预测前公开，两个模型使用相同样本、算术与时钟。
实际共 **1,152 次 native 调用、18,432 个坐标**，每步全部参数、预测与游标
相等，inactive 块零漂移；192 步冷续接相同。学 B 后 A loss 保持约 1.53e−14，
再学 A 后 B 保持约 2.59e−15。

该实验验证可辨上下文能隔离冲突，并精确显示这种给定分工与普通条件模型
等价。没有训练路由，没有自动发现新细胞，也没有证明分化带来额外性能收益。

### 7.5 原生候选接入研究 owner

追加最小 SemanticComponent 适配：identity encoder、零 bias、严格对角的
Q24 head，输入和目标均已在 Q12 网格上。64 条原 owner 已提交观察实际
进入 64 次 native 更新、512 个坐标，形成新 bundle；评价子进程之后由
现有 `CellOwner.adopt` 采纳，内部 `PopulationPolicy` 完成 population 更新
与这 64 条观察的消费。本夹具仅 MEM 名下一个 d=8 对角回归实例可塑，
其余六谱系为冻结的 dot 占位；没有另建采纳通路。[D11]

有限 gate 的 MSE 从 0.09735107421875 降到 1.3731592252e−11。新进程加载
两个已保存请求：采纳前请求仍使用旧模型，采纳后请求使用新模型；两者
精确重放均通过。实际原生结果与 Fraction、按正确缩放的 masked MSE
参考更新一致。MSE 采用坐标均值，因此 native η 对应现有单行 MSE 的
学习率 ηd/2，不能静默当成普通 dense SGD 的同一学习率。

这个新闭环的范围是 **HIA 参数更新→现有 Python 研究 owner→float64
语义推理**。目标值仍由可信宿主夹具提供；原观察记录绑定输入，不认证外部
监督结果。它关闭了该有限 native 候选的研究 owner 接口缺口，Rust Agentd
采纳、原生推理、真实在线标签来源与全部七谱系学习仍需独立完成。

### 7.6 独立校准与普通强对照：新确认改变方法排序

根据上一轮的 uniform 失败，先发布新协议与完整源码，再用
2026122081–2026122088 八个新种子、三个相关条件重新训练。完整候选
封存后，五种模型共用每 case 128 行 Gaussian 校准数据；所有 alpha
固定后，另一个新进程才生成四个 task/family 确认面板，共 6,144 行。
旧实验、旧 checkpoint 与旧确认分数均保持原样。[D12–D13]

每个 case 的每个模型各拟合一个 alpha∈[0,1]，共24×5=120个，
乘在最终 margin 上；alpha=0 为 uniform。
这是标准温度缩放思想的受限版本，使用凸导数与最多64次二分，最后实际
比较0、1与区间端点。校准集上的 uniform 候选保证不能替代新确认结果。[R11]

| 方法 | 新 cohort raw NLL | calibrated NLL | calibrated Brier | calibrated accuracy |
|---|---:|---:|---:|---:|
| Frozen | 1.347014171 | 0.678436777 | 0.242903022 | 55.973% |
| Independent8 | 1.177705075 | 0.669393457 | 0.238922546 | 58.040% |
| Independent36 | 1.157476314 | 0.665722983 | 0.237135464 | 59.131% |
| Coupled8 | 1.088037233 | 0.669923422 | 0.238810947 | 57.861% |
| Replay logistic | 0.569332524 | 0.569302147 | 0.194336885 | 70.068% |
| Uniform | 0.693147181 | 0.693147181 | 0.250000000 | 48.193% |

主比较 calibrated Coupled8−uniform 为 **−0.023223759**，8/8 seed 改善。
但同一 cohort 的 raw Coupled8 相对 Independent36 为 −0.069439081，
共同校准后反转为 **+0.004200439**，7/8 seed 更差。这说明 raw NLL 的优势
不足以证明更强判别能力或细胞结构优势。相对 calibrated replay logistic，
Coupled8 平均差为 **+0.100621275**，8/8 seed 更差。

更关键的是任务分解：Coupled8 旧任务 NLL 为 0.643401707，新任务为
**0.696445137**；新任务 Brier 为 **0.251300594**。新任务两个 proper score
仍略差于 uniform。Gaussian 新任务 NLL 为0.704839826，shifted-Laplace
为0.688050447；新任务在3个seed改善、5个更差。整体均值的改善主要来自
旧任务，不能据此关闭新任务学习质量。
24 case 中22个总体NLL改善、1个持平、1个更差；Coupled8有1个alpha=0，
Frozen有2个alpha=0，这些回退没有计成学到新的判别信息。

普通 replay logistic 用两个公开 context 的26维原始历史特征，从零训练，
访问64条原warmup与24条新训练数据，所有坐标包括bias正则化。原teacher logit
对公开的6×2历史本来就是线性的，因此这个基线属于该有限生成族。它的新任务
NLL为0.593974953、Brier为0.204615110。其历史访问与训练预算不同，不能把
该比较写成等成本的架构因果结论，更不能推断所有真实任务都无需时序模型。

26维基线使用固定全批步长：$B=\operatorname{mean}\|\phi\|^2/4+0.1$、
$\eta=1/B$。完整训练函数每case为1,182,740 dense MAC，原方法共有warmup
另外记录。新研究三阶段 completed MAC 共454,493,024，已排除保留账本中的
15,629,184 reserved MAC；标量、模型调用和字节另计。实际 stage wall 为
110.421306、7.460682、14.156217 秒，均包含该阶段检查与恢复，排除进程
启动/import和最后seal文件写盘，不作硬件能耗或加速比结论。

这组新结果把下一阶段的验收改为：既要有可信的整体概率预测，也要分别通过
新任务、旧任务、分布变化与普通强对照。校准预测尚未取得新的 owner 采纳
记录；它不继承 raw old-guard。完整分项、八个 seed、全部 alpha、源码与
阶段外部 pin 保留在结果目录和证据包中。

独立复核首次执行通过：从保存的输入与checkpoint独立复算所有预测和选择，
全部指标最大差7.11e−15；从零重演24×256步普通logistic，最终权重最大差
1.11e−16、257个目标轨迹值最大差3.33e−16。它没有重新拟合alpha或生成
新的确认标签。Logistic有21/24个alpha=1，其优势主要来自普通模型本身。

## 8. 下一阶段七谱系 HIA 开发计划

| 谱系 | 下一项研究与实现 | 需要保留的强对照 | 完成标准 |
|---|---|---|---|
| PERC | 真实 encoder driver、冻结特征快照、模态掩码与小型投影；明确文本/图像/音频的实际预处理 | 共享/重复 encoder、frozen/adapter、同 token 与参数预算 | 下游任务净收益、负迁移、实际常驻/瞬态内存、p99 与缺失模态行为 |
| MEM | 复用已完成的受限对角 LMS 核与 Python owner 接入，扩展低秩/稠密读出及产品调用；加入可追溯 episodic replay、慢 consolidation 和重访门 | 普通检索、共享头、等容量分头、replay/正则；相反teacher必须提供可辨context或明确风险折衷 | 新知识与旧知识分项、来源/时间隔离、干扰容量、错误反馈与恢复 |
| PRED | 在现有 GRU 对照旁实现有界对角与 2×2 旋转多时标状态；再逐步实现完整 native backward/optimizer | GRU、无状态头、随机 SSM、同状态宽度和实际计算预算 | elapsed/missingness、长间隔稳定性、校准、全状态恢复、误差/成本曲线 |
| CTRL | 将已校准的结果/时间分布接入固定 NDU 目标；先原生 router/value 与预算调度，再学习规划策略 | 固定策略、普通 bandit/RL、固定路由、等预算搜索 | 环境真实回报与资源净效用；规划成本、失败成本、约束违反与旧任务影响 |
| VERIFY | 确定性规则与学习校准分层；原生化受限数值评分，真实测试/执行器继续用现有服务 | 固定规则、固定judge、独立工具结果、冻结评价器 | 假接受/假拒绝、分布变化、成本与任务后果；评价标准不被候选同步改写 |
| ACT | 现有 intent/receipt/reconcile 接真实环境动作；学习 action proposal 及低风险本地技能 | 固定工具策略、普通 agent、相同信息与调用预算 | 真正成功与错误结果、重复执行语义、冷恢复和端到端时延 |
| LEARN | 公共组合损失、eligibility 与局部更新规则；在已完成的 HIA 对角局部梯度上扩展 bounded backward/优化器；再做改进器迁移 | 固定SGD/Adam、普通候选选择、GEPA、可编辑元程序 | 未见任务族下改进器本身的增益，完整搜索/失败/评价成本及可复现状态 |

实现顺序按依赖推进：共同 ABI 与真实 caller；两模板的 state/update 与实际学习器；
完整候选制品生命周期和未来时间评价；durable V2 与 split/merge；最后在新任务族
上测 meta-improvement。各研究可并行，但不能把依赖尚未完成的能力提前记成产品功能。

下一批端到端任务应覆盖三种不同反馈结构：可由测试验证的代码修改序列、
跨会话新增/更正知识的检索回答序列，以及有真实执行结果与中断恢复的工具工作流。
每条流先使用同一共享基础模型、同一输入权限和总预算的普通 agent + 检索/replay
作为基线，再逐项加入私有状态、局部可塑性、路由和结构分化。多模态版本应从
真实 encoder forward 开始登记数据来源，不能由预先准备好的二维向量代替。

RSI 阶段再固定相同系统起点，交叉运行旧/新改进器，并在下一批未参与选择的
任务族上比较净收益。若只有参数候选更好，就只记录参数学习进步；只有改进器
本身迁移后也提高后续改进效率，才积累递归改进的证据。两类结果都值得保留，
但对应的实验问题不同。

## 9. 闭合状态与运行限制

本轮实际关闭的是有明确有限验收的切片：timed population 绑定、共同损失候选
和新确认比较、HIA 局部更新数值正确性、给定上下文的分化等价/恢复控制，
以及受限原生候选进入既有 Python 研究 owner 并被冷请求使用。另已完成全新
种子的独立校准与普通 replay 强对照、两次阶段外部封存及完整独立复算；
该有限实验把新任务质量与比较优势的负结果明确保留下来，未将其记为能力闭合。
新任务概率预测质量、Coupled8 相对普通强对照的收益、校准 profile 的 owner 采纳
仍未闭合。真正自动分化、真实多模态环境的七职责收益、长期跨任务保留、完整 HIA
训练、Rust Agentd 产品接线、durable V2 与真正 RSI 也仍需要实质工作。

已优先尝试 hepta-runtime compute 入口，但两次读取超时，没有取得可信的 Colab/Kaggle
任务回执；本轮小规模数值和功能研究实际在本地 CPU 执行。没有创建周期性续研任务，
也没有用空跑长实验来代替推导与实现。该交付不声称已经连续执行满 20 小时。

仓库要求的 `just fmt` 已尝试，但当前环境没有 just 命令，且使用稀疏研究 checkout。
本轮未改 Rust 源；Python 行为测试与相关格式检查单列记录。整个 Rust workspace、
真实设备和产品部署测试未重新运行，因此不能把本轮研究分支推送写成主线部署完成。

2026-12-20 06:57（America/New_York）读取该主线提交的 GitHub 状态时，
postmerge-ci 与 blocking-ci 均为 queued、conclusion 为空；combined status 为
pending，尚无 status 条目。它是当时的队列观测，不能作为主线 Rust 已通过的
证据。对应 run ID 与原始状态保存在 `main_audit/CI_OBSERVATION.json`。

## 10. 已发布的研究成果

本轮源码、协议、分阶段结果和独立复核沿原研究分支
`research/seven-cell-numerics-20261213-3f9c` 连续推送，均使用非强制更新。
新校准源码与协议先发布于 `dedf995011fde4871229014bbd20d1890e40f1be`，
新结果及完整解释发布至 `eddd38adec8549f6cc5fc5ead1cea1612a77c9bd`。
这些提交没有合入或部署 Rust 主线；逐次 commit、tree 与远端复核收据在证据包中。

## 来源索引

### 固定仓库来源

- [D1 原始仿生规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/NEURAL_BIOMIMICRY_SPEC.md)
- [D2 原始自迭代规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/SELF_ITERATION_SPEC.md)
- [D3 Cell 执行合同](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/CELL_EXECUTION_IMPLEMENTATION.md)
- [D4 Neuron runtime dossier](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/qualification/module-execution-dossiers/detail/neuron.runtime.md)
- [D5 七谱系有限闭环](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbc1d3ba26768390803356f3a08dd6136f175581/scripts/hepta_cells/population_closure.py)
- [D6 两模块持续学习支持实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbc1d3ba26768390803356f3a08dd6136f175581/scripts/hepta_cells/joint_continual_support.py)
- [D7 HNMF gap registry](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/hnmf/GAPS.json)
- [D8 有限改进程序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/bbc1d3ba26768390803356f3a08dd6136f175581/scripts/hepta_cells/improvement_program.py)
- [D9 Shared Encoder stem 选型规范](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/docs/learning/SHARED_ENCODER_STEM_CELL_EXPERIMENT.md)
- [D10 本轮 timed population 实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8497c1db39a19d82660ff5bb492cf4d794a17905/scripts/hepta_cells/population_timed.py)
- [D11 本轮原生候选与 CellOwner 冷请求验证](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/50c1ffec8f30eb182d5cbae34915448c8c888e2a/research/seven_cell_audit_20261219/hia_local_update/check_semantic_owner.py)
- [D12 新校准实验的预运行协议与完整源](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/dedf995011fde4871229014bbd20d1890e40f1be/research/seven_cell_audit_20261219/calibrated_fresh)

- [D13 新确认结果、逐项说明与独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/eddd38adec8549f6cc5fc5ead1cea1612a77c9bd/research/seven_cell_audit_20261219/calibrated_results)

### 已核原始研究

- [R1 GEPA，ICLR 2026](https://proceedings.iclr.cc/paper_files/paper/2026/hash/0e9e708b6f48e14fd0ac29e167413f76-Abstract-Conference.html)
- [R2 HyperAgents，2026-11 作者版本](https://arxiv.org/pdf/2603.19461)；[作者页面列 NeurIPS 2026](https://www.jennyzhangzt.com/)
- [R3 Connecting single-cell transcriptomes to projectomes，Nature 2026](https://www.nature.com/articles/s41586-026-10424-8)
- [R4 gBTSP 理论，Nature Communications 2026](https://www.nature.com/articles/s41467-026-79000-y)
- [R5 多时标 SSM 与时间细胞，Nature Communications 2026](https://www.nature.com/articles/s41467-026-79286-y)
- [R6 Cellular and subcellular specialization，Cell Reports 2026](https://www.sciencedirect.com/science/article/pii/S2211124726002378)
- [R7 Intrinsic stabilization of synaptic plasticity，Nature Communications 2026](https://www.nature.com/articles/s41467-026-70920-3)
- [R8 Astrocytic multiday trace，Nature 2025](https://www.nature.com/articles/s41586-025-09619-2)
- [R9 Time–magnitude reward map，Nature 2025](https://www.nature.com/articles/s41586-025-09089-6)
- [R10 异质可塑性规则进化，ICLR 2026，作者机构存档](https://ira.lib.polyu.edu.hk/handle/10397/117701?mode=full)
- [R11 On Calibration of Modern Neural Networks，ICML 2017](https://proceedings.mlr.press/v70/guo17a.html)

研究日期以论文正式/accepted-online 页面为准；R4、R5 的 Nature 页面在检索时
列为已接受的提前在线版本。论文结果、本文推导、源码事实和新运行数据分别注明。
