# Hepta cell system：全仓审计与实际推进

运行状态更新：已发布工件可从GitHub恢复；ROG隧道目前离线，T8已完成单次实际运行和独立数值复核；Objective候选仍待新的标准Rust门。具体编译失败、缺失临时产物和推进记录见[RECOVERY_20261227.md](RECOVERY_20261227.md)。

2026-12-27，America/New_York。审计主线 `0de78184cdf6892155b0ca6e9b15789409c3c99c`；生产修复进入 main 的提交 `5856de889c00228937033eb31539485e67934990`；T5 在新数据生成前发布协议/源码的提交 `90a03492417982213b6230476bd33c8f20499831`。

最新工程候选与串行标准门见 [ENGINEERING_STATUS.zh-CN.md](validation/ENGINEERING_STATUS.zh-CN.md)。T8 结果已推送并读回 main `45e7328`；v5 准入清理与 ordinary-learning 宿主审计已交付；新增 Rust 标准门仍待实际执行。

## 判断与交付

**cell-based 可学习 agent system 是可行的研究方向，Hepta 已有重要运行基础。当前应以真实任务闭环检验分化、电路和递归改进；现有证据尚不支持已实现真正 RSI 或全面超越现有 agent。**

保留统一、backend-neutral 的 DecisionCell 生命周期，以七个功能族为初始接口，允许多种数值内核、私有状态与学习规则。HCSN 应优先作为时间内核候选，与仿射头、GRU/SSM、线性/混合注意力在相同任务和总预算下比较。当前没有足够证据把 HCSN 指定为所有模态、所有角色的唯一最佳干细胞。

框架的共享 encoder、prepare→infer→decide→commit、worker、预算、WAL、恢复、候选及迁移机制应保留。重构集中在角色/kernel/状态绑定、电路、学习控制面和真实 owner 的组合。完整分工报告均包含固定源码链接与具体开发出口：

- [ARCHITECTURE.md](review/ARCHITECTURE.md)：主线接线、实际运行、HIA、五层架构与缺口。
- [SEVEN_CELLS.md](review/SEVEN_CELLS.md)：七族、十一角色、每类现状与 HIA 开发计划、最新联合研究。
- [NEUROSCIENCE.md](review/NEUROSCIENCE.md)：19 项原始研究、逐类技术方案、可塑性与条件性提升判据。
- [INTEGRATION.md](review/INTEGRATION.md)：本轮生产修复、兼容性和验证范围。
- [BLOCKERS.json](BLOCKERS.json)：本轮完成项及系统目标的未闭合出口。

## 审计覆盖和版本

固定主线完整枚举 Git tree、读取 blob，记录路径、身份、大小和摘要；检索 UTF-8、无 NUL、大小不超过 4 MiB 的文本。覆盖与语义精读分开计量。

| 项目 | 数量 |
|---|---:|
| tracked entries | 21,357 |
| blob 总字节 | 350,204,981 |
| 扫描文本文件 | 20,864 |
| 扫描文本字节 | 230,500,869 |
| 二进制或超出文本阈值条目 | 493 |
| 相关文本命中 | 2,293 |
| 远端分支头快照 | 5,915 |

主要目录 codex-rs 10,423、research 7,895、tools 1,272、qualification 683。Rust 6,970、Python 2,625、Markdown 1,840、JSON 5,425、`.hia` 30、`.hiaasm` 1。这些计数不能转换成能力完成度或 HIA 迁移百分比。

清单见 [SUMMARY.json](inventory/SUMMARY.json)、[inventory.py](inventory.py)、[完整路径](inventory/TRACKED_FILES.jsonl.gz)、[相关文本](inventory/RELEVANT_TEXT.jsonl.gz)、[远端 heads](inventory/REMOTE_HEADS.tsv.gz)。全部 branch 历史没有逐行审阅或执行。重点精读 cell/agentd/runtime/plasticity/worker 链路及如下研究截面：

| 领域 | 冻结 SHA |
|---|---|
| main | `0de78184cdf6892155b0ca6e9b15789409c3c99c` |
| seven-cell robust credit | `7488adebb05bac1311e23cb5fd7c03a99655972e` |
| cell-system continuation | `42a5717d4c79f04160998724c8efb3b3eb366475` |
| cell-circuit utility | `fbf3d23e3d16394ffd75e7f087d4aaff8a7daeab` |
| cell-routing transfer | `e828ef331cb7d99a1d19146be0e1f9329294f345` |
| HIA native | `b093ccf241609d5dae11ee33e89462c1836b4de0` |

