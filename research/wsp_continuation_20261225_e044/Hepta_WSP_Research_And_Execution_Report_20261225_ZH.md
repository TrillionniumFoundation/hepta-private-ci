# Hepta Weight-Space Programming：实际权重、五轮实验与原生执行报告

日期：2026 年 12 月 25 日，America/New_York。现场状态均以各自观测时间为准。

## 结论与交付状态

本轮完成了 Pocket4 实际 checkpoint 身份核验、最新 WSP 文献与公开工件复核、五轮保留负结果的受控实验，以及真实 Rust MCP → Worker → HIA 的 F32 编辑、质量拒绝、逆向恢复与资源关闭。源码、协议、结果和独立审计已分批推送 GitHub。

**现有证据支持继续发展以解析结构约束的 Weight-Space Programming，但尚未证明本轮候选提高了 Pocket4 未来收益，也未证明能普遍替代梯度训练。** 最近训练观测中没有正在运行的训练任务；生产恢复缺少原历史订单终态证据。科学实验中，直接求解改善了代理目标，选出的实际策略仍未通过独立质量门。原目标尚未全部闭合。

新增结果中，最有用的是以下四项：

1. 固定 PRICE32 输出字节时，Pocket 两个 B 权重的完整可行集合只有 400 对 F32 值，全部不能改变 ACT40 原始动作；A 的 PRICE 实数零空间在 ACT 上只有 4 个独立响应方向。
2. 原 147 参数 Direct/Adam 对照没有建立 Direct 的可靠质量优势。直接法几乎精确解好了代理问题，完整 J 仍低于原 E6。
3. 实际 Rust MCP → Worker → HIA 完成 218 次 owned 操作，恢复完整 9,988 字节 adapter，两个租约与 owner 关闭；冷 controller 沿用原操作身份，没有重放。
4. Pocket4 启动失败定位到 accepted 生命周期缺失终态的 E5 分支。单次 PAPER API 握手及三组 End 成功，但返回范围内没有可补齐该历史生命周期的记录。

完整私有工件保存在 Library；公开仓库保留源、协议、数值投影和内容摘要。账户和订单标识不进入公开报告。

## 一、实际检查的是哪些模型

### Pocket4 当前 adapter 与基座

20:55:27 的训练状态观测中，admitted/running 均为 0，完成 114 个 job、失败 2 个，prediction worker 为 0。114 个完成 job 不代表累积 114 轮权重更新：lineage 明确记录每个 job 重置 optimizer。71 个 rejected 计划包含缺测或截断观察，不能计为 71 个模型质量失败。

当时内存 PSI avg10/avg60 为 0.00/0.01，可用内存 12,419,313,664 字节。当前控制器 blocker 为 `TRAINING_AND_FORWARD_WINDOW_DO_NOT_FIT`；历史低内存拒绝不能代替这个观测。capture 当前 segment 有 12 次连接失败、0 条 quote，与较早 segment 的 43 次不是累计差分。登记的下一常规窗口为 12 月 27 日 17:15；日历窗口不保证数据与执行资格恢复。

| 对象 | 核验结果 |
| --- | --- |
| 当前候选 | `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a` |
| 对应 job | `c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286` |
| 完整 adapter | 9,988 字节；SHA256 `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 参数 | 六张 tensor、合计 2,379 个有限 F32；无 NaN、无零参数 |
| ACT2 | A 为 1×64，B 为 2×1；B 约为正负 0.0099796336144 |
| scorer.1 | A 为 2×768，B 为 4×2 |
| scorer.3 | A 为 1×768，B 为 1×1 |
| 完整基座 | 643,835,514 字节；170 个 tensor，321,908,995 个参数及 3 个 buffer 值 |
| 基座 SHA256 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| 当前登记 | `NO_FORWARD_TRIAL`；future observations 为 0；action optimizer admitted 为 true |

六张 tensor 是存储结构，不是六个具备独立语义的状态、Reset、Call/Put、Belief、Q、NDU 模块。当前 ACT/ESCALATE 标签表示回答正确性与升级处理，不能直接解释为金融 BUY/SELL。

来源绑定的 48 角色包含 72 行历史输入与中间量。B/A 证明及 HIA 质量核使用这个明确范围，不是本轮新生成的市场留出集。详见同目录 `pocket4/`、`pocket48_b_only/`、`pocket48_a_rank/` 与私有现场包。

### Hepta Neuron E6

E6 是另一个 checkpoint：85 输入、48 个 tanh 隐单元、4 输出、4,324 个有限 F64 参数。完整原 gzip 为 172,222 字节，SHA256：

`da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d`。

v1/v2 在原模型外增加 159 维残差读出。v3 改为只编辑原 `w2[:3,:]` 与 `b2[:3]` 共 147 个已有参数，保护其余 4,177 个网络字及原 decoder、mask、特征、转移表；v4/v5 只改原三个偏置，保护其余 4,321 个网络字。

v1/v2复用真实E6编码器并评价新增残差策略；v3–v5将候选写回原checkpoint并调用原Actor。它们评价有限解析模型的行为质量，不是Pocket4当前大基座的未来市场测试。

## 二、Pocket4 当前阻塞已定位到哪里

部署源码为 `9682ccade08f936c1ffe48952e3036d06244a684`；实际 binary 为 5,832,328 字节，SHA256 `b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370`。21:12–21:13 的启动退出码为 6，reason 为 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`。启动先做订单catchup，再启动broker adapter、构建快照并发布IPC；这里的adapter不是LoRA模型adapter。这个拒绝发生在下游执行socket准备之前。

