# Hepta Weight-Space Programming：真实检查点与原生执行研究

日期：2026-12-21；用户时区 America/New_York。本文区分设备观察、历史结果、此次新增执行和仍需完成的工作。各项结论只依赖已绑定的真实模型、数据及数值语义。

本版汇总时点：2026-12-21 06:20:48 EST（11:20:48 UTC）。新增阶段优先说明本版变化，历史步骤保留各自时点与成本。六文件Rust最终矩阵和真实artifact控制器未完成。

当前接续状态：同目标B49两臂均被原保护门拒绝。Laya同条件外域排除任意≤4位置的23/31个原错误行，全部768位置仍排除12/31。Q147原保护线段的RN32存储像已排除；126单安全动作组的旧固定乘子未判定。完整196维HIA R4的76例功能资格及两份真实历史参数互操作均通过独审。旧七文件Rust两nextest与release通过、两Clippy失败；六文件两Clippy和跨度审计通过，最终八门运行中。pocket4 05:28受限盘点仍无所选候选完成后的可用未来窗口。

## 本版新增的实际结果与未完成边界

### Laya：扩大可编辑位置后，仍能排除哪些修复

原分析把第一层增量限制在前四个输出位置。现在保留相同父模型、输入、保存hidden、anchor、bias、上游表示和原预算，只放松可编辑位置。对任意位置集合R，margin改善外界为

\[
U_R=r_3D+\tfrac54r_1K(\|v_R\|+r_3).
\]

父读出按完整base+BA计算。只根据读出系数绝对值排序、同值按位置排序，最大的四个位置为454、467、298、456；该选择不读取标签。其范数上包络为0.15168130736968036，原前四位置为0.005990270720262528；全部768位置为0.4164375763285399。

| 第一层允许位置外域 | 各层原预算条件排除 | 加入原全局预算条件排除 | 全局界未判定 |
|---|---:|---:|---:|
| 原位置0–3，复用旧结果 | 31/31 | 31/31 | 0/31 |
| 系数最大的四位置 | 14/31 | 23/31 | 8/31 |
| 全768位置的宽松外域 | 1/31 | 12/31 | 19/31 |

四个最大系数给出所有`|R|≤4`的最大子向量范数，而上界对此范数单调。因此23行排除覆盖任意不超过四个位置，不限于上述四位置。全部768外域进一步放松rank和可编辑行限制；其12行排除是相同预算与误差条件下更广的结论。未判定的行没有因此获得可行性或实际修复证明。

这一计算仍使用名义ε=τ=0，未建立任意native/F32算术下的统一误差界；rounded-merged gate也没有等同于精确未合并effective球。全局ACT参考范数来自原源码零B初始化，而非新采集。新增1,537个F32字解码、768个BA乘积、324个平方根包络及固定256区间的支持界，CPU0.162615229秒；独立有符号整数IEEE解码和不同平方根算法复核CPU0.171104473秒。0模型、0候选、0训练、0预算变更。[完整方法、实际结果及独审](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/627cc4d077fe1d90a06672feaabc5c08cb3058ee/qualification/wsp_laya_bound_20261221_4f65/row_support_20261221)。

![Laya编辑位置与条件排除范围](Hepta_Laya_Row_Support_Readiness_20261221_4f65.svg)

### pocket4：05:28 EST未来输入和候选身份复核

一次受限只读盘点覆盖四个指定输入根，最大深度2；两个较大的目录分别在1,500条处截断，历史离线目录读到248条，现有forward试验目录读到13条。它不是全盘不存在未来数据的证明。扫描CPU0.035360042秒、wall0.045003938秒，0报价取值、0模型、0标签、0服务修改。

候选文件内的candidate_id与原CPU审计一致，目录名不是candidate_id。候选完成时间为纽约11月4日17:17:07.075；readiness中的最新报价时间仍为11月3日23:59:12.990，早于候选完成。所选readiness保持0可用、24不可用和`HOLD_NEW_FUSION_WINDOW`，forward seed为零。该窗口不能作为独立未来质量评价；历史离线数据目录需另核内容和原合同，不能改名充当未来数据。[受限盘点与身份汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/627cc4d077fe1d90a06672feaabc5c08cb3058ee/qualification/wsp_laya_bound_20261221_4f65/row_support_20261221/SOURCE_READINESS_PUBLIC.json)。

### Q147：原保护线段的RN32存储像也被排除

新阶段覆盖原闭区间I上的理想线段，以及预先声明的顺序F64计算`RN(t) → RN(q1−q0) → RN(t64*d64) → RN(q0+p64)`，随后RN32与原F32盒裁剪。逐坐标有向界形成包含这些存储结果的笛卡尔外域。对同一gid196，SUBMIT_0相对唯一安全WAIT的精确实数存储分差下界为

\[
\frac{23628200554986626174165275}{2475880078570760549798248448}
\approx0.009543354203417786>0.
\]

因此该区间的上述存储像也不能实现安全动作。结论不覆盖区间外参数通过舍入映入保护域的可能性，不排除完整Q147域，也不把精确存储分差当作NumPy/BLAS原生argmax保证。原46686保护、147盒与完整196维R4继续保留。

新增147坐标、884个有向F64界、588个区间乘积、294个RN32端点、49个支持项；父子CPU0.269107385秒，独审CPU0.041705941秒。0候选、0模型、0head、0argmax、0DP、0新增优势、0求解。[存储像证明与独审](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9018f5d699dff7746be416b2fb6a274eb033ab8a/qualification/wsp_e6_stored_line_rn32_20261221)。

### Q147：126个单安全动作组的固定乘子未能判定

从完整安全集合取126个只剩一个安全动作的共享输入组，覆盖179个状态。与所有合法竞争动作比较产生479行：377个活跃线性行、102个常量行，其中300行要求严格次序。这是冻结逐状态、双law非负R3优势修复族的必要子系统；其他38个多安全动作组尚未在其中选择目标。原13165活跃保护、完整46686数值合同、原147盒和完整196维R4均保留。

N0只复用旧保存对偶的固定非负乘子及已核聚合向量，不重新寻乘子。盒、球和固定分裂三个支持界均没有产生严格矛盾。结果为`FIXED_SAVED_MULTIPLIER_NOT_PROVEN`，既不是可行证明，也不是不可行证明，没有生成候选。

作者新增11,123个系数乘积、377个RHS及支持界；父子CPU2.035086432秒，其中worker1.8171691秒。独审以逐行方法另做21,266个系数乘积和377个RHS，全部147系数和三个界精确一致，CPU1.204664298秒；乘积计数差异来自块化与逐行实现。旧约240万乘积未重放，0求解、0模型、0参数范数、0候选。N1正在准备一次必要SOCP及精确后验的完整合同，尚未实际求解。[N0原件与独审](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fc7cf5bc3bd24454f112dde9c02299bcf9f9e5a0/qualification/wsp_e6_singleton126_necessary_20261221)。

### HIA：完整196维R4的76例功能资格和两份真实参数

纯HIA将全部392个有限F64原字按2^-1074尺度精确解码，以66个u64保留平方和，整数阈值为`1<<2152`。实现含8个函数、700个操作；HIA35,669字节，ELF50,936字节。32个有效例含19个球内、13个球外，44个结构拒绝例，总计76次native调用均符合固定完整输出。没有以浮点近似范数判断R4。

唯一功能运行完成1次汇编、顶层与wrapper合计2次机器码发射、1次链接、1次ELF加载；父子CPU1.331142秒、wall1.643624042秒。独立后验核527个原pin、208个实际输出pin、76份完整输出及228条FENV记录，CPU0.120190345秒。该功能运行的guard/input不变性来自worker逐字断言，没有伪称保存了未保存的完整guard buffer。0模型、0训练、0候选。

05:50:27 EST的真实互操作固定原R完整196维作为几何中心，分别输入原R3的Q147加原F64 B49，以及已有e6的F32精确F64 lift加同一B49。R3未做RN32，B49没有遗漏，也没有替换成几何中心的B49。两个完整head摘要分别为`1470ad6ed720942cf0b86b33cedbd85d17a73fb561ff21eaf82143e8b24fac5d`和`97999769775dcd1eb7c37e498500bcaf377a12d472343be36c718dc8124060c8`。