相关研究没有自动算作 main 已安装能力。main 最新 HCSN audit 的轨迹编辑、共享控制、两通道下降与云验证也已核对；一般深层信用、完整数值后端、多模态质量和总成本优势仍未成立。

## 两个真实接线缺口

1. 主线安装 product runner，但 codex-rs 未发现 `AgentdIntelligenceInvocationProviderV1` 实现或其配置方法的生产调用。canonical 需要 runner/provider 同时存在，半组合返回 `canonical_composition_required`。
2. `submit_parameter_plasticity_v1` 除定义外仅有生命周期测试调用。owner/façade 已有，真实 outcome→credit→candidate→evaluation→selected bundle→next-use 尚未进入普通请求。

应从真实 source/model/memory/NDU/learning owners 取得材料。测试 provider、自填摘要或删除拒绝条件不能代替接线。七族不是七套 LLM，十一角色不是十一种已训练能力；Communication 是横切契约。先闭合 MEM/PRED 垂直任务，再逐步开放更多角色可塑性。

## 本轮生产修复

空 signals 原来绕过 policy/profile 的 artifact/window 一致性检查，可能生成错误上下文的 NoChange/coverage。本轮增加六行生产 guard，保留数据格式和数值算法。原逻辑加新测试复现三项失败；修复后目标 crate **86/86 通过、0 skip**。两个 crate 共 80 个文件逐字节匹配，10 个真实依赖对齐 Cargo.lock。完整 workspace 首次在测试前被未缓存 crossterm Git patch 阻塞；86 项是明确隔离范围的真实 just→nextest。just fmt 与 diff check 通过。[验证记录](validation/generator_context/FINAL_VALIDATION.json)。

规模结果 validator 原接受 bool size、NaN/Infinity、字符串指标和负资源。修复后要求对象根、整数 size、有限数值、非负资源、整数 RSS/count，同时保留有符号 utility、小数时间/吞吐和任意大整数。**16 项测试通过**；原版 75 个失败子例、5 个错误保留。[验证记录](validation/scale_metrics/README.md)。

经 GitHub connector 带 expected SHA 非强制更新 main；命令行 Git push 缺少凭据的失败未被当成成功。

## 最新七细胞结果的独立复核

96 槽计费研究完成 96 槽、94 在 4 秒内，原时限门失败。最新八槽进程追踪的 8 主进程、16 冷恢复均启动学习测试二进制，配置中的 Codex CLI 启动数为 0。两机/恢复是真实进展，产品默认接入仍开放。

五期 38 站期中，HIA 条件切换对 M8 节约 106 点，严格降损 18/38，原门至少 19；五次上层选择器均为 guard，尚未生成新的改进器。

本轮独立程序从 8 个冻结整数输入复算 24 个比较，枚举 8、240、7,776、59,049 条路径，联合通过数全部为 0；四组有理数随机化和逐期界通过核对。[RESULT.json](season_review/RESULT.json)、[独立程序](season_review/verify_saved_season.py)。新增任务样本为 0。

若有限路径集合没有任何满足联合事件 A 的路径，则其上任意随机化也有 Pr(A)=0。期望指标达标不能推出单次交付联合通过。需改变事前信息、候选表达或动作粒度，并在新的未来窗口冻结检验。

## T4：原协议 NDU 实验完成

源 `42a5717d` 的冻结 T4v2 原样执行：24 任务族、每族 12 训练世界、4 规则、48 更新、2 参数。96 个 fit 完成保存后，才生成每族 32 个评估世界。已知有限模型的二状态/二动作递归效用为

\[
V_t(s)=c_t(s)+\beta z_t(s)+\gamma z_t(s)^2,\qquad
z_t(s)=\mathbb E_{\pi,P}V_{t+1}(s').
\]

其中 beta=0.6、gamma=±0.15，奖励和终值绝对值不超过 0.2。原协议的 |V|≤1 成立；本轮独立推导加强为 |V|≤2/3、局部延续导数 k=beta+2 gamma z∈[2/5,4/5]，固定策略 Bellman 映射在该区间是至多 4/5 的 sup 范数压缩。这是 value recursion 的性质，不是参数学习全局收敛或 RSI 稳定性。

前向信用权重按 alpha_next(s')=sum(alpha(s) k(s) pi(a|s) P(s'|s,a)) 传播，结合直接策略导数得到精确梯度。独立实现未导入实验代码，复核全部 55,296 个训练 world 计算、18 个有理数恒等式、所有曲线和评估分数。