21:38:17 的只读投影绑定固定配置、基线、checkpoint 与完整 OMS：53,092,563 字节、47,519 条记录，SHA256 `1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80`。当前生命周期筛出 submission、acceptance、status 各一条，execution 为 0；accepted 为 1、complete 为 0、满足原合同的零成交取消为 0。

首个拒绝是 **E5_ACCEPTED_WITHOUT_TERMINAL_EVIDENCE**。E1–E4/E6 在该位置没有被执行到，不能写成其余分支已全部通过。投影未调用会写状态的 Replay/Init，也未声称重建了历史 daemon 的完整环境。

### 单次只读 PAPER API 实测

22:07:10，隔离且固定身份的请求收到 `nextValidId`，精确 PAPER 账户门通过；StartApi、AllOpenOrders、CompletedOrders(True)、原 owner 的 EUR/CASH executions 四帧各一次。三个 End 都到达，没有 error，也没有任何订单/成交 callback。

原进程 exit0，stdout 完整、持久化、未截断，CPU 0.095579461 秒、wall 2.575794766 秒；OMS 和固定输入摘要前后保持。没有订单、取消、行情订阅、账户/持仓请求、服务重启或生产 journal 写入。

这证明相应 API 当前可达。**当前窗口内的空返回不能证明 11 月 3 日旧订单零成交、已取消或可重新发送。** 限定读取两个已知 recovery 目录与四份既有报告后，也没有找到绑定当前 req/correlation 的历史正证据；真正的旧 recovery 在当日 08:37，早于本生命周期 17:32。该范围不是全主机或券商历史的穷尽搜索。

下一真实依赖是原账户、owner、订单与 correlation 可匹配的历史终态/成交记录，再通过既有 reconciliation。空 API 返回、旧恢复成功或科学实验结果均不能代替它。

### 已推送修复及部署边界

HeptaTrader `d12a9602d64ca9297283a71e0a8a4d88faeddc6f` 修复 `[p]` 到 `[p,1-p]` 与 None 输入，5 个测试方法覆盖 44 个案例。`a30c4dcde5282fdf09f7b50f6752e6f6858ff5fc` 增加六个 guard 分支可观测性，14 个差分与 4 个日志故障案例检查原拒绝/经济行为。

最终日志使用单次 Linux `send(..., MSG_NOSIGNAL | MSG_DONTWAIT)`，无 fallback、无重试。初版 fputs 的默认 SIGPIPE 反例已保留并修复；最终方法对非 socket 或拥塞允许丢弃诊断。补丁仍是源码交付，未部署或完成全 SDK 构建。只读取证报告已推到 `51bb798efd594d556bd13e6ba0c64b165986656a`。

## 三、最新 WSP 文献与实际复核

本轮核查到 12 月 24 日的新论文。方法应按编辑机制和证据范围区分：