该阶段1次ELF加载、2次native调用，两个2048字节输出均与保存精确标量一致。12个完整guarded缓冲区前后镜像共36,096字节均保全并通过独审。父子CPU0.534945秒、wall0.541372277秒，独审CPU0.089974966秒。实际阶段0新模型JSON解析、0新host范数、0新候选、0Actor/DP；准备阶段的2次JSON解析、392个head字提取与147个lift核对单列。几何通过不改变e6原有价值拒绝。[真实两点互操作及完整证据](https://github.com/TrillionniumFoundation/hepta-runtime/tree/285493065a23ac6dd5e54193cc827e3f08872f4b/experiments/weight/hia_full196_r4_actual_artifact_interop_20261221)。

### 工程矩阵：旧七文件终态与新六文件的当前边界

旧七文件完整八门已自然结束：format、两check、两nextest和release通过，两种严格Clippy失败。all-features nextest为2,938通过、47 skipped；no-default为2,893通过、35 skipped。release的CPU1289.533191秒、wall823.077345秒；完整矩阵子CPU3417.39421秒、parent CPU7.313837537秒、wall5704.451304秒。前版手工抄录的no-default日志摘要已更正为`e2203956854009a132940b4cbfb60ae6a3ce76f049f274a87a6b92aa5532bc91`；原日志和原RESULT未改变。

四文件修订矩阵发现example `weight_cohort_hia_owner`的大型enum警告后，由root明确停止。nextest实际1,097/2,938已运行：1,096通过、1个SIGTERM，47 skipped、1,841未运行；取消终态、完整日志和cgroup清理均保留。第五文件将该example的Patch请求放入Box并在dispatch解引用，两种严格Clippy随后自然失败，定位另一example `weight_cohort_research_owner`同类问题。

第六文件以相同方式修复后，两种原严格Clippy均通过。另一次`--force-warn`审计得到3个唯一完整源码跨度、6条重复target发射，均属于已声明的两个large_enum和一个type_complexity，没有新增未声明跨度。这明确了兼容处理的覆盖范围，没有把原模块的结构性问题称为消除。六文件预检子CPU150.359425秒、parent CPU1.123270092秒、wall97.917748365秒，核心八文件串联SHA仍为`63724ac4a1af735bad4280d2143364716f7b486a5e1380d3c62486ac42fffc02`。

最终六文件八门以独立key及固定原命令执行，protocol SHA为`2be1b5bc98d9f392bbf63ff726c6335bd126ce5d0f82c8b60ce31defe0a24e49`。本版已观察前三门format、check-all、Clippy-all通过，nextest-all运行中，其余未完成。单线程、0重试、未设置RUST_MIN_STACK，没有继承旧源码的测试通过数。六文件修订尚未发布为通过全部工程门的版本。

### 正在接通的真实artifact事务

真实R3/e6应走既有`weight_gzip_f64_*` literal owner；通用F32 cohort不适用。新控制器分别固定几何原R、恢复原件R3、已有目标e6。投影必须产生已有e6的147个F32原字，再核完整196维R4、e6旧46686保护、原owner source-step和完整gzip身份；最后读取已绑定fixed177的负质量结果，显式恢复完整R3。

R3仅为历史恢复原件，其理想活跃保护有2条失败，不能因恢复成功而晋升。SavedPolicyIdentity绑定旧13452动作schema，不等于fixed177价值门。本阶段为控制器组合事务，尚不是owner内原子的NDU验证/回滚API。正常路径预计4次native：投影、R4、patch、restore各1；移至desktop须另做6次固定合成host资格。新控制器尚未实际执行，不能与已完成的合成桥接、76例资格或两点R4互操作混记。

### 同目标B49末点的完整价值比较准备

直接法与Adam的两个既存末点仍被原保护拒绝。下一步只检查能否把原BP4及这两个末点绑定到同一完整joint-policy-v1模型结构，再在同一177世界、同一两个保存law上比较实际价值。已找到历史BP4摘要与共同非network摘要的来源记录，仍需逐字核验。不得直接假设R3 hidden适用于这些模型；不得把冻结learned law宣称为候选自身新估计的law；全部177世界仍为已曝光支持。当前阶段没有运行新的Actor、DP、训练或候选选择。


## 1. 主要判断

Hepta 适合发展“代理提出可检验机制假设、解析程序生成受约束参数、HIA 执行、完整回读、全局价值决定是否保留”的 WSP 系统。最新公开研究已经提供新组合能力安装和程序跨检查点复用的正面证据；本次实际检查则发现了四个具体问题：

- pocket4 多次观察只见训练守护进程，未发现实际训练 worker；01:53:47 EST内存资源准入已恢复，02:25 EST查明上游执行恢复校验失败、行情工具 socket 缺失，24/24输入 readiness 仍失败。
- B49 的先前 CE 对照曾出现789个回退。随后完成的公平区间目标对照中，直接法修复3个、回退52个，Adam修复2个、回退47个；共同的平均损失下降仍未保住原保护行为。
- PRICE原前四位置条件排除31/31；任意≤4位置条件排除23/31，全部768位置外域条件排除12/31，均保留原误差和预算条件。
- Q147的平均值改善掩盖了两个law合计227个不安全动作切换，以及原根不可达状态中的损失；已严格证明，在冻结表示、B49及原保护/预算内，恰好回退227点且保留其余e6动作的完整目标表无共享参数解。

运行时已真实执行完整 subject 的 MCP 回读。第一版纯 HIA 最近 F32 盒投影完成39次调用；后续F64中心与原dyadic128半径扩展另完成44次调用，保留独立证据，未将两版执行混计。局部算子正确、参数几何可行和闭环 NDU 改善是不同验收项。

![实际 B49 行为与 PRICE 联合必要界](Hepta_WSP_Key_Findings_20261221_4f65.svg)

## 2. pocket4 实际模型与训练状态

纽约时间 2026-12-21 00:18–00:28 的只读观察表明，trainer/evaluator 属于 `historical_training.resident_resource_guard`，未见实际训练 worker。source readiness 为 `STALE_HOLD_HEARTBEAT`，24/24 probes 为 `INPUT_UNAVAILABLE`，涉及历史跨度、报价新鲜度和端点/路径覆盖。资源准入为 `admit_new_worker=false`，原因 `HOST_FULL_MEMORY_PSI_PRESSURE`。

观察到 116 个候选目录，最新完成候选来自 2026-11-04，仍为 `REQUIRES_INDEPENDENT_FUTURE_EVALUATION`。其历史 64 个 PRICE 更新和 80 个 ACT-only 更新不算本次新训练，也没有独立确认它已成为 live incumbent。这些是该窗口的状态，不能扩展成所有过去时段的训练历史。

**资源刷新：01:53:47 EST（06:53:47 UTC）**，trainer 的新 admission 已为 `admit_new_worker=true`、`reasons=[]`，full PSI avg60=0.0，可用内存约9.06 GiB。此刻内存门已恢复；仍只匹配到相同 trainer/evaluator/readiness 守护进程，三项服务 active/running，未匹配到实际训练 worker。最新 readiness 仍为24/24 `INPUT_UNAVAILABLE`，三个输入原因和 `latest_source_quote_ms=1793768352990` 保持；候选目录数仍116，所比较的目录名称和mtime未变。刷新没有重读权重或重新计算643 MB基座哈希。evaluator 的 admission 文件时间仍是旧值，不用于代表即时资源状态。

### 02:25 EST 的数据供给根因

采集和健康服务显示 active，仍持续产生新 segment；但有效报价时间停在11月3–4日。02:22的当前段只有50条 `SOCKET_CONNECT_FAILED`，相邻两个已结束的30分钟段各362条同类失败、零QUOTE。readiness的近期报价列表为空，24个probe均为 `INPUT_UNAVAILABLE`，不是有效行情进入后被逐行格式检查排除。

02:25:08 EST的只读核对发现 `$XDG_RUNTIME_DIR/heptatrader/tools.sock` 缺失，feed与collector的运行目录均为 `/run/user/1000`。`execution.service` 在重启恢复检查处以6/NOTCONFIGURED退出，日志反复出现 `IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`；随后 gateway 报 `TOOL_GATEWAY_EXECUTION_EVENT_READINESS_TIMEOUT:connect failed` 并以7重启。短暂 active 是重启过程中的状态，不能作为端点健康证据。

已经确认的链路为：执行恢复校验失败 → gateway 等待超时 → socket 缺失 → FAILURE-only采集 → 训练输入不可用。02:25阶段尚未核清具体恢复事件及实际二进制身份，后续只读进展如下；诊断完成不等于服务恢复。[02:25供给链原件与逐项来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/04aa98801fa9d1977ff93042b608167d9a7ea111/qualification/wsp_laya_bound_20261221_4f65/supply_chain_0225_EST/Pocket4_Data_Supply_Root_Cause_20261221_0225_EST_ZH.md)。

### 04:04–04:32 EST 的实际发布包与完整账本核对

04:04:05 EST读取当前部署文件，`hepta-ib-executiond`为5,832,328字节，SHA256 `b18eb6e57e421803442927c0f81312d13bf5c13423f50dfd3b38c753e29b3370`；实际字节数和摘要与发布清单一致。清单声明源码为`9682ccade08f936c1ffe48952e3036d06244a684`，profile为`ib-paper`。这建立了实际文件到发布清单的对应关系，尚不构成从干净源码独立重建出同一二进制的证明。build-info中的历史授权字段仅是构建元数据，不用于判断当前账户或服务权限。

04:29:13 EST确认实际配置的状态目录和账本位置。04:32:25 EST执行一次受限只读扫描，稳定保留完整53,092,563字节、47,519条JSON记录的账本；读取前后inode、长度和mtime一致，完整SHA256为`1ca0aac88a70ba36cac799b2e6b91805f2a08ab2debc5cf0682a8048a04a2e80`。192字节的HFXR1恢复检查点校验和及内部余额关系通过，检查点SHA256为`d8cd76d6474bd318bbc30b7be80399fbb017f58cd8ec755bb9f942b17e57b447`。原操作员基线凭据未读取。

全部账本中有12条事件晚于检查点，其中仅5条落入该版本的外汇恢复范围：订单意图、发送尝试、broker接受、已发送、`PreSubmitted`状态各一条。它们属于同一笔EUR/USD订单，实际事件时间为纽约2026-11-03 17:32:00–17:32:02；没有成交执行事件，也没有符合该恢复分支要求的零成交取消事件。其余7条是连接或数据农场状态通知。

独立源码级复核现已完成：提交和接受的全部真实关联谓词通过；accepted记录的correlation为空在该分支允许，且accepted比sent早1毫秒，符合源码时间条件。唯一`PreSubmitted`不是合格取消终态，0执行事件无法填充`completedOrders`。因此最终`accepted && !completedOrders.contains(order) && !zeroFillCancellations.contains(order)`分支准确返回`IB_FX_CASH_RESTART_CATCHUP_EXECUTION_INVALID`，未到达恢复基线交换步骤。独立报告SHA256 `32b43485e39ab990216b67ea32608d7e6439b158aacc53747e176baa0c5ca5c5`，CPU0.002854889秒、wall0.002853106秒；只复核保存的5行及源码谓词，完整账本选择范围继承已固定的扫描与索引，没有重放生产程序。缺少历史终结证据不意味着可以推定今日真实成交为零、伪造取消或前移检查点。[所核对的历史恢复源码](https://github.com/TrillionniumFoundation/heptatrader/blob/9682ccade08f936c1ffe48952e3036d06244a684/HeptaTrade/execution/ib_paper_fx_cash_restart_catchup.cpp)。

扫描CPU0.716750054秒、wall0.721158703秒；含打包的总CPU0.766679593秒、wall0.774698136秒，前者已包含在后者中。私有压缩包1,922,467字节、7成员，SHA256 `f563f04ee2887884d39a55279db00ba667d786e1f025e40de34c06319eb5af59`，传输后逐成员及解压后的完整账本摘要均已核对。上述观察没有发起报价、broker或socket请求，没有改变服务、财务检查点、模型或训练状态。

| 对象 | 真实结构与大小 | SHA256 |
|---|---|---|
| Laya 基座 | 170 张量；321,908,998 个存储元素，含 3 个 temperature buffer；643,835,514 字节 | `9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204` |
| parent adapter | 4 个 F32 张量、2,313 参数字；9,572 字节 | `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| 最新完成 candidate adapter | 6 个 F32 张量、2,379 参数字；9,988 字节 | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |

基座属于固定 revision 的 `convaiinnovations/laya-multilingual`，encoder 为 mmBERT/ModernBERT，隐藏维 768、22 个 encoder 层，后接两个 Transformer head 层。六个 adapter 张量是 `scorer.1`、`scorer.3`、`act_head.2` 三对 A/B，不能映射成六个显式 Hepta Neuron 模块。

PRICE 路径为 encoder/head → marker gather → LayerNorm → scorer.1 → GELU → scorer.3 → mask。ACT 使用 `h[:,0]` 与 PRICE 置信度统计，输出 ACT/ESCALATE。`detach()` 阻断梯度，但保留 PRICE 数值对 ACT 的依赖。ACT/ESCALATE 不能直接解释为 BUY/SELL 或 Call/Put。

完整映射与证据见[pocket4 诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/56b25b746cbca6b51c487d4213891f31bfe9af86/qualification/wsp_laya_bound_20261221_4f65/Pocket4_Actual_Weights_Diagnosis_20261221_ZH.md)。643 MB 基座完成身份核验；私包包含本次需要的真实权重和激活，没有声称复制了整个基座。

## 3. 最新文献与已完成的公开方法复现

下表外部数字为作者报告。本仓的真实重放另列，不能与文献结论混为本次实证。

| 研究 | 对本任务的证据和启示 |
|---|---|
| [Sparks of WSP](https://rikiyat.github.io/blog/weight-space-programming/) 与[原始日志](https://github.com/RikiyaT/lm_understand-logs/blob/main/exp8_math/README.md) | Qwen 数学提升主要消除循环。50 次请求可以携带大批样本，编辑器推理和全部前向成本必须计入。 |
| [WeightCode v2](https://arxiv.org/html/2611.25476v2) | SCAN 新组合 0%→99.8%，新 pickup 动作 0%→98.4%；跨检查点重新计算编辑的程序优于固定 patch 搬运。 |
| [WSP vs GRPO](https://arxiv.org/html/2612.25872v1) | 五模型、四任务中，已能解析输出的 20 种设置，显著内容改善为 WSP 1 种、GRPO 12 种；结论限定于该 LLM 实验，同评估不等于同预算。 |
| [AstraForge v2](https://arxiv.org/html/2612.21586v2) | 规则构造与逐轮诊断有多任务控制收益；全任务平均分准入仍允许单任务退化，诊断 episode 也不包含全部选择成本。 |
| [WSP Standard Library](https://arxiv.org/html/2612.22773v1) 与 [iWSP](https://arxiv.org/html/2611.18114v1) | 可复用代数与透明程序适合 HIA；无 BP 不等于无拟合、无反馈搜索或无评价成本。 |
| [Vision repair v2](https://arxiv.org/html/2611.28781v2) 与 [Edits Without Abilities](https://arxiv.org/abs/2611.39858) | 输入变差可能被误判成模型缺陷；局部输出修复不自动补出缺失能力。需完好模型负对照和真实闭环输出。 |

[REA](https://github.com/morluto/rea) 是 Reverse Engineer Anything 调查框架，可借鉴检查、证据、假设、操作、验证流程，没有将其误称为现成的神经权重优化器。完整 19 项来源、版本和成本见[一手文献报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f1c46d8bdb0e2fee59143994ad148b1f6065c53/qualification/wsp_primary_source_audit_20261221_4f65/Hepta_WSP_Primary_Source_Audit_20261221_ZH.md)。

### WeightCode 九臂真实复现的去重

本仓 12 月 18 日已完成官方固定程序重放。此次核对作者最新 HEAD、程序、child 和测试集身份，均与旧执行一致，故没有重跑。803,975 参数的模型只改 257 个标量；新组合从 0/2,568 提高到 2,563/2,568，旧命令保持 996/1,000。

| 固定臂 | 新命令正确 | 旧命令正确 |
|---|---:|---:|
| 原模型 | 0/2,568 | 996/1,000 |
| 完整公开程序 | 2,563/2,568 | 996/1,000 |
| 只改 embedding | 0/2,568 | 996/1,000 |
| 只改 head 权重与 bias | 683/2,568 | 996/1,000 |
| embedding 与 head 权重、去 bias | 0/2,568 | 996/1,000 |
| 反向完整编辑 | 0/2,568 | 996/1,000 |
| 随机 seed0 | 0/2,568 | 996/1,000 |
| 随机 seed1 | 9/2,568 | 996/1,000 |
| 随机 seed2 | 634/2,568 | 971/1,000 |

随机臂保持同位置、同范数。seed2 的目标改善同时损坏 25 个旧例，说明旧能力门不可省略。九臂共 72 次 forward、32,112 序列、265.803 秒；公开程序编辑另约 220.613 秒，均不包含最初编辑器搜索和基座训练。历史编辑器为 Claude Opus 5.5，因此这是固定程序独立重放，不是本次 GPT 重新发现编辑，也没有新增充分训练比较。[全部冻结结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_weightcode_scan_20261218_6016)。

## 4. B49：真实 Adam 对照、存储修复与退化定位

本次固定 2,271 个训练状态、49 个 Belief 参数，使用手写解析 CE 梯度完成 Adam1000 和 1,001 次损失计算；CE 从 1.202651324 降至 1.119541633。它不是新增的 PyTorch autograd 实验。连续参数满足 η=1/2，但普通 RN32 存储后最大位移为 `16777217/33554432 = 1/2 + 2^-25`。原候选在实际 head 调用前被拒绝，失败完整保留。

确定性存储修复采用

\[
L_i=\operatorname{ceil}_{F32}(p_i-\eta),\quad
U_i=\operatorname{floor}_{F32}(p_i+\eta),\quad
q_i=\operatorname{clip}(\operatorname{RN32}(\theta_i),L_i,U_i).
\]

父点保证可行格点非空，q 是盒内最近可存储值。符号零、次正规数、指数边界和 ties-to-even 均有明确位语义。此结论不包含盒与球交集的最近性。完整 196 维、相对独立参考 R 的 R4 门另行精确检查。

第二候选只修正 7 个存储字，无新训练、损失或搜索。其最大位移精确为 1/2；完整平方距离为 `3058636715047836780533/295147905179352825856 < 16`。独立复核完成 526 个解码/roundtrip、2,625 个 RN32 比较和 2,630 个局部格点投影查询。

| 对象 | 2,288 状态正确数 | 修复 / 回退 | 判定 |
|---|---:|---:|---|
| BP4 基线 | 2,267 | — | 保留 |
| 历史 SAME50 直接编辑 | 2,186 | 5 / 86 | 原保护失败；本次未重跑 |
| Adam1000 普通存储 | 未调用实际 head | — | RN32 盒越界拒绝 |
| 同一 θ64 的确定性存储修复 | 1,481 | 3 / 789 | 几何通过，791 个保护状态失败，拒绝晋级 |

本次合计 1,000 次更新、2 个候选、4,576 次实际 head；worker CPU 6.040753 秒、worker wall 6.207389 秒。child 总 CPU 6.342800 秒已经包含 worker，不重复相加。历史直接编辑针对 50 个状态，Adam 优化 2,271 状态 CE，不能称同目标、同数据的充分训练消融。2,288 状态全部已曝光，没有新 OOS/NDU 结论。[完整协议与成本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3f1c46d8bdb0e2fee59143994ad148b1f6065c53/qualification/wsp_b49_adam_f32box_actual_20261221_4f65/README_ZH.md)。

这个小型 B49 head 的 1,000 步训练本身约 3.03 秒 wall。因此当前没有测出“免 BP 就比训练更便宜”的普遍结论，Agent 的诊断与发现成本也不能省略。这里更直接的计算价值是提前识别不可行参数域、错误目标和持久化问题，并复用经过验证的参数程序。

789 个回退中，763 个是正确 continuation 动作 1/2/3 被终端 4/5 替代，26 个是两个终端方向互换；终端选择从 911 增至 1,687。固定 Q0..3、令 s=2p−1 时，终端分数为 −s 和 s，CE 分母含 `C+2cosh(s)`。共享 B49 的平均损失下降不会自动保住微小动作 margin。这是已保存输出和解析式支持的耦合通路，不是唯一坏神经元定位。

### 原共享 B49 障碍及真正同目标比较

历史 Protected2271 已确认单状态允许区间均非空、2,271 个 H 原字均不同，随后仍得到共享 B49 的精确排除结果：固定 Q/H、原目标与 η=1/2 时，理想模型及指定 native 实现无法同时满足全部要求，甚至不需要加入 R4。该结论不自动覆盖全部 NumPy 执行域。[原共享排除与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/521b5886a30f86fbc4421a8a25f7c7c1c526a285/qualification/wsp_current_checkpoint_study_20261218_6016/Hepta_B49_Eta_Box_Exclusion_Without_Radius_20261220_ZH.md)。

为补齐比较公平性，已完成两臂使用同一H、同一2,271条原保存区间、同一B49盒与完整196维R4、同一末点存储规则的真实对照。两臂均优化：

\[
J(b)=\frac1{2\cdot2271}\sum_i
\bigl([\ell_i-h_i^Tb]_+^2+[h_i^Tb-u_i]_+^2\bigr).
\]

直接臂固定一次Clarabel QP+SOC，4,591个变量、9,232行约束，33次迭代返回数值`Solved`，未据此声明精确最优。训练臂固定1,000步真实CPU F64 Torch backward/Adam，学习率0.001、betas=(0.9,0.999)、eps=1e-8，无weight decay，foreach/fused均关闭。只比较各自最终点，不选最佳中间点、不重启或二次修复。两臂使用相同RN32与保守区间规则，实际均零裁剪；全部非B参数保持原字。完整196维R4均通过。

| 指标 | 原BP4 | 直接QP+SOC | 真实autograd/Adam1000 |
|---|---:|---:|---:|
| 同一精确区间目标J | 4.0338247326e-5 | 6.1745825691e-6 | 8.0626802203e-6 |
| 相对原点目标下降 | — | 84.69298% | 80.01232% |
| 2,288状态正确数 | 2,267 | 2,218 | 2,222 |
| 2,271保护状态正确数 | 2,267 | 2,216 | 2,221 |
| 修复 / 新增退化 | — | 3 / 52 | 2 / 47 |
| 保护失败数 | 4 | 55 | 50 |
| 原SAME50正确数 | 46 | 36 | 36 |
| 其余17状态正确数 | 0 | 2 | 1 |
| 完整196维距离平方 | 0.01061321599 | 4.18510307499 | 1.00067776714 |
| 质量门 | 原比较基线 | 拒绝 | 拒绝 |

直接法的J比Adam低23.41774%，但实际正确动作少4个；两者都通过几何门，仍因行为保护失败被拒绝。平均平方违约目标可在状态之间重新分配损失，不能代替逐状态保护。这次结果补齐了同输入、同域、同目标的比较，也明确当前目标仍不够。两臂没有产生已获准晋级的新策略，17个外围状态和全部2,288状态均已曝光，不能标成OOS。

![同一目标下降与行为保护的分离](Hepta_B49_Matched_Loss_And_Behavior_20261221_4f65.svg)

实际工作合计：1次求解器调用、1,000次autograd backward与更新、1,001次训练代理目标forward、2,000次投影范数检查、98个RN32查询，以及三份参数共6,864次实际head计算。独立后验从原IEEE字重新完成6,813个目标行点积、333,837次整数乘积，并核对98个舍入结果和196个相邻值；没有重跑head、优化器或训练。

直接臂完整子进程CPU1.985767秒、阶段wall2.086899065秒；其中数值及持久化阶段CPU1.474099973秒、wall1.527225625秒，求解器自报1.447489694秒。Adam臂完整子进程CPU8.832237秒、wall9.070756954秒；数值与trace阶段CPU3.270664183秒、wall3.429956312秒。共同验证子进程CPU2.000488秒。三个子进程合计CPU12.818492秒，加互不重叠的父进程CPU8.244961658秒，共21.063453658秒；从入口到终态wall22.311973750秒。独立后验CPU0.374732199秒、wall0.378554121秒另列。上述成本不含方法发现、安装、准备或编辑器推理，不构成通用等FLOP或等wall加速结论。

唯一执行的结果、固定依赖、逐行原件和完整失败判定已保存并发布；协议SHA256为`0891d3c0c94882e7e0e81e2e6dca2b7057d20ae507f84ea759d4ea0627f732d2`，标量比较SHA256为`f07ba6c3242bc8d0109117e67b923dccf61099836a152e5fdee7cd7047395b5b`。[实际对照与独立后验](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c1c6e7c7af9ef8d42796aff7fd420640620d586f)。

## 5. PRICE 两层联合可达性必要界

原 32 个训练捕获上，父与历史 child 的 raw PRICE 均为 1/32 正确。历史 24 臂 direct/PGD 实验也未改变正确数，本次没有重复执行。新增工作保留了第一层只允许改变前四个输出行的真实位置约束；父读出在这四个分量上的范数仅约 0.00599027。

设两层 effective 增量范数为 r1、r3，真类和固定竞争类的保存输入为 x_y、x_c，hidden 为 h_y、h_c。令

\[
K^2=\|x_y\|^2+\|x_c\|^2+2|x_y^Tx_c|,\qquad D=\|h_y-h_c\|.
\]

由共享矩阵 Frobenius 界与 GELU 全局导数界 5/4，margin 可改善量满足外界

\[
U(r_1,r_3)=r_3D+\tfrac54r_1K(\|v_{0:4}\|+r_3).
\]

两个 rank2 BA 的差可达 rank4，推导没有误用 rank2 增量假设。放松因子可实现性形成更乐观的外域，保留实际位置和名义预算。

| 预算 | 排除原错误行 | 最小负 margin 余量 |
|---|---:|---:|
| 各层相对预算 0.005 | 31/31 | 0.09387097766 |
| 再加入全局相对预算 0.0025 | 31/31 | 0.11993704746 |

全局球以预定 256 个范数区间覆盖。新增计算约 1.105 秒，独立审查约 2.77 秒，核验 149 个输入条目、32 行身份和全部区间；均为零模型、零梯度、零候选。

**这是有明确误差条件的必要界。** 保存 hidden 对理想父 GELU 的误差范数和记为 ε，候选 native margin 算术误差记为 τ，上界还须加入 `(‖v‖+r3max)ε+τ`。本次计算了容忍量，没有给出任意 F32 因子和任意 GPU 核的统一误差证明。rounded-merged admission 也不自动等于精确未合并 effective 球。全局紧化另依赖源码推导的 ACT 父参考，单独逐层结果不依赖这一点。

结论提示重新审视表示、编辑位置或预算合同，而不是重复同域优化；不能扩展为全模型或全部训练不可能。[精确证明和独立复核](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/56b25b746cbca6b51c487d4213891f31bfe9af86/qualification/wsp_laya_bound_20261221_4f65)。

## 6. Q147 完整占用归因与修复要求

原 e6 与 R3 的 Actor/value 执行已经完成。本次复用保存的实际分数、动作和值，在 177 个世界、76,984 状态和两条冻结 law 上执行新的占用递推，精确验证

\[
V_{e6}(r)-V_{R3}(r)=\sum_s d_{e6}(r,s)A_{R3}(s,\pi_{e6}(s)).
\]

占用权重沿原冻结图及其价值语义定义。354 次新占用递推、307,936 个保存值 Bellman 行、153,968 个局部恒等式、153,968 个流守恒方程和 354 个根恒等式全部精确通过。CPU 10.683945 秒、wall 30.886122 秒，零新 Actor、argmax、价值 DP、训练或权重候选。

| 支持 / law | 根增 / 平 / 降 | 负值状态 | 平均根值差 |
|---|---:|---:|---:|
| IID / independent | 21 / 37 / 6 | 318 | +0.04463398 |
| IID / learned | 22 / 37 / 5 | 312 | +0.04517538 |
| OOD / independent | 5 / 59 / 0 | 128 | +0.01641126 |
| OOD / learned | 5 / 59 / 0 | 128 | +0.01693016 |

11 个负根/law 各由一个到达的不安全切换完整解释，没有正贡献抵消。IID31:20 尤为明显：保存 Q 认为 READ 比 WAIT 好约 0.00005156，真实一步优势却为 −0.11886472 / −0.13644411，两 law 下占用都为 1。

e6 改变 979 个状态的动作。两 law 各有 225 个负优势切换，交集 223，**并集 227**。在“保留 e6 动作或恢复 R3 动作”的抽象二选一族内，恢复这 227 点是满足全状态双 law 逐点优势门的最少动作回退，剩余 752 个动作变化可在该抽象表中保留。它不证明共享 Q147/F32 权重可实现，也不证明最小参数编辑或最大 NDU。

OOD 每条 law 的 128 个负值状态从其原根均不可达，根值门因此漏掉这些损失。改变策略会改变可达区域，不能只修原来可达的 9/8 个坏节点后沿用旧占用结论。

对这个固定有限图，227点修复表还有一项具体保证。令 B 为两 law 的负优势集合并集，在 B 上选 R3 动作，在其余状态选 e6 动作，则每个状态、每条 law 的参考优势均非负：回退点的 R3 自身优势为零，保留点的 e6 优势由 B 的定义非负。将这张新策略表代入同一性能差恒等式，新的占用权重仍非负，因此每个状态的价值都不低于 R3。这同时涵盖新策略后来到达的状态。该推论采用[既有参考优势理论](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a185b38e6c9b59c9c451638eaa6b07588addcb6b/qualification/wsp_reference_advantage_q147_20261220_4e1f_r1/01_reference_advantage/PROOF_AND_SCOPE_ZH.md)，当前缺口是共享参数及其实际存储/运算能否实现这张表；完成该实现检查后才能把抽象策略保证传递给候选模型。

安全 action compiler 与性能差恒等式已有历史实现。本次增量是完整占用、不同 law 的实际负集合、不可达损失量化和 227 条要求；95 条非严格、132 条严格后分数条件由原 tie 规则导出，不能当作参数可行性。177 世界已曝光，Fresh6 本次未读。[完整结果、证明与代码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/d99e8090647297a716b7ea8889ae07c7b848efdb/qualification/wsp_e6_saved_occupancy_20261221)。

### 共享输入的目标一致性预检

新增 Phase A 将所有 76,984 个状态的完整目标动作编译为 212,182 个合法动作比较，其中 139,227 个严格比较；227 个坏点本身需要 874 个比较，其中 508 个严格。原 49 世界的动作、原 11 条正概率路径、46,686 条旧保护条件、147 维盒和完整 R4 均保留。父 CPU 3.642619 秒，结果 SHA256 `e5d037a3b2e1e1fc95286a897ec178cc99918c724bc3da86c662d26779214984`。

Phase B 在原保存输入旁按同一次调用的 H48 原始字、合法动作 mask 和固定 terminal 原始字分组，得到 **48,139 个完整决策输入组**。R3 与 e6 各自的动作一致性冲突均为零；拟定目标冲突也为零。整组闭包恰为原 227 个回退，额外回退为零；与原 49 世界保护动作冲突为零。父 CPU 0.733184 秒，结果 SHA256 `93805159b86515eda5cfe96187ca6a222c58592ec078babf857e76d9480362fe`。

这排除了同一输入被要求输出不同动作的直接矛盾，仍不是 147 个共享参数在盒、R4 和实际 F32 算术下可实现全部目标的充分条件。两阶段均没有新 Actor、价值 DP、argmax、权重求解或盲样本访问。完整组键及状态映射的19,058,465字节包已保存在Library，SHA256 `68e91d1bf1690bbe5487f4b26f809c37b6aa52384238c13789de5d165b18335e`；它不包含另存远端的全部Actor原件。接续的预算化共享参数求解单独记录，不能回写为上述预检的一部分。两阶段源码及结果已发布于 [daf70a13](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/daf70a139e809293b5b021335f9a27356099f17d/qualification/wsp_e6_full_input_preflight_20261221)。

### 原始中心、预算与共享求解范围

独立恢复并核对原 `SHARED_PARAMETERS` 后发现，外盒的真正中心是原 full196 parent 的 Q147；R3 的 q0 是另一组参考参数。两组147个数逐坐标均不相同，且各自均没有一个数可精确表示为 F32。固定 B49 也全部是需要保留的原 F64 值。因而不能用 q0 代替外盒中心，也不能先将中心或 B49 舍入再沿用旧资格。

原半径精确为

\[
\eta=\frac{112263146002103006206191890674319089359}{2^{128}}.
\]

接续方案以原 Fraction 计算 F32 格点端点，同时保留原46,686谓词和完整196维 R4：13,165个活跃比较、11,094个旧常量、6,022个新常量、16,404个固定B信任域检查及一个R4检查；147个外盒坐标另验。它允许147个Q参数共同变化，明确扩展旧 support≤1 搜索族，不把新族结果回填成旧族成功。这里的 F32 约束指 Q147 数值来自 F32 格点；模型本体仍为原 gzip/JSON 格式，通过精确提升保存这些值，B49 和其余字段保留原 F64 语义，不能称整个检查点已改成 F32 格式。

最近 e6 的凸二次目标、完整目标动作比较和球约束被编译成一次有界 QP+SOC。为覆盖 RN32，连续约束预先收紧；这可能排除原 F32 可行解。因此数值求解失败只描述该冻结的保守内域，没有精确对偶证明时不能宣称原问题不可行。求解、存储后精确检查和原数值环境的实际 readout 分别记账；最后一项是新的前向计算，不能称为零模型成本。

### 一次共享求解的实际负结果

最终协议SHA256 `4fa4d427208528c2d77924ca25f130beb5a5c2d049621cfeb8b7ef4ebee5fb03` 经两位独立审查者核准后，只执行一次 Clarabel 0.11.1。它接收完整76,984目标和48,139组、原参数/保护条件，25次内部迭代后返回 `PrimalInfeasible`。solver报告时间17.160746秒；worker CPU37.312531秒、wall37.462267秒；父进程观测的子CPU37.881114秒已包含worker，父自身CPU0.232282秒，两者不重叠合计38.113396秒。父wall38.073573秒，准备准入另计；没有把包含关系重复相加。

该求解负结果本身仅属于冻结的RN32安全保守连续内域；单凭此状态，当时尚未证明原存储F32问题不可行。后续独立的原域精确分析见下一节。完整终点、slack、对偶和事件账本均保留，started/completed匹配；0候选、0候选RN32、0实际head、0Actor、0价值DP、0训练，Fresh6及盲数据未读取。严格门没有通过，条件head阶段没有启动。结果SHA256 `12f6c5d30c9b9a15943876c3857d61d676fba902b26246b4523cd4661c05927b`；独立执行后验SHA256 `0d2e8ff81bd21301fee6630d4607b1b553f5cacb1e66f1277847c7be0283ccfd`。[冻结协议和实际负结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/bc17b7fa493034a9a1d6fc92e1557ef374f6fd14)。

随后仅使用这份保存对偶，在原精确行、原盒和R4上完成了支持函数界检验，见下一节；没有重新求解、生成候选或调用模型。

### 原域精确排除及必要参数距离

固定捕获的 H48、合法 mask、terminal、B49 与全部原保护条件，不存在满足原参数盒及 R4、恰好回退 227 个坏状态且保留其余 e6 动作的实数 Q147 参数。因此，要求 exact 与 native 两门同时通过的 stored-F32 子域也没有解。

作者的 Fraction 计算与另一份完全独立的整数聚合实现重建了相同 c/d，三个严格支持界全部一致。这不等价于所有安全动作表、所有权重编辑或模型本身无解；不涵盖改变 H、B49、参数域或动作表，也不单独排除仅满足 NumPy argmax 而不满足 exact-real 门的权重。没有生成新候选或质量改善。

#### 精确恢复与证明

前一求解的数值 `PrimalInfeasible` 原本不足以证明原域无解。本阶段固定取保存对偶前 76,898 个 F64 字的精确 Fraction 正部，不归一化、不选择子集、不阈值裁剪、不再优化。实际全部为正，没有负值裁剪。

13,165 条旧活跃行由原无损 codec 恢复，核原 dense SHA 并逐行核 H49 系数。这里是恢复的旧行 A，不是未持久化的 Clarabel 稀疏矩阵原数组。63,733 条新活跃行按完整输入键恢复并全部绑定保存的 TARGET_ACTIVE_IDENTITY。旧 RHS 原正裕量保留，只移除新增 rho；新目标移除新增 rho 和 2^-36，并把 strict 放松为非严格比较。这个放松域包含原严格目标，排除它足以排除原目标。

原常量、固定 B 信任域以及新 72,756 个常量比较均核对。恢复覆盖 48,139 组、76,984 状态、212,182 个原目标比较，精确系数乘法 2,397,962 项。相同 H 与动作块先合并乘子只用分配律，不计算模型 Q 值。

每行写成 a_i·q≥r_i。非负组合给出 c=Σλ_i a_i、d=Σλ_i r_i，因此任何原域点必须满足 c·q≥d。中心 p 为原 full196 parent 的 Q147 部分，eta 保留原 Fraction，固定 B 后的半径平方为 R_Q²=16−||B−p_B||²。

| 预定上界 | 实际严格判据，小数仅展示 |
|---|---|
| 盒：c·q≤c·p+eta||c||₁ | d−c·p−eta||c||₁≈129.4575793>0 |
| 球：c·q≤c·p+R_Q||c||₂ | 正侧≈160.1764244、平方间隙≈23314.2655874，均>0 |
| 固定拆分：c·q≤c·p+eta||u||₁+R_Q||c−u||₂ | 正侧≈129.6817075、平方间隙≈16812.3325842，均>0 |

u 固定为保存的 upper 乘子正部减 lower 乘子正部。它只是任意拆分向量，不把格点凸包当成原实数盒，也不要求数值 SOC 对偶可行。平方检验同时要求正侧大于零，全部真假判断使用 Fraction，没有近似 sqrt 或 solver 容差。

#### 尺度不变的必要参数距离

129.45 的聚合余量随 λ 缩放而变，不是收益或 NDU 改善。令 t=d−c·p>0，同一保存 c/d 给出必要下界 ||q−p||∞≥t/||c||₁、||q−p||₂²≥t²/||c||₂²。

| 距离 | 必要下界 | 原允许值 |
|---|---:|---:|
| 相对 parent_Q 的最大坐标变化 | 1.7202496344 | 0.3299117348 |
| Q147 平方 L2 距离 | 175.2597218238 | 15.9997376582 |
| 含固定 B 的 full196 半径 | 13.2385793862 | 4.0 |

最大坐标变化下界是原盒半径的 5.214272 倍。这些只是必要下界，不保证放宽后的可行性或最优性。标量推导只读保存汇总，0 新行聚合、0 新乘子搜索，CPU 约 0.000513 秒。

#### 独立复核及实际成本

独立实现未 import 作者的科学源码，以 IEEE 原字转换为 2^-1074 整数，系数乘积用 2^-2148 整数精确聚合。它从原 13,165+63,733 行重新得到全部 c_old/c_new/c 与 d，核 76,984 原目标 metadata、原 dense A SHA 和完整 weighted stream。三个界与作者结果逐项相同。

| 计费项 | 实际值 |
|---|---:|
| 作者完整精确分析 started/completed | 1/1 |
| 作者支持界 | 3，全部通过 |
| 新 solver / 候选 / head / argmax / Actor / DP / 训练 | 全部 0 |
| 作者 worker CPU / wall | 15.560895417 / 15.786497852 s |
| 父观测子 CPU / 父 CPU | 15.918836 / 0.153851886 s |
| 父+子观测 CPU | 16.072687886 s |
| 准入入口至 receipt wall | 16.318319558 s |
| 最大 RSS | 235,728 KiB |
| 独立整数重建 CPU / wall | 8.234113883 / 8.306265205 s |

独立核验使用单独 key，没有重放作者 key。worker 与父观测子 CPU 是包含关系，不累加。子进程已 reap，计数完整，无超时或清理错误。Fresh6 和 blind 数据未读；177 世界仍为已曝光研究数据。

#### 方法意义及剩余问题

完整输入别名预检通过只排除了相同输入要求两个动作，没有保证共享 head 在保护与预算内可实现全部目标。本次闭合的是这张冻结修复表的可行性。去掉临时舍入守卫或继续同受限合同内训练，都不能实现它。

下一问题允许在227之外额外回退或选择其他双law安全动作，同时保持全部原旧保护。其动作集合、R3→e6线段结构及全部六动作优势已依次计算，详见下文；不能先量化原精确R3 q0后仍称原点。非负R3优势是该冻结有限图上的充分条件，并非所有价值改善策略的必要条件，新策略的共享权重可实现性及NDU质量仍需各自检验。

本阶段固定 First-Passage/Reset、Call/Put、Belief 和 H48，未据此证明其中某个权重缺陷已被修复。结论针对共享 Q147、表示、目标与保护合同的联合边界。


[原域证明、独立检查器与实际终态](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4bf760a66d7a6307f38744f016c3d6f38813aeed/qualification/wsp_e6_shared147_dual_bound_20261221)。

原精确R3 q0先前通过原参数域检查：最大坐标变化约0.0342141571、完整196维距离平方约0.01120338719；当时没有计算旧行为门，也没有将q0舍入。随后线段阶段补做的旧保护检验发现q0违反2条、e6违反0条，进一步说明参数域通过不能代替行为准入。

### 允许额外回退的安全动作集合

第一阶段仅使用已保存的R3/e6优势，完整覆盖177个世界的76,984个状态和48,139个输入组。组键保留完整H48原字、mask和终端语义，再与原`required_allowed`求交。各组安全集合非空；164个不安全组涉及227个必须改动状态。此外497个输入组、750个状态可在R3/e6之间安全选择。此阶段CPU1.531836144秒，没有重算优势、head、Actor或DP。[二元安全集实际结果](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9c864ec69550ced935146b4dbc547970b4f6a0df)。

第二阶段精确分析`q(t)=(1-t)q_R3+t q_e6`。26,330个精确点积、1,390,522次非零整数乘积表明，保留原旧保护所允许的整条线段为：

\[
t\in\left[
\frac{81666034880375028948201432038931719}{81666269406321555172625229256228103},1\right]
\approx[0.9999971282397466,1].
\]

该段宽约2.8717602534e-6，下界唯一由原第9,266行支配。两端原盒及完整196维R4都通过，凸性保证这两项几何约束在线段上保持；旧保护几乎只留下e6附近极窄的一段。实际CPU6.693161346秒、独立复核CPU0.889724221秒，无新head/argmax、候选或模型执行。此结论关于理想精确实数线段，不能自动扩展为所有F32舍入后动作。[线段结构原件与范围](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/120d677c5724931d34f2f150530e23b05a1e075f)。

### 全部六动作的精确优势与可选动作扩展

第三阶段从已有354份双law保存值表，对211,203个尚未覆盖的合法动作分别在两种law下计算优势，共新增422,406个精确Fraction结果。continuation严格使用原支付语义：`sum(p*(V_R3(child)-fee))-V_R3(state)`；terminal使用原终端支付减去R3值，不增设折扣因子。所有166,956条边重新核对，有限DAG的tick为0..6，child索引严格向后。计算没有重新执行策略DP或模型。

双law均满足非负优势的状态动作出现次数为31,259，落在18,436个状态；加上原保护和完整输入组交集后，涉及18,417个状态、12,530个组、21,026个组动作选项。48,139个组的最终安全动作数分布如下：

| 每组允许动作数 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|
| 输入组数 | 35,420 | 5,774 | 5,544 | 943 | 458 | 0 |

原164个坏组中，126组仍只有R3安全动作，36组允许2个安全动作，2组允许3个；因此38组存在额外安全选项。原227个坏状态中48个拥有R3/e6之外的第三个状态动作选择，但组内共享语义和旧保护仍会收紧可选范围。原两处强制旧保护组仍分别锁定动作5和2。六个动作是STOP、WAIT、READ、REPAIR、SUBMIT_0、SUBMIT_1，不能直接当作金融Call/Put。

在同一有限DAG和每一种固定law下，若新策略在每个状态选择`A_R3(s,a)>=0`的动作，则从末端向前递推可得`V_new(s)>=V_R3(s)`。该充分条件不保证达到e6值，不证明这些动作能由一个共享Q147实现，也不覆盖改变分布后的NDU或真实交易表现。48,139个组安全集合均非空只证明逐组选择存在；固定147参数、原盒、完整196维R4、旧保护和存储语义仍需联合求解。

完整执行workerCPU18.119742986秒；wait/reaped子进程CPU18.300670秒与父CPU0.171903251秒互不重叠，合计18.472573251秒，入口wall21.678462815秒，峰值184,488KiB。独立后验CPU2.022464596秒，检查392个输入/源pin、367个执行文件、422,406份保存结果的符号与48,139个组交集，没有重算这些优势。另一次已保存mask汇总CPU0.831065054秒单列。全阶段0新head、0argmax、0Actor、0策略DP、0求解器、0训练、0参数解码或候选。[完整六动作结果和独立后验](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/6fc89814dc109be1b20e26a47d86685c23364932)。

### 完整安全集合对原保护线段的排除

使用预先固定的16组顺序，唯一执行在第一组gid196、保存行64347（已曝光`exposed128_ood_34/state30`）即找到精确见证，余15组没有计算新Q形式。该组完整六动作安全集合只有动作1 WAIT；合法但不安全的动作4 SUBMIT_0在原保护闭区间两端均严格领先WAIT，分差分别约0.009543690268819767与0.00954372220142842。分差是t的仿射函数，因此整个闭区间上都严格为正，新安全集合在线段上没有实现点。

这首先排除了原精确实数线段。随后另立合同完成了RN32存储像排除，见本版新增结果；均不排除整个Q147域、NumPy/native浮点argmax域或所有能改善根值的策略。

实际仅1组、6个新精确Q线性形式、294个乘积、2次端点比较；父子互不重叠CPU合计2.457159966秒，入口wall2.500581816秒。独立后验另解码6个形式并计算294个整数乘积，CPU0.895864762秒、wall0.900271129秒；0head、0argmax、0Actor、0DP、0新增优势、0求解器、0训练或候选。协议SHA256 `7be59217577534e22dcc8c731f438dc834142d49c44e96504e67fec8cdc748cb`，结果SHA256 `bf38c2fac0cb7c3e60d83c929b95e38013decfcf7daa893ed5a75727c3e08367`，独审SHA256 `8cf80f2db40a5d18ffe3dc4276088d61be8339a466f74f0f65a7daf9c0962900`。[完整见证、原件及独立后验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c89680138cb0cca4c643d706245666bb87e3e922/qualification/wsp_e6_segment_safe_witness_20261221)。

## 7. 六模块的代码级判断

| 模块 | 当前证据 | 下一项正确问题 |
|---|---|---|
| 状态表示 | Laya 限定位置的联合界；HCSN、Q147 是不同对象；共享 hidden/mask 限制动作表 | 检查状态别名、时间对齐和信息缺失，再决定扩表示或读出域 |
| First-Passage / Reset | 固定图 tick、REPAIR 和值/流残差可精确核对 | 分离事件衔接错误与选择 REPAIR 的价值错误；本次未证一般 Reset 实现错误 |
| Call / Put | 固定终端也会因 continuation 排序变化而受损 | 验证实际终端/继续竞争；不能把 ACT/ESCALATE 或任意二元动作强行对应金融双通道 |
| Belief | B49 的 CE 下降伴随大量 continuation→terminal 回退 | 校准、margin 与全局效用分别评价；存储几何通过后继续验证行为 |
| Continuation Q | 正预测 Q 分差可对应显著负真实 advantage | 将同来源、双 law 的真实优势、保护路径和共享表示约束编译进参数问题 |
| NDU | 根均值可掩盖个别根损失，不可达状态损失可被根门遗漏 | 固定效用、费用、风险与保护范围，重验新策略可达性和完整闭环 |

具体代码来源见[六模块审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d99e8090647297a716b7ea8889ae07c7b848efdb/qualification/wsp_e6_saved_occupancy_20261221/SIX_MODULE_AUDIT_ZH.md)。

## 8. 原生执行与事务集成

### 完整 subject 的真实 MCP 回读

新增 `weight_cohort_complete_subject` 只接受 `artifact_id`，复用 owner/state 绑定和完整 member 验证，不允许 caller 指定任意状态目录。响应保留原五项身份，核对目标完整内容、逆向重建源、描述符、tensor map 与编辑位置。

真实 Rust 1.95.0 非 test 二进制上，一个 MCP 进程完成五个请求：patch、restore、重复 patch 三次完整回读成功；不存在的合法格式 ID 和额外 state_dir 字段两次拒绝。两个历史产物各有两个 member、49 个编辑位置；源/目标/逆向身份正确，重复结果相同，原件和副本不变，正常 EOF，无新 cohort 事务账本。

实测 wall 9.393249 秒、child CPU 1.025240 秒；零模型、零训练、零新增 patch/restore 事务。首次 fixture 因空 hosts 被既有校验拒绝，发生在初始化及所有工具调用前，失败保留。第二次只改为既有 disabled-host fixture 模式并绑定 config SHA，二进制和校验未改。

源码和执行证据已推送至 [e3a24eda](https://github.com/TrillionniumFoundation/hepta-runtime/commit/e3a24edaad72815f5d3e940d4f83590c85373d30)。实际编译源为 `36bc4b35d24ecd324e8cb9392bed89af12832e8f`，二进制 SHA256 `b1132f8442f0aa67090390ec38098f0c0677d12c54e60fdbd8770a0a28e2f43e`。这是完整性回读，质量和生产准入保持 false。

### 原生 F32 planner 与验证矩阵

现有 HIA 的 34-limb 精确整数、区间搜索和旧 RN32 验证可复用；新增组合从 parent、η、θ64 生成确定 replacement words，旧写入 ABI 保持不变。盒内最近性与独立参考 R 的完整 196 维 R4 分开，现有 owner 的 parent→candidate L2 不能代替后者。

真实原生执行已经完成：HIA 经汇编器发射机器码并由 GNU ld 链接，得到 96,632 字节 x86-64 ELF，SHA256 `10b02a53d666973e9237f918848e4e2a24e307dfd44bc07f66756272208cf472`。唯一执行键下 39 次调用均符合预冻结完整输出：3 个合法批次共 **1,183 个坐标**，36 个非法输入完整保留输出 sentinel；实际共 112,489 个搜索步骤。完成标记最后写入，输入、canary 和 209 个原件 pin 均保持。

独立审查采用指数、整数整除和精确 Fraction，未复制原生 rank 二分搜索，39 个输出连搜索计数也逐字一致。实测 wait4 CPU **1.249177 秒**、唯一 fork 到终态 wall **1.425903485 秒**；输入准备、launcher 与 wait4 互不重叠的已计 CPU 合计 1.981022296 秒，未包含代码创作与审查。无重试、模型、训练或新候选。其中 49 个实际 B49 输出字等于前述已被质量拒绝的存储修复候选。

这次资格覆盖有限 F32 父参数、有限 F64 查询、非负有限 F64 η、符号零、次正规数、精确端点和 ties-to-even；查询超出有限 F32 数值范围时明确拒绝。HIA 核没有借助宿主浮点舍入产生端点。编译器和编排仍使用 Python，完整 R4 仍由外部完整 196 维精确检查承担；它不是已部署的完整纯 HIA WSP 产品或盒与球交集最优求解器。[源码、协议及实际终态](https://github.com/TrillionniumFoundation/hepta-runtime/tree/258afbf8f6df0c2b2a073989154e1eec468e7f82/experiments/weight/hia_f32_box_project_20261221_v1)。

该版planner单次最多1,024个坐标；既有cohort合同为1–32个唯一tensor、合计最多1,024个精确元素编辑，HIA写入后端固定为F32。B49与Q147的参数数目在这个规模内，但该第一版不能接收Q147的原F64中心与原半径。后续v2扩展已单独实现并验证，见下一节。完整Laya adapter的2,379参数和文献中的十万级编辑仍需更大的事务合同；完整subject的64MiB上限保持。[当前公开接口与限制](https://github.com/TrillionniumFoundation/hepta-runtime/blob/c6cefc305ee2255522d67ebf297d83c9c4f84e4f/src/mcp/server.rs)。

### F64中心、dyadic128原半径与F32存储的原生v2

新增独立导出`hia_f64_dyadic128_f32_box_project_v2`，接受有限F64中心和查询、规范的无符号128位分子`N/2^q`半径，`q`为0..1074；q>0时N必须奇数，零只采用q=0。它覆盖本次Q147原半径`112263146002103006206191890674319089359/2^128`，不声称覆盖全部任意F64半径。输入还须落入既定F32可存储范围。34个u64以`2^-1074`单位精确保留端点，通过有序F32格点求上下界，再将RN32查询裁到该闭区间；不使用普通浮点端点近似。

最终协议在执行前发布于`31aeb8c4a8826baf1bd5274c11f197c7cc7e3c22`，SHA256为`508297ed83f7eb94967f10473b6cc2a6659b92a98aaac0caa0072f78a0ae7d4e`。新HIA共23个函数、2,296个SSA操作，使用固定compiler闭包汇编、发射和链接为100,736字节ELF，SHA256 `fcd3c164e66bd7ddeef2285dda172c2789ad6d5a0c61486bbe57e5d3c0a3447c`。

唯一native执行44次：4个合法批次、1,360个坐标；33个结构/非有限拒绝例；7个无F32可行格点的空区间例。130,651个实际搜索步骤与独立预期逐字一致。结构拒绝完整保留哨兵；空区间status8拒绝，完成magic保持零，但允许已经开始的部分行或scratch变化。所有失败都不能消费输出。原件、输入、canary和277个源/工具/数据pin保持。44次调用的完整浮点环境字节前后一致，这是本次观察，不外推为所有环境的结论。

1次assembler、1次顶层machine emission及1次wrapper重发射，共2次机器发射；1次linker身份查询、1次shared link、1次ELF load，132次FENV读取、44次恢复。wait4子树CPU1.450060秒与父CPU0.236860秒合计1.686920秒；fork到终态wall1.734400840秒，完整launcher wall1.901676748秒。独立后验CPU0.103681483秒、wall0.110691611秒，无native重跑。0模型、0训练、0Actor、0DP、0NDU评价、0候选参数编辑。

首份待审协议因status8被上层误译、父进程结果解析不在保护分支而被阻止，未进入native。修订保留原22个内部数值函数与141个输入，另做49个纯控制检查；4次符号生成尝试及其失败成本完整保留，没有把首次失败覆盖成最终通过。最终541成员私包包含代码、工具闭包、首次阻止、修订、完整44次输出及独立后验，8,243,543字节，SHA256 `90342d9205f0d699f4a08c1dd46ddf9d4866f33289efce43546a283fed4736f2`。[v2实际执行、公开代码与复核](https://github.com/TrillionniumFoundation/hepta-runtime/commit/e0712bc5ac74761b9d85becd4e2ce6adc5ac36aa)。

v2闭合了原F64/dyadic128盒到F32格点的规划步骤。随后完整196维原参考R4已实现并完成76例功能资格和真实两点互操作，见本版新增结果；不能以几何通过代替行为质量。

### Runtime修复与完整工程门

原源码对应的format、非test build、MCP功能路径和两种feature的all-target check已有通过记录。严格Clippy发现五项既有问题：余数式、两个大型enum、复杂tuple返回类型及未使用的参考receipt方法。相关gzip owner有明确的原源码身份保留门。后续四文件兼容提案在保留核心八文件身份的条件下处理这些问题，具体lint范围与尚待验证的部分列于下文。

第一次完整 nextest 在 2,936 项中运行了 1,316 项：1,314 通过，一项旧工具分类断言失败，一项被 SIGTERM 中断，1,620 未运行。另有 47 项原本跳过。逐路源码核查后，仅更新遗漏的owner工具分类测试。

第二次all-features nextest完整运行2,937项：2,927 pass、10 fail、47 skipped。六项明确报告栈溢出，两项journal子进程失败，一项codec测试样例错误，一项旧owner源码身份不匹配。no-default check通过，Clippy仍失败；随后no-default nextest运行1,089/2,892项：1,088 pass、一项SIGTERM、35 skipped、1,803未运行。job终态cancelled、非timeout；清理记录关联该job并清除了生成目录，记录未给出取消发起者身份。完整日志和取消回执已保存在21成员、81,852字节的私包，SHA256 `659ce8dc2ee147835893f8051d07da6743e4230b278e0f9d12047f949a742d86`。这两轮都不是完整矩阵通过，release未完成。

新七文件修复将64 KiB hash-prefix缓冲移到堆上，增加不执行future的布局测试；按生产语法修正codec样例；将完整回读模块挂到既有saved-head子树，使旧mutation owner的八个输入恢复原字节。saved-head、Q147和guard journal的实现身份仍会变化，旧执行证据不重新绑定到新二进制。源码已发布于 [482d393f](https://github.com/TrillionniumFoundation/hepta-runtime/commit/482d393f9ff737e76080cdcb25a6629f0852a3ce)，16个发布文件逐字回读相等。新隔离快照的format、两种feature各30项原受影响测试及非test二进制构建已通过。首轮过滤器没有选中实际名为`rea_model_tests`的模块，因此另行严格列举并执行6项测试，两种配置各6项全部通过，总计36+36=72项。新future布局检查在两种配置下均实际执行；未增加线程栈或放宽质量门。

补充MCP首次尝试因Cargo构建后的可变入口指向另一份二进制，在启动MCP前被SHA核验拒绝，0进程、0请求，失败保留。随后从`target/debug/deps`核定已构建的all-features二进制并复制为只读固定路径，SHA256 `84a727e0aaba7f75749e8241ecee43ccec3bec1d3e044b319ab288d3c70c92ec`。仅补做MCP：1进程、5工具请求（3完整读回、2拒绝）全部通过，正常EOF，原12输入及模型/清单保持原字节，0新patch/restore/model/训练。实测wall3.398799秒、子CPU1.085682秒；未据此声称全部worker派生数已直接测量。

72项测试、旧补充失败、二进制保全和新MCP终态共63成员原始执行文件已逐字保全，原远端私包SHA256 `852df185662d1211d0d716434ead4a8c21d2ceb2e7e8b697ba3f0e9bd4de2361`。加入方案、源码与交付记录后的最终Library包为1,167,440字节、114成员，SHA256 `bbd12a64f8073800517840d0ab485cc21f3994c1bec9eed44721419dccc48a97`。两包层次和成员不同，不互相替代。

相同1,078文件源快照的完整Rust矩阵以独立key执行，要求两种feature全目标check、严格Clippy、单线程且0重试的nextest，以及release bins/examples。已确认format、两种check通过，all-features nextest **2,938/2,938通过、47 skipped**；该测试步骤wall2,047.483946秒、CPU737.161945秒。no-default nextest也已**2,893/2,893通过、35 skipped**，步骤wall2,403.980112秒、CPU720.524054秒，完整日志摘要为`e2203956854009a132940b4cbfb60ae6a3ce76f049f274a87a6b92aa5532bc91`。两种Clippy均exit101，失败日志同为4,199字节，SHA256 `6171655cc5fce8beb3721eb12bcd2d8c6a0cf5987858427bb7182ac1a7a3723e`。最后release已自然通过，CPU1289.533191秒、wall823.077345秒。两Clippy失败仍使完整矩阵不通过。

后续四文件overlay已在独立目录格式化、核对原1,078文件与核心八文件未变。它以`is_multiple_of`替换等价余数判断、删除未用的仅测试receipt方法；在`Gate`项局部加`large_enum_variant` expectation，在最近未锁定的`weight_artifact`模块声明处加入`large_enum_variant/type_complexity` expectations。后者覆盖该模块子树，属于明示lint兼容处理，没有结构性消除大型enum或复杂类型问题。为核清实际覆盖范围，新矩阵另设`--force-warn` JSON审计，逐项核验完整源跨度，不能只按文件/警告代码去重；同时仍运行原两种严格`-D warnings`命令。未通过的新二进制不能继承旧72项或旧MCP的资格。

四文件准备阶段仅format，CPU5.258189秒、wall5.328402547秒；后续实际执行、取消、第五/第六文件修订和最终矩阵均见本版新增结果。不能继续将准备状态当作当前进度。其他Python及平台发行检查单列。

### 原生规划到质量拒绝和完整恢复的实际闭环

在预先冻结的两步、六个 F32 参数合成决策程序上，已经完成一次真实桥接：原生 planner 的四坐标输出生成实际 MCP 请求；既有 HIA backend 写出候选；`complete_subject` 核对完整产物；质量规则读取该候选并计算两条路径的效用；拒绝后调用原 HIA inverse，再完整回读和重新计算效用。

| 对象 | 冻结两路径效用 | 实际处理 |
|---|---|---|
| parent | `[1,1]` | 保留为恢复参考 |
| planner 输出形成的候选 | `[0,0]` | 平均增益 −1，触发真实 restore |
| restore 产物 | `[1,1]` | 完整152字节与 parent 相同 |

唯一任务 `1a297598717-d253-2a5d` exit 0，wall **4.108540 秒**、wait4 CPU **2.225829 秒**，正常 EOF。一个 MCP 进程实际执行 patch、完整回读、restore、完整回读四个工具请求。核心 HIA 规划/编辑导出共3次，合成 provider 为6个 episode、10个 forward、6次 checkpoint parse。另有8个描述符解析子进程由代码路径及成功返回推得，没有直接记录 spawn 次数；wait4 已包含被回收后代的 CPU，不重复相加。

独立后验核对83个原始文件、25个冻结 pin、完整101,312字节规划输出及384个搜索步骤，并从实际输出重建请求、正反160字节 HIA 记录、snapshot、产物 ID、owner request digest 和完整成员承诺，全部一致。结果 SHA256 `98e4057ad9455d701bec679c18b0d06b9ab04d2d21371a06c3aaddcdd50c4624`；独立审查 SHA256 `ad8517f42a5ee0762fc655230179837e553a7a4d31d398dc563d10cec048cf7f`。

这里闭合的是合成对象的规划、存储、质量拒绝和恢复流程。原生 planner 优化给定连续候选的 F32 盒内最近点，连续候选生成与质量控制仍由宿主代理/程序承担；真实模型的 NDU 最优参数规划和前瞻质量提升继续单独验收。桥接成果已发布于 [e0f6b2ce](https://github.com/TrillionniumFoundation/hepta-runtime/commit/e0f6b2cedd505a9f10556e89d03a3ae2b811ccb2)。

完整回读、路由测试修订、第一版planner与桥接文件先前整合到[c6cefc30](https://github.com/TrillionniumFoundation/hepta-runtime/commit/c6cefc305ee2255522d67ebf297d83c9c4f84e4f)，该三父提交逐个核验99个导入blob。随后七文件修复及针对性资格另行发布，再顺序加入v2冻结代码与实际证据。当前集成分支为[28549306](https://github.com/TrillionniumFoundation/hepta-runtime/commit/285493065a23ac6dd5e54193cc827e3f08872f4b)，加入full196 R4实现、76例资格和真实两点证据；六文件lint修订仍在独立快照资格化，未并入此发布身份。

## 9. 如何形成可解释、节省计算的参数程序

原始参数不能脱离架构唯一解释。例如在实数算术模型中，`W2·σ(W1x+b1)` 在隐藏单元同时置换后保持不变：将 W1、b1 左乘同一置换 P，并将 W2 右乘 P 的逆，不改变逐坐标激活网络的函数。实际浮点计算还须核对求和次序。因此“看到某个权重值”并不足以给它唯一语义。Agent 应依赖真实前向图、输入/激活证据、干预和反向/错层对照，形成可检验的机制解释。

对于已定位且特征固定的线性读出 y=Wk，可把目标残差 r=y*−Wk 写成受约束解析问题。若 C 正定、k 非零，最小化 `tr(ΔW C ΔWᵀ)` 且满足 `ΔWk=r` 的唯一解为

\[
\Delta W = r\frac{(C^{-1}k)^T}{k^TC^{-1}k}.
\]

这是标准二次约束的解析解，不是本次独创或已在 Hepta 完成实证的算法。它只保证该线性层的一点约束和所选度量最优。实际实现应求解线性系统，避免显式求逆；C 只能由训练/校准数据确定。

若保护特征为 B，令 P=I−BB⁺，目标特征 A 投影为 K=PA。精确修复 `ΔWA=D` 且保护 `ΔWB=0` 的可行条件为 `D K⁺K=D`；满足时最小 Frobenius 解为 `ΔW=D K⁺`。若保护子空间已耗尽目标方向，必须报告冲突。这样的预检可以在生成大量失败候选前节省计算，仍须处理实际 dtype、非线性下游、完整 Actor 和 NDU。

系统应保留单一事务路径：冻结模型及行为上下文 → 机制定位和可达性检查 → 参数程序与明确候选 → 存储后几何和身份验证 → HIA 隔离写入与完整读回 → 旧能力及闭环价值评价 → 晋级或保留原模型。失败恢复采用原始字节，不能假设加负 delta 可以逆转舍入。

| 层次 | 必须绑定的内容 | 避免的错误 |
|---|---|---|
| Inspect | checkpoint、tensor、dtype、架构、合法动作、数据与环境版本 | 把不同模型或阶段的 tensor 当成同一研究对象 |
| Diagnose | 结构假设、干预位置、激活、对照与可达性 | 将低分自动解释为参数坏点 |
| Plan | 连续参数、实际存储字、盒、完整参考范数、成本预算 | 训练域与持久化域不一致 |
| Execute | 固定 profile、源身份、完整编辑集合、原子产物 | 写入时暗中裁剪或混用请求身份 |
| Evaluate | 相同起点、全合法动作、双 law、旧能力、NDU 与新策略可达性 | 只看平均 CE、根均值或当前可达路径 |
| Retain/restore | 原始字节、完整读回、所有失败记录 | 将隔离候选误称线上替换或把失败覆盖成成功 |

## 10. 资源、成本与剩余工作

纽约时间00:22，通过HeptaRuntime实际检查六个T4资源候选，零ready：三个Kaggle路径为HTTP_ERROR，三个Colab为AUTH_KEYRING_LOCKED。05:00:20 EST再次通过同一主机已安装的`hepta-compute evaluate`刷新：两个Colab T4候选已经authenticated/ready，另一个Colab已认证但存在需显式绑定的已有runtime；三个Kaggle仍为HTTP_ERROR。此次evaluate耗时18.308秒，wrapper wall18.439514秒，0分配、0训练、0凭据修改。ready表示当次可计划资格，实际分配和设备可用性仍须另核。后续需要GPU的实质模型实验优先使用可用Colab，现有冻结CPU实验不迁移或重复。资源状态按观察时刻保存。

科学 worker、wrapper、构建、传输和编辑器推理是不同成本。报告保留各自实测口径，不重复相加，也不把并行任务 wall 相加写成连续工作时长。短暂本地离线只中断发布，恢复后按原件与远端身份接续，未重复旧科学 key。

| 实质缺口 | 现有边界 | 闭合要求 |
|---|---|---|
| pocket4 新鲜输入 | 资源准入恢复，24/24输入仍不可用；实际二进制与清单一致，独审确认已接受订单缺少终结证据的拒绝分支 | 取得可信的订单终结证据并按原恢复规则处理，再重验供给与输入 |
| 独立未来质量 | 32 行、2,288 状态、177 世界均已曝光 | 封存新时间窗口/支持，冻结候选后独立评价 |
| PRICE表示与编辑域 | 原前四行排除31；任意≤4位置排除23；全768外域排除12，均有误差条件 | 研究新表示/编辑域合同，保留公平对照 |
| Q147共享参数可实现性 | 原固定227表和原线段RN32像已排除；126必要组固定乘子未证 | 一次必要SOCP及精确后验，再处理38个多安全动作组 |
| 全族数值保证 | merged F32、unmerged BA 与 kernel 误差已分清 | 限定实际因子与算术合同，验证 capture 和 native 误差 |
| 全模型 owner 与大范围编辑 | 评估上限 64 MiB；单 cohort 最多32 tensor/1024元素 | 有界完整身份、loader 验证及更大事务合同，覆盖643 MB基座和更多编辑位置 |
| 全局 NDU | 有局部和固定图结果 | 完整行为上下文、费用、风险、闭环价值及泛化 |
| 同目标编辑/训练比较 | 同输入/同域/同区间目标已完成；直接法3修复/52退化，Adam2修复/47退化，均拒绝 | 将逐状态保护和全局价值纳入下一候选合同，不能用更低平均J替代保护 |
| 原生完整预算与事务 | dyadic128盒44调用、full196 R4功能76调用与真实两点均独审通过 | 新host资格及真实gzip/F64控制器的编辑、拒绝与恢复 |
| 当前接续工程 | 旧两nextest与release通过，两Clippy失败；六文件两Clippy和跨度审计通过 | 完成最终八门，发布完整源码与账本，补发行资格 |

本次没有将失败候选晋级，也没有改变 live 模型、数据健康门或效用定义。现有成果尚不是纯 HIA、全模型、跨设备、自主质量改进均闭合的完整产品。

## 11. 已发布成果索引

| 内容 | 分支及确切提交 |
|---|---|
| B49、F32 修复、文献 | `hepta-private-ci/research/wsp-b49-adam-f32box-20261221-4f65` — `3f1c46d8bdb0e2fee59143994ad148b1f6065c53` |
| pocket4、联合界、完整账本与恢复拒绝分支 | `hepta-private-ci/research/wsp-laya-bound-20261221-4f65` — `627cc4d077fe1d90a06672feaabc5c08cb3058ee` |
| Q147占用、原域排除、完整六动作集与保护线段见证 | `hepta-private-ci/research/wsp-e6-occupancy-20261221-4f65` — `fc7cf5bc3bd24454f112dde9c02299bcf9f9e5a0` |
| 同目标B49直接法与真实autograd实际对照 | `hepta-private-ci/research/wsp-b49-matched-ready-20261221-4f65` — `c1c6e7c7af9ef8d42796aff7fd420640620d586f` |
| subject、planner、full196 R4、真实两点与七文件修复 | `hepta-runtime/research/wsp-integration-20261221-4f65` — `285493065a23ac6dd5e54193cc827e3f08872f4b` |
| F64/dyadic128中心与半径的原生F32盒规划器v2 | `hepta-runtime/research/wsp-hia-dyadic128-20261221-4f65` — `e0712bc5ac74761b9d85becd4e2ce6adc5ac36aa` |
| 纯 HIA F32 盒规划器 | `hepta-runtime/research/wsp-hia-f32box-20261221-4f65` — `258afbf8f6df0c2b2a073989154e1eec468e7f82` |
| 原生规划、质量拒绝与恢复的合成闭环 | `hepta-runtime/research/wsp-f32box-owner-bridge-20261221-4f65` — `e0f6b2cedd505a9f10556e89d03a3ae2b811ccb2` |

独立报告、真实原件包、成本账本和可导出PNG/SVG图已保存。公开代码包含方法、冻结协议、哈希和汇总；实际权重、隐藏向量、逐状态私有材料及财务账本保留在对应私包。各分支提交均指向已完成的确切内容；后续六文件矩阵、真实owner控制器和新安全集合研究继续按独立阶段记账。本报告记录实际进展，不将运行中的步骤、准备方案或短时计算计作原目标全部闭合，也不将并行wall相加作为持续工作时长。