本轮 local child exit=0，CPU 26.238 秒、wall 71.036 秒；9,216 次真实 HIA Q32 更新、0 oracle 不符，18,432 行 intent/return 全部配对、0 悬空。源码锁 14 文件和 ELF 全部一致。forward、gradient、评价仍是 Python binary64；新增 Agentd adoption=0。

| 方法 | 平均评估 NDU | 平均增益 | 改善/恶化族数 |
|---|---:|---:|---:|
| recursive | -0.004018001 | 0.020813766 | 24/0 |
| fixed_discount | -0.004646732 | 0.020185035 | 24/0 |
| unit | 0.047429790 | 0.072261556 | 24/0 |
| shared_broadcast | -0.013786017 | 0.011045750 | 23/1 |

精确递归对 fixed_discount 13 胜 11 负，对 shared_broadcast 24 胜，对 unit 24 负。单位传播初始化梯度范数是 exact 的 3.384–4.721 倍、中位 3.959，方向余弦均值 0.9976；48 步路径长度均值分别为 unit 0.821245、exact 0.225336。相同 LR 并未匹配实际更新幅度。

广播是 exact 梯度的正交投影 h=(g0+g1)(1,1)/2，g·h=(g0+g1)^2/2≥0。它从零初值沿相同 box 和相同 delta 始终保持 theta0=theta1，因此是参数绑定、容量受限的控制；24 胜不能解释成纯信用机制胜利。它先算 exact 梯度再平均，也不是只获得一个全局奖励的低成本方法。

完整原始归档、结果、独立程序与复核见 [t4/local](t4/local)。历史 v1 云运行的外层超时、未取回工件、native 调用数未知仍保留；本次本地完成与之后的同源云复算单独记账。

## T5：固定提议幅度后的新任务检验

T5 先于执行发布源码/协议，使用新的 24 族、相同训练规模、32 个后生成评估世界。先对训练世界求平均梯度，再按其 maxabs 归一化；非零方向投影前 L∞ native 提议半径精确为 1/32，所有臂同样记录实际更新后训练目标。

源文件结束后再次核对，变化数 0。local child exit=0，CPU 32.119 秒、wall 64.755 秒；9,216 次 native 更新、0 不一致，所有 intent 均完成。精确/固定/单位三臂的所有族相对初值改善；广播 23 改善、1 恶化。

| 方法 | 平均评估 NDU | 平均增益 | 实际训练下降步数 |
|---|---:|---:|---:|
| recursive | 0.051663440 | 0.084394091 | 0 |
| fixed_discount | 0.051662534 | 0.084393186 | 0 |
| unit | 0.051977631 | 0.084708282 | 0 |
| shared_broadcast | 0.027813718 | 0.060544369 | 55 |

| 对照 | exact 胜/负/平 | exact−对照平均差 |
|---|---:|---:|
| fixed_discount | 5/10/9 | 0.000000906 |
| shared_broadcast | 12/8/4 | 0.023849722 |
| unit | 6/9/9 | -0.000314191 |

T5 的三个 untied 臂接近，支持步长尺度必须控制的解释。T5 同时换了 seeds、归一化和学习率，不能将跨 T4/T5 的差值当成单因素因果估计。匹配的是投影前 L∞ 半径，不是 L2、投影后位移或完整 FLOPs。所有臂一阶内积未为负，但广播有 55 次实际训练下降，显示固定有限步仍会过冲。全部负结果保留。

### 一步 Q32 与投影界

S=2^32、eta=1/32。当前 image 和 wrapper 对实际浮点归一化方向 d 实现

\[
\widehat\delta_i=S^{-1}\operatorname{trunc}\big(\operatorname{RN}(S d_i)/32\big),\qquad
|\widehat\delta_i-d_i/32|\le63/(64S)<1/S.
\]

非零 maxabs 归一化有一个坐标为 ±1，其 native 更新精确为 ±1/32；小坐标量化为零不破坏此误差界。同一 Q32 box 投影不放大误差。这不是 48 步终点误差界，也不是任意 Q32 乘法链通用结论。