| 工作 | 官方机制 | Hepta 可迁移部分 |
| --- | --- | --- |
| [Looped WSP，12 月 24 日](https://arxiv.org/abs/2612.41432) | 算法单步写入 transformer block，再循环执行 | 已知解析规则与状态更新的编译；市场 law 和目标失配需另验 |
| [WISP，12 月 17 日](https://arxiv.org/abs/2612.29333) | VLM 从图像/传感器反馈修订小网络 | 小模块、闭环诊断、传感器证据；不是任意大模型全部电路可读的证明 |
| [ALTER，12 月 10 日](https://arxiv.org/abs/2612.16706) | 先梯度 LoRA，再由 agent 无梯度编辑以抑制遗忘 | 上下文相关编辑与旧能力保护；全过程不等于零梯度 |
| [CoreTab/CoreWSP，12 月 1 日](https://arxiv.org/abs/2612.01168) | 数据统计和显式结构写稀疏 ReLU；最多20轮开发反馈后锁定 | 其合同禁止闭式模型拟合，本轮 LS 直接解不符合该严格合同 |
| [WeightCode，11 月修订](https://arxiv.org/abs/2611.25476) | 冻结语言模型生成读取当前权重并安装新计算的程序 | 应复用编辑程序，不是盲复制另一 checkpoint 的数值差分 |
| [Sparks of WSP，11 月 2 日](https://rikiyat.github.io/blog/weight-space-programming/) | 读、诊断、构造小网络并报告大模型局部编辑 | 形成电路假设，再以干预、实际前向和保留集验证 |
| [REA 官方项目](https://github.com/morluto/rea) | Agent 通过 MCP/CLI 检查工件与行为，保留证据 | inspect→hypothesis→bounded edit→evidence 的工作流参照 |

[CoreWSP 正文合同](https://arxiv.org/html/2612.01168v1)允许描述统计、单权重公式，禁止优化器、迭代拟合、闭式模型拟合和自动配置搜索；开发反馈依然存在。因此无梯度、无拟合、无反馈是不同条件。本轮分别报告，未将 LS 写成严格手工 WSP。

Sparks公开实验4的编辑工件已按官方程序重建：14个tensor数值相同，但3,145个零值符号位不同；相对prompt中的舍入actor，改变171,664个坐标中的6,073个，约3.5377%，相对Frobenius范数改变量约25.65607918（无单位比值）。这是工件数值重建，没有执行论文1,024次物理控制rollout，不能计作成功率复现。

ALTER 的矩阵步骤有独立数值核对：dense/low-rank 差约6.27e−13，残差约2.53e−14，广义特征路线与另一求解路线差约2.94e−10；这是小型代数子步骤，不是机器人或市场质量。[ROME 官方 compute_v.py](https://github.com/kmeng01/rome/blob/main/rome/compute_v.py)含 Adam/backward，最终闭式写入也不使全流程零梯度。

仓库已有 Looped WSP、ALTER、WeightCode/Pythia 复现与本轮新增结果分开记账。详细版本与实施边界见 `literature/README.md`。

## 四、六类模块与实际参数可表达性

| 模块 | 本轮实际证据 | 结论与剩余缺口 |
| --- | --- | --- |
| 状态表示 | E6费用列 `w1[:,3]` 为零；TRAIN存在 hidden/mask 相同而 teacher 最优动作不同的状态；Pocket A秩精确复核 | 固定读出不能区分相同表示。两E6见证teacher占用为0，尚不能推出正根价值损失 |
| First-Passage/Reset | 12张33×33导出表有限非负，最大行和误差约8.10e−14；Actor实际消费表 | raw改而表不重导出时forward不变；表合法性不是物理reset正确或最优性证明 |
| Call/Put | E6是STOP/数字提交对，Pocket是回答分类 | 尚缺金融标的、payoff、成本和执行动作映射；不能凭名称宣称金融双通道已修复 |
| Belief | 第四输出sigmoid和解析posterior不同；既有belief-only消融跨law收益方向反转 | 无独立真值的校准提升证据；147参数域不能任意修复posterior或终端方向 |
| Continuation Q | 同目标Direct/Adam、真实F64写回、原Actor、实际半径与回滚 | 代理解更准确仍未通过新测试；需对齐实际动作边界、占用和完整目标 |
| NDU | 完整PMF、pooled CVaR、inclusive calls；原J与严格分量门分别评价 | v5原J同样失败；当前目标尚未计全真实硬件、滑点、研究和执行成本 |

详尽逐源审阅见 `six_module_evidence/review.md`；REPAIR动作、GRU reset gate与物理触界后reset分别处理。

### 固定 decoder 的限制

原 terminal 分数为

\[
s_{\mathrm{STOP}}=0,\qquad s_{\mathrm{SUBMIT0}}=1-2p,
\qquad s_{\mathrm{SUBMIT1}}=2p-1.
\]

三者合法且机器p≠1/2时，总有一个SUBMIT严格高于STOP。只改continuation不能令STOP胜过它，亦不能任意换终端预测方向。增加同一147参数域的优化次数不解除这个约束。

### Pocket B-only：完整可行域

固定缓存的实际核为

\[
\ell_{ij}=\operatorname{RN}_{32}\bigl(\mathrm{BASE}_{ij}+\operatorname{RN}_{32}(T_iB_j)\bigr),
\]

两次舍入分别执行，不是FMA。PRICE32 ACT2输出字节保持给出B0词区间 `bc2381a5`–`bc238192`、B1 `3c238192`–`3c2381a5`，各20值，完整笛卡尔积为400对。

全部可行组合上，ACT40的class0−class1最小间隔仍为

\[
10329225/4096=2521.783447265625>0.
\]

全部动作不变，38/40行连输出字节也不变。独立主审以另一RN32实现核了64条紧边界及400×40排序，结论一致。在此固定缓存/guard下，B-only不能改善原始ACT40分类正确数；PRICE32不是价格预测收益。

### A 的精确实数几何

A读取前64个特征，72行中28列全零。PRICE矩阵P精确实数秩32，全部矩阵[P;C]秩36，故

\[
\dim\ker P=32,\quad\dim(\ker P\cap\ker C)=28,
\quad\operatorname{rank}(C|_{\ker P})=4.
\]

根分析以精确二进制有理数及素数域下界证明，独立复核计算两个非零精确整数子式，上下界相合。此结果仅刻画保持PRICE实数内积的设计；真实F32累加与舍入平台使它不等于完整字节可行域，也不保证预算内、有效或高收益候选。28个零列只对当前捕获成立。

## 五、五轮实验与直接编辑/训练对照

各轮保留全部原评分和失败门，没有看过test后替换selection。v3–v5协议在GitHub预注册、逐字回读后才执行。不同轮使用不同新世界；同轮以配对世界比较。

| 轮次 | 参数与对照 | 实际结果 |
| --- | --- | --- |
| v1 | 新增159维读出；同目标Direct/Adam4096；32/16/64 | Direct代理解更准确；选择调用门失败，双方按协议回退E6 |
| v2 | 159维域、四个预定调用影子价格；32/16/64 | 双方选同一程序，64个test世界全立即SUBMIT；调用减少而均值明显下降 |
| v3 | 原147参数；8个raw fit、24个selection choice、14个test arm；32/16/64 | selection通过，test都失败；Direct风险/调用失败，Adam均值/风险/调用均失败 |
| v4 | 原三偏置、五个固定γ；0梯度/teacher/拟合；16/64、8臂 | 选γ=1/64；有限图前缀与调用性质通过，均值失败，完整恢复 |
| v5 | 同五个程序，严格分量门与原全局J两合同；新16/64、9臂 | 两合同都选γ=1/64；两个law的均值与J下降，分别恢复 |

32/16/64表示TRAIN/selection/test的世界数。v4/v5不拟合，没有新增TRAIN阶段；开发选择依赖行为反馈。所有测试区间按完整世界的条件分布成组bootstrap，是pointwise区间，不保证多重比较的同时覆盖。

### 原147参数的核心比较

相同二次目标、ridge、实际信任半径、菜单与选择信息下，v3结果为：

| independent law，64新世界 | 均值收益 | pooled CVaR95损失 | inclusive calls | J |
| --- | ---: | ---: | ---: | ---: |
| 原E6 | 0.0876242437 | 1.1729344205 | 3.0579734383 | −0.2361890958 |
| Direct-selected | 0.0884215639 | 1.2145769722 | 3.8591981405 | −0.2538146606 |
| Adam-selected | 0.0874952396 | 1.2202788223 | 3.8680882933 | −0.2562553489 |

主要比较Direct−Adam的ΔJ为 **+0.0024406883**，配对95%区间 **[−0.0124248093,+0.0160162055]**，没有建立可靠优势。Direct−E6的ΔJ为−0.0176255648；均值略升，风险和调用同时上升。

四次Direct solver合计CPU 0.011101761秒，四次Adam4096为0.463866940秒；整个四阶段CPU为83.061052158秒。共享图构造、精确验证、行为测试和包装不能从成本中抹去，solver比值不是工作流或NDU倍数提升。

Direct实际保存参数的代理目标间隙约7.43e−15至1.04e−14，Adam约0.001969至0.002579。代理问题几乎精确求解而完整J仍下降，是本轮关键阴性结果。

test共342,396次原prediction，含2,304次不复用表示缓存的资格检查；统计单位仍是64个世界，不能计作342,396个独立样本或完整表示forward。独立只读审计重算代理界、147个LDL主元、12个保存修改、14臂双law指标与bootstrap，没有再拟合或执行Actor。两份研究staging恢复完整原gzip。

### 零拟合偏置程序与原全局J

v4/v5固定γ∈{1/1024,1/256,1/64,1/16,1/4}，只降低三个continuation偏置。如果实际保存Actor在有限图上满足“新策略继续时选择原continuation”，新路径成为原路径前缀，调用不会增加。相关图已逐状态检查；实数公共偏移不能替代机器first-argmax资格，近似平局反例也保留。

v4所选γ=1/64的independent ΔJ为−0.0116370244，95%区间[−0.0325542907,+0.0019667222]。调用少0.1260114287，均值也少0.0133446912，失败后完整恢复。较小γ的一个微小正test点值没有被事后选为新答案。

v5另行预注册只最大化原固定J的合同，以检验失败是否只是分量门过严。新selection让两合同选同一γ=1/64；主比较J-selected−strict-selected精确为0，区间[0,0]。这是相同checkpoint，不能推断两种选择算法总体等价。

| v5 independent law | 均值收益 | pooled CVaR95损失 | inclusive calls | J |
| --- | ---: | ---: | ---: | ---: |
| E6 | 0.0445811558 | 1.1758453748 | 3.0324320919 | −0.2797045089 |
| 共同选择 | 0.0337486678 | 1.1749744327 | 2.7643248845 | −0.2876381892 |
| 选择−E6 | −0.0108324879 | −0.0008709421 | −0.2681072074 | −0.0079336803 |

ΔJ的95%区间为[−0.0240127268,+0.0028163073]。learned law的ΔJ亦为负，−0.0092161235。费用从0.0454217728降到0.0413787341，终端收益却从0.0900029285降到0.0751274019；费用节省不足以抵消预测正确性的损失。

strict因mean失败，J合同因J失败；两个staging分别完整恢复。全部9臂、rawγ、PMF和失败决定保留。v5四阶段CPU31.952289275秒、wall32.664617161秒；独立主审核108个精确指标、64个bootstrap指标对比、9个checkpoint、两次恢复与完整输入输出链，0新增模型/世界/拟合。两种law都是有限模型，不是两个真实市场试验。

此处“下降”指给定新测试集的数值与合同决定；所列J区间跨0，不能扩张成总体必然退化的统计结论。两个模型law也仍共享部分观测confusion，independent不是所有机制相互独立或真实市场真值。各solver计时来自小型解析checkpoint，不能外推为当前约3.2亿参数基座的端到端性能。

### 归档的历史边界

v3的24个selection α候选都有原评分、完整edited SHA和范数收据，其中8个raw及4个selected/noprice checkpoint实际持久化；其他候选保留原rawδ×固定α的确定性写回recipe。v1/v2保存rawδ、非E6选择对应的selectedδ及全部α评分与门；v1双方都回退E6，不虚构对应selectedδ文件。归档没有把后来可重建的文件冒充当时单独落盘原件。

v1未留下v2/v3式外层RLIMIT/RSS回执；其包保存当时stdout、内部CPU、冻结runtime和报告，不追补历史资源证据。v2–v5的实际分阶段约束按各自原回执报告。

## 六、从解析正确到NDU改善需要跨过什么

本轮固定研究目标为

\[
J(\pi)=\mathbb E_\pi X-\tfrac14\operatorname{CVaR}_{0.95}(-X)
-\tfrac1{100}\mathbb E_\pi N,
\]

X扣除路径费用，N包含终止调用。先混合完整世界PMF，再计算CVaR；各世界CVaR的平均通常不是该目标。完整实际NDU还需真实硬件、研究、滑点与执行成本。

固定阈值支持目标为

\[
G_\eta(\pi)=\mathbb E X-\tfrac14\eta
-5\mathbb E[(-X-\eta)_+]-\tfrac1{100}\mathbb E N.
\]

有限分布中J(π)=maxηGη(π)。若η₀为基线最优阈值，提高Gη₀是提高J的充分条件，但不保证所有分量预算；任意固定η也没有基线最优的等式。

同一有限DAG、相同terminal/费用/law下，支持目标的差有精确分解：

\[
V^*(s_0)-V^\pi(s_0)
=\sum_s d_\pi(s)[V^*(s)-Q^*(s,\pi(s))].
\]

因此需要控制候选真实占用与动作差距。均匀分数残差更小，可能仍在重要状态选错；保存词、舍入、合法mask和first-argmax又有独立影响。teacher本身超调用预算时，更准确模仿它也不合格。影子调用价改变时还须保留相应价格修正项，不能直接把加价目标差当原J差。

真实参数变化按 `Fraction(saved)-Fraction(before)` 精确计算；先浮点相减会再舍入，可能错误放行半径。恢复必须使用before字节，`w+δ−δ`不保证原浮点字，更不保证完整gzip。数学推导、边界例与成本合同见 `NDU_EDITING_CONTRACT.zh.md`。

下一研究入口是限定可表达域、编译语义模块、对齐占用/动作边界、再以完整J选择。目前没有证据表明反复扩大同一B-only或三偏置搜索就能自动获得端到端改善。

## 七、HIA原生WSP子系统的实际完成层级

### 真实F32事务与Rust组合路径

48个实际输入角色、72行历史ACT2缓存进入受控事务。实际执行baseline72→patch→stage72→inverse→restored72：216次质量核及2次patch/inverse owned调用，另有4次native与4次Core准入。

baseline ACCEPT，stage因PRICE32 ACT2字节门失败而REJECT，inverse后ACCEPT；ACT40原始正确数没有改善。两个generation-1 lease释放、owner关闭、active/pending为0，完整9,988字节恢复。

Rust binary对应 `73e12d840c9c9a8c47661c0432483d820b01d010`，9个worker模块逐字对应已发布 `fbc389f659327aaa8bcc04b0be554a7fa1b19bae`，隔离入口另外封存。组合协议SHA256为 `5ed3187cd6ea6c22ae9c871fc399f0380a679849175b2a0b2c5a5e5fbf23c8ff`。218 owned+4 native准入真实完成，wall71.662945770秒。

冷controller沿用原client，同key改内容被拒绝，重放新增调用为0。独立审计核387个artifact、459条生命周期、123次MCP调用、651个源文件及原client/worker持久终态。inverse取自实际stage输出，完整文件恢复。

两次较早准备失败——单依赖文件缺失、旧binary路径消失——均在Core/native/owned调用前停止；恢复原摘要完全一致的私有副本后继续。首个审计因存在空WAL拒绝，原失败留存；另一只读审计只允许absent或0-byte WAL，immutable查询后核对DB/WAL/SHM完整bytes/SHA前后一致。原事务没有重跑，也不声称保存了inode不变证据。

### F64 P641与真实v3桥接

P641以整数编码校验和替换64位浮点字。18类资格覆盖实际147词、零修改、signed zero、错误长度/magic/count、保护坐标、重复/乱序、陈旧preimage、NaN/Inf及合法前缀后接非法记录的原子拒绝。36 Core+36 native准入和2次owned调用完成；34,592字节网络及172,222字节原gzip完整恢复。

真实v3 `direct_l2_a0.5` 候选另行桥接：HIA网络由host物化为与原已评估162,022字节候选完全相同的gzip后，才复用原负质量决定；风险/调用失败后，从实际stage缓冲区inverse，恢复完整原文件。桥接新增2 owned、2 native准入、2 Core准入，没有新增Actor或test世界。

F64字写回不等于原生F64神经推理：矩阵乘法、完整Actor、PMF、精确半径和gzip仍有host分工，F64 profile尚未与F32 Rust authority dispatch合并为通用生产接口。详见 `WSP_NATIVE_SUBSYSTEM_ARCHITECTURE.zh.md`。

### Agent与确定性执行层

Agent提出因果假设和编辑程序；执行层绑定完整before、dtype/形状、允许坐标、预算、源码依赖、资源和行为门。全部记录验证后写入，读取实际返回字节，失败按before恢复，保留候选与失败原因。

ACK丢失时保持原owner/profile/request/journal，读取原状态；UNKNOWN不换key重发。这个约束在相同稳定journal身份下成立，不是任意新建任务的全局一次性保证。当前是有实测支撑的HIA核心及混合编排系统，尚非完整Agent全部HIA自举。

## 八、资源与仍未闭合的依赖

优先检查了HeptaRuntime官方Colab/Kaggle。最近readiness为21:23:55：三个Colab均 `AUTH_KEYRING_LOCKED`，三个Kaggle均 `HTTP_ERROR`，ready为0；v3实际plan在科学执行前返回 `NO_READY_ACCOUNT`。v4/v5使用明确声明、科学源不变的本地fallback。没有绕过keyring，也没有把本地运行计成云执行成功。

v2–v5按原阶段保留单CPU affinity、CPU/墙钟/地址空间/文件大小的实测限制；v1资源证据边界见前文。HIA coordinator、worker与Rust clients分别受监督，不能把各自限制解释为全主机统一上限。实际成本按原CPU/wall记录，不以空挂20小时任务替代工作；未创建每小时续研自动化。

| 项目 | 当前状态 | 仍需的实际证据 |
| --- | --- | --- |
| Pocket当前checkpoint/base与训练状态 | 已核验，带时间与完整身份 | 后续变更按新身份读取 |
| B可行域、A实数秩 | 精确证明及独立复核完成 | A真实F32可行候选与新质量 |
| 五轮科学对照及失败恢复 | 完成，无可采用质量改善 | 新表示/decoder/占用假设；测试前固定新方案与数据 |
| F32 Rust→Worker→HIA | 本次历史缓存合同通过 | 完整模型、更广dtype、新数据资格 |
| F64字级核与v3桥接 | 各自固定合同通过 | F64算术、生产authority、完整推理与性能 |
| Pocket E5 | 定位完成，历史终态缺失 | 原订单终态/成交正证据和原reconciliation |
| 未来市场质量 | future observations为0 | 连续数据、时间窗口、执行一致性和未来验证 |
| Colab/Kaggle | 官方当前无ready账户 | 合法会话解锁/端点恢复后复核 |
| 全量HIA WSP与完整真实NDU | 未全部完成 | 全模型语义、真实费用、全程测量及可采用改善 |

没有把可恢复性通过写成收益通过，也没有把持续满20小时或所有blocker已闭合计为完成。生产模型未采用本轮失败候选。

## 九、代码与完整证据入口

研究源、五轮报告、协议、统计、数学合同和独立复核在 [hepta-private-ci/research/wsp_continuation_20261225_e044](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/main/research/wsp_continuation_20261225_e044)。

v3预注册 `61ff275323f68a5f520acc704f79b832ab46025c`、结果 `855ebf3181ba939eaaaecc7ef2339570c647a05d`；v4预注册 `6d5a8bf82d759059b71fd3bceec0faa4602bfeb6`、结果 `ff88c354ec42be65cb2ab6a09a0840f114e79f6a`；v5预注册 `eceb20bdfb8fd6fb28a9e9ff4ecc7a7746d30b0e`、结果 `918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9`。本综合报告、A复核和交付索引在同目录后续提交中发布，旧协议和结果保留。

Runtime实现与资格在 [hepta-runtime/codex/wsp-owned-close-20261225-3b67](https://github.com/TrillionniumFoundation/hepta-runtime/tree/codex/wsp-owned-close-20261225-3b67)。F64源及证据摘要提交为 `95a5c5acbc47d133c0db25b09b8899fade608117`；真实Rust组合资格38项源码/报告/索引已推至 `db7e9cb22f86c73449eb9b5f24919ee26f9e89d5`，远端完整manifest逐字回读一致。PR #734仍为open draft，分支推送不等于合并到生产main。

HeptaTrader的 [六分支诊断](https://github.com/TrillionniumFoundation/heptatrader/commit/a30c4dcde5282fdf09f7b50f6752e6f6858ff5fc) 与 [单次只读取证](https://github.com/TrillionniumFoundation/heptatrader/commit/51bb798efd594d556bd13e6ba0c64b165986656a) 已推main，现场部署边界如上。

Library完整工件名称、大小/SHA、包含范围及保存ID见同目录 `DELIVERY_INDEX.json`。索引覆盖v1–v3完整对照、v4/v5、F32/F64、最新Rust组合、A/B最小复核和Pocket现场包；保留失败记录、原始阶段与确切证据边界。