设真实梯度 g，alpha=eta/||g||∞，实际误差 ||e||2≤r，s=projection(theta+alpha g+e)−theta。若目标梯度 L-Lipschitz，则

\[
J(\theta+s)-J(\theta)\ge(1/\alpha-L/2)\|s\|_2^2-(r/\alpha)\|s\|_2.
\]

alpha L<2 且 ||s||2>r/(1−alpha L/2) 时可推出正改进。这是条件性一步结论；两套浮点梯度一致并不能单独给出共同舍入误差的严格上界。完整推导与审查见 [t5/MATHEMATICAL_REVIEW.md](t5/MATHEMATICAL_REVIEW.md)，协议/源码与实际结果见 [t5](t5)。

## 接下来以哪些出口推进

1. 七族→十一角色→kernel/weights/state ABI→owner/effect 统一绑定，保留旧 V1 持久语义。
2. 一条真实 MEM/PRED 普通请求：真实 encoder/来源/outcome→信用→候选→独立评价→实际采用/拒绝→cold-next-use；保留 never、exact-memory、冻结 parent。
3. 精确 HIA 更新核接 batch ABI 和原 worker/owner，计入编码、学习、评价、IPC、恢复完整成本；随后扩展完整 HCSN 数值后端。
4. 同节点及通信预算比较固定/学习路由、随机重连、关键边删除，以干预后的任务收益识别有用 circuit。
5. 分布持续变化时同时测新任务可学性、旧任务保留、参数干扰和回退，再扩大可塑角色范围。
6. 固定父代 P 与改进器 I 做 2×2 交换，对照不更新、reset、固定更新、同预算展开搜索；跨后继代及新任务族，检验 I 是否提高未来改进效率。

净收益扣除预先定义的计算、读取、通信、失败和恢复成本。研究附录给出新鲜独立有界配对样本的 Hoeffding 下置信界及跨代误接受预算；它约束指定分布上的有限候选选择，不能推出所有任务、无限代数或无上限提升。

本轮推进是实际代码、推导、实验与提交。没有创建按小时续研任务，也没有把长任务运行时间当作研究完成或把未通过的门改成通过。

## 图与复现

![All retained family outcomes](figures/ndu_credit_comparison.png)

[SVG](figures/ndu_credit_comparison.svg)、[源值](figures/SOURCE_VALUES.json)、[绘图程序](plot_results.py)。左右面板使用不同任务族，不能把面板均值差当作单因素干预效果。

T4 源码在 t4/source；其原始 tar.gz 保留 source lock、输入、曲线和 native journal。T5 原始 tar.gz 保留本轮全部输入、曲线和日志，源码在 t5 与 t4/source，受 SOURCE_LOCK 绑定。T5 可用 `python3 -B t5/run_bounded.py /tmp/new-owned-T5-attempt` 运行一次新尝试；输出目录必须不存在。复现属于新执行，原始记录须保留。

## HeptaRuntime / Colab 实际复算

同源 T4v2 已通过 HeptaRuntime 在新分配、仅属于本任务的 Colab CPU runtime 执行一次，exit 0；96 fits、9,216 次 native 更新、18,432 个 intent/return；CPU 29.098 秒、wall 96.923 秒。原工件取回后，13 项独立比较全部通过：训练/评估输入、曲线、96 fits 和全部科学结果精确匹配本地执行，无浮点容差。只排除了实际耗时与已经分别核验的 journal 时间戳/字节摘要。

最终状态 COLLECTED、runtime/kernel 已释放，缺失工件 0；allocation/kernel/run/release 均各一次。先前账户 busy 的 plan 拒绝保留，未重复未知执行。Kaggle 本轮 readiness 仍为 HTTP_ERROR。此复算增加执行证据，不增加独立任务族。

[云报告](t4/colab/CLOUD_REPLICATION_REPORT.md)、[完整比较](t4/colab/LOCAL_CLOUD_COMPARISON.json)、[公开生命周期](t4/colab/OWNED_COLAB_RECEIPT.json)、[原始工件](t4/colab/hepta_t4_artifacts.tar.gz)。仅发布审阅后的公开投影，原账户/session/path 记录单独保留。

## T5 独立复核补充

[独立复核](t5/local/REVIEW.md)从 GitHub 冻结 commit 核对18个文件，并独立重算96 fits、4608曲线、9216调用、18432日志事件。原始梯度最大误差1.11e-16，归一化方向4.44e-16，训练/评估值2.78e-17；无悬空intent或oracle不符。

所有4608个提议均精确满足 native L∞=1/32，但投影实际改变 recursive/fixed/unit/broadcast 的600/601/610/840个坐标。与fixed、unit的9个平局全部来自同一个Q32边界角点，因此不能解释为规则数学等价。

广播55次训练下降全部来自275001、275005、275024三个族，轨迹形成严格的两个Q32状态交替，最后五步仍重复；共同参数分别在−0.15625与−0.1875、+0.15625与+0.1875、+0.84375与+0.8125之间往返。追加相同迭代不会消除该确定性二周期。后续方法研究需预声明、只依据训练目标的缩步/回溯并计入额外评价成本；旧结果和不利终点完整保留。

## 标准工作区测试入口已补齐

在 main@90a0349 的完整工作区，原生 `just test -p codex-hepta-plasticity --locked --retries 0` 新鲜执行 exit0，**86/86通过，0失败、0跳过**，耗时111.18秒（含依赖获取与编译）。Cargo正常取得5个锁定Git依赖，包括原阻塞的crossterm；289个清单、配置和相关源码文件前后完全一致。没有改清单、锁文件或网络安全控制。

先前 isolated86通过、最初缺依赖失败和一次Git CLI证书诊断失败均保留；它们没有被当作本轮标准入口的成功证据。现在该目标crate的标准workspace门已闭合，仍不代表全仓所有测试套件通过。[最终记录](validation/generator_workspace/FINAL_VALIDATION.json)、[运行记录](validation/generator_workspace/WORKSPACE_RUN.json)、[JUnit](validation/generator_workspace/workspace.junit.xml)。

## T6 预声明：训练内回溯消除接受状态二周期

[T6 协议](t6/PROTOCOL.json)、[方法推导](t6/METHOD.md)和[源码锁](t6/SOURCE_LOCK.json)在新族数据生成前固定。两个 tied-policy 臂使用共同最多48候选预算：固定提议步长与区间Armijo回溯；拒绝保持原状态并将下一步永久减半，接受不重置步幅，零实际更新停止并保留unused预算。所有候选均计入native调用和评价成本。

新24族276001–276024、每族12训练/32后生成评估世界；旧三个循环族仅用已保存训练数据做回归，比较原T5固定48步终点，不计成新任务。上限4896次native调用。向外区间运算验证真实训练改善大于精确十进制1e-12，并满足固定Armijo条件；接受路径因此不能返回旧参数，但不保证新任务评估占优。

此节记录执行前方案，实际结果以随后独立保存的T6结果为准。[复核与复现](REPRODUCE.md)提供T4/T5原始目录布局与只读核验命令。

## T6 已执行并完成独立高精度复核

执行前提交为 `9f1ae4287ce04762858634d5551618aa94c6cfb4`，24 个锁定文件全部保持原样。一轮实际执行 exit 0，CPU 19.713378 秒、wall 36.579516 秒；51 fits、1,560 个候选、3,120 次 native 调用及 6,240 个配对日志事件。1,438 个候选接受、122 个拒绝、888 个候选额度未消费。所有拒绝、投影零更新和额外评价成本保留。

| 原 T5 循环族 | 候选／接受／拒绝 | 比原第 48 步终点的训练增益 | 本次停止原因 |
|---|---:|---:|---|
| 275001 | 35／7／28 | +1.94714082717e-6 | 最小 Q32 步长仍拒绝 |
| 275005 | 37／9／28 | +3.93510663743e-7 | 最小 Q32 步长仍拒绝 |
| 275024 | 48／30／18 | +1.75447201644e-5 | 48 候选预算耗尽 |

三条回归共接受 46 步，全部具有严格训练改善；接受态重复、二周期和接受后下降均为 0。74 个拒绝候选中有 30 个实际训练下降，全部留痕计费。这关闭的是这三个已知旧回归的接受态循环机制：有实际进展，并非全程 hold。当前停止原因不能解释成精确驻点或全局最优。

**新 24 族两臂全部持平，完整参数路径也相同。** 每族接受 29 步后在第 30 个候选发生投影零更新，两臂均到同侧约 ±0.9 边界；adaptive 未发生步长减半。这批新族没有激活回溯差异。两臂平均 assessment gain 都为 0.06425565869012705，23 族改善、1 族退化；族 **276012 为 −0.006317950852662062**。训练单调性没有保证新世界表现单调，实验没有显示 adaptive 的新任务优势。

独立审查使用另写的 80 位 Decimal 向下／向上区间与按动作展开的 forward dual differentiation，没有导入原 evaluator 或 interval 实现。881 个唯一状态、11,175 项保存区间包含检查，以及 1,438 个接受候选的严格 Armijo/floor 判据全部通过。该总数含固定臂恰好满足判据的 696 步；adaptive 实际接受 742 步（新族 696、旧回归 46）。独立整数 oracle 复算 3,120 个 native 返回全部一致。主审查 CPU 19.662014 秒／wall 63.498280 秒，补充账目审查 CPU 0.259937 秒／wall 0.749986 秒，单独记录且没有训练或 native 调用。

[实际结果](t6/RESULTS.zh-CN.md)、[独立复核](t6/local/independent/hepta-cell-222d-t6-results-review.md)、[高精度端点及全量检查](t6/local/independent/hepta-cell-222d-t6-results-review.json)、[原始归档及逐文件身份](t6/local/MANIFEST.json)。原始曲线包含所有候选和拒绝，冻结源码、T4/T5 结果及不利终点均未修改。

![Three retained cycle regressions](figures/t6_cycle_regressions.png)

[SVG](figures/t6_cycle_regressions.svg)、[绘图源值](figures/T6_SOURCE_VALUES.json)、[绘图程序](plot_cycle_regressions.py)。三个面板都是明确重用旧训练输入的机制回归，不是新的独立能力任务。

## T6 保存端点的驻点诊断与全域最优值余量

在原始 T6 结果保存之后，另行冻结预算并完成了静态数学研究。研究对象始终是三个旧族的既有训练输入、精确保存的 binary64 系数，以及共同参数 `t=theta0=theta1` 的一维策略。没有生成新世界、训练新参数或调用 native image，原始停止事件保持不变。

三个保存端点的导数都严格非零，且向正确方向移动一个 Q32 格仍有正增益。因此它们不是精确驻点，也不是一格邻步意义的局部最优点。独立二阶区间 AD 先取得局部根与曲率严格界，再以确定性的有理数二分覆盖整个允许区间 `[-3865470566/2^32,3865470566/2^32]`。全部最终叶区间的二阶导数上界严格小于零，证明三个目标在整个区间严格凹，各有唯一连续全域极大点。

| 旧族 | 全域区间求值／最终叶数 | 全域二阶导数的向外放宽界 | 保存端点到连续全域最大值的余量上界 |
|---|---:|---:|---:|
| 275001 | 1,023／512 | [-0.006718774, -0.001379538] | 3.4270e-13 |
| 275005 | 1,023／512 | [-0.003587562, -0.0000558757] | 4.2213e-13 |
| 275024 | 129／65 | [-0.075455950, -0.0000392586] | 5.5607e-13 |

三个全域余量均严格小于原规则的精确 `1e-12` utility floor。这证明：保持同一训练目标、参数绑定与接受精度时，区间内任何 Q32 候选都无法从这些保存端点取得足以接受的增益。增加候选预算或单独改变提议步长都不能解决这一点。它同时解释了为什么“最小步拒绝”“预算耗尽”“非零一阶残差”和“余量小于接受精度”可以同时成立。

全域分析实际使用 2,175 次区间求值、26,100 次保存 world 求值，CPU 102.052995 秒、wall 230.314832 秒，低于事前的 4,096 次／49,152 次与 CPU 300 秒／wall 400 秒上限。初始局部诊断及统一一次收紧的 462 次区间／点求值另行记账。独立复核对全部全域节点、精确分区覆盖、二分树关系、根及余量身份完成 14,206 项断言；局部数学和代数复核另有 170 项检查。

完整原始结果、运行程序、冻结计划、局部研究与独立审查在 [t6/static_math/README.md](t6/static_math/README.md)。全域 JSON 以确定性 gzip 保存，解压后 SHA256 为 `7a48c4aa8ca35b8b916c9c90b8f60b26ba19a06882d5a7dd7580c751a2f0fc6c`。这项全域结论只覆盖三个旧训练目标的一维绑定策略；不扩展为独立两参数、评估目标、真实 Agent 或 RSI 的结论。新 24 族全部持平及族 276012 的评估退化完整保留。

### 可移植的全叶复核

新增只读 CLI 已在另一目录的冻结源码副本上完成实际验证：重新计算 1,089 个最终叶区间及 66 个端点／局部查询，总计 1,155 次查询、13,860 次保存 world 求值。40,266 项断言与 3,360 项保存包围检查通过，CPU 62.349109 秒、wall 101.869195 秒；三个分别损坏曲率、覆盖和输入绑定的负例均在模型求值前拒绝。原结果和原求解程序未修改。运行记录、源码和完整复算结果在 [portable](t6/static_math/portable)，命令见 [REPRODUCE.md](REPRODUCE.md#recompute-the-saved-global-proof-partition)。这项复算是实现者的运行验证，独立数学审查另行保存，不重复计算为独立实验样本。

## T7 事前方案：内部峰值与相同接受门

[T7](t7/README.md)在生成新数据前规定完整 24 目录族与三个对照：固定步无条件接受、固定步使用同一接受门、自适应步使用同一接受门。解析构造保证峰值在内部并与粗步长网格分离，主比较专门检验缩步的作用。每个 fit 最多 48 个候选，总计最多 6,912 次 native 调用；全部拟合完成并保存后才生成评估世界。

独立事前审查核对 35 个锁定源、37 个 payload 成员、18 个源 AST、精确模板生成、导入布局和固定有理数界，360 项检查通过。审查中发现的逐 fit 保存、云端事后清单身份与重入覆盖问题已在数据生成前修复。旧 T4/T5/T6 结果保持原样。这里记录事前方案；随后完成的实际结果单独保存在下节。

## T7 实际完成：缩步作用可分辨，额外成本必须计入

源冻结提交为 `d03960646fbb1b00f2a7a54b13c453dc74e1c603`。
优先检查的 Colab/Kaggle 资源未能取得，最终只有一次本地受限执行：72 fits、
2,229 候选、4,458 次真实 HIA Q32 调用；exit 0、无超时、35 源未变。
原 runner 记录 child CPU 31.852348 秒、外层 wall 32.326832 秒。
全部资源拒绝、真实原始数据和来源说明见 [T7 local](t7/local/README.md)。

| 方法 | 接受／拒绝 | 实际 native 调用 | fit CPU 秒 | 平均 assessment 增益 |
|---|---:|---:|---:|---:|
| 固定步、无门 | 1,152／0 | 2,304 | 16.329904 | 9.187117238123e-7 |
| 固定步、同门 | 176／24 | 400 | 2.993008 | 9.227956767197e-7 |
| 缩步、同门 | 205／672 | 1,754 | 11.933067 | 9.235647076788e-7 |

24 族全部触发拒绝后以更小步长继续接受；相对固定门的训练严格改善全部成立，
相对两个对照的 assessment 都为 24 胜、0 负、0 平。主比较平均差值为
`7.69030959085464e-10`，同时使用固定门 4.385 倍 native 调用。
固定无门保留 496 次接受后下降和 960 次接受态二周期命中；两种门控方法接受态
下降／重复／二周期均为 0。所有不利结果和实际成本完整保存。

独立 80 位向外算术复核通过 409,008 项断言、9,300 项区间包含、全部候选和
4,458 个整数 oracle；补充 53,496 个整数类型检查也通过，绑定同一原始归档。
数值检查 CPU 12.269438 秒，类型检查另计 0.086096 秒；没有重新拟合或调用 native。
24 个终点的导数区间仍都排除零，最后一格也仍有小于 floor 的严格改善。
因此停止不能改称精确驻点或网格最优。计算量更低的停止规则需要单独证明和检验。

![T7 complete catalog effects and actual cost](figures/t7_precision_and_cost.png)

[完整独立审查](t7/local/review/hepta-cell-222d-t7-results-review.md)、
[绘图源值](figures/T7_SOURCE_VALUES.json)、[只读复现](REPRODUCE.md#independently-recheck-the-saved-t7-result)。
T7 支持的是已知有限模型、一维绑定策略、三点 jitter 目录内的步长机制；
它没有关闭真实任务质量、生产采用、七细胞分化、完整 HIA 训练或 RSI 的系统出口。


## T8 在线停止规则：执行前冻结

T8 在原回溯中加入经过严格曲率界验证的在线停止：仅当 `(1-alpha)^2 M^2/(2 mu) < 1e-12`、alpha=1/4 时提前结束；不能证明或恰好等于门槛时继续原规则。事前固定278001–278024、三臂72fits、12训练/32后生成评估世界，最多48候选；核心10文件及10依赖与原ROG准确一致，新固定预检0world/fit/native。原ROG14个文件仍离线缺失，新预检/封装单列，没有伪造原时间。本次提交科学执行次数0。下一步单次受限执行将检查Q32终点、接受路径、候选前缀和被省略的拒绝后缀，并计入曲率、guard、日志和收尾总成本。该catalog仍是构造有限模型，非新真实任务族。

[协议](t8/PROTOCOL.json)、[方法](t8/METHOD.md)、[源码锁](t8/SOURCE_LOCK.json)、[恢复清单](t8/recovery/PRIMARY_PUBLICATION_MANIFEST.json)、[资源选择](t8/recovery/PRIMARY_RESOURCE_SELECTION.json)。

## Objective/Prompt 候选的当前标准门

第三轮c8实际编译并选择331项：296通过、35失败，另有6项原有默认ignored。失败观察为30个Unix socket路径过长、3个缺真实codex CLI、1个过期fixture在预期检查前被WAL拒绝、1个未确定原因的mock零请求。完整第三轮raw/JUnit仍在离线ROG，当前交付只保留其身份、缓存响应和解析观察。新3bb候选仅将过期fixture observed_at移到deadline前1ms，保留deadline、断言、真实AuthBus/WAL。完整17文件源码、patch、身份和驱动已保存，尚未Rust复验或激活生产。下一标准门仍用真实CLI build、短私有TMPDIR和原just test/fix/fmt，逐项核对9个必跑测试；不改依赖、sandbox/network条件或原aggregate门。

[候选交付](validation/canonical_objective/recovered_candidate/README.md)、[来源与测试绑定](validation/canonical_objective/recovered_candidate/SOURCE_TEST_BINDING.json)。


## T8 已执行：原回溯成本下降且接受路径保持

执行前freeze为60366fd8c451991e185c54c8b2bdc4eb9c125439。一轮受限child完成72fits、1,340候选、2,680次真实native，0oracle不符、0源码变化；全部24组Q32终点和完整接受序列与原回溯一致，独立核验逐位验证候选前缀与被略拒绝后缀。

|方法|Native调用|完整fit CPU秒|完整fit wall秒|
|---|---:|---:|---:|
|原回溯|1,750|21.825731|65.535213|
|在线guard回溯|530|7.173113|23.468311|
|固定门|400|5.023136|16.756365|

计入曲率证明、首次helper导入、逐guard、所有fit内持久化和最终guard关闭后，guard比原回溯native/CPU/wall分别降低69.71%/67.13%/64.19%，24组逐组成本都下降。独立核验包括720层曲率、289次guard、1,056个world系数、2,680次整数返回和3,072个评估评分引用，异常0。

固定门仍便宜：guard平均评估增益仅比它多约7.662e-10，同时多42.80%CPU。原回溯与guard评估逐组相同。实验仍是同一构造有限模型目录；没有新增真实任务族、Agentd生产采用或RSI结论。

[完整T8结果与证明入口](t8/RESULTS.zh-CN.md)、[独立详报](t8/local/independent/REVIEW.md)、[原始归档和清单](t8/local/MANIFEST.json)、[无重复计费的成本边界](t8/local/FINALIZATION.json)。原科学attempt仅一次，独立复核没有新增fit/native；归档和发布尾部未测窗口单列。

![T8 measured native and complete-fit costs](t8/figures/t8_online_guard_cost.png)


## T8 精确跨主机复现预注册

同一冻结 T8 云脚本的 Colab CPU 复现协议已保存于 `validation/T8_colab_replication/preexecution/`。本次保持所有种子、72 次拟合、数值源码和原生代码字节不变，另行登记唯一资源请求。该检查点只有源码与协议冻结，尚未分配或运行。主实验结果及固定门更便宜的对照保留；跨主机执行成功与成本仍待实际证据。
