# Trillionnium-Chain / Hepta：工程、共识与持续演化审计 V25

**2026-12-29，America/New_York。** 本文按固定源码与实际证据更新。源提交、执行主机和 Library 返回的其他日期原样保存，不用于宣称本次已经持续研究 20 小时。完整 V23 原报告与 31 项原闭合条件已另行归档；V24 保留在 Library 版本历史中。本文 V25、历史学习实验 V29–V36、追加诊断 V26–V30 和工程执行 V70/V87 使用不同编号序列，均以完整路径和摘要区分。

## 1. 项目完成度与源码范围

**Trillionnium-Chain 具备继续建设 Hepta 版本登记、确认与结算层的工程基础，当前尚未完成去中心化持续演化基础设施的资格验收。** 它已有详细开发文档、原生组件、受控节点入口、版本化模型对象及实际跨主机分发证据。主要距离集中在普通业务完整闭环、学习收益跨窗口保持、生产 owner 与持久恢复、独立运营者的数据可用性，以及完整候选树的正式资格。

Owner 缓存身份缺陷已复现、修复并发布；固定模型对象的分片传输、断源重开、原生消费与离线纠删恢复均有实际证据。C 生命周期新增四项原生用例首轮通过。研究字段在旧观察面板上取得改善，但最新另一套固定字段在新观察的高切换场景未通过保持门。源码量、测试数量、只读核对数量不能换算成项目完成百分比。

| 对象 | 本次固定身份 | 覆盖与限制 |
|---|---|---|
| Chain main | `660e56ddb933c9a30740599d86ea932d07dc6f5e` | 重新回读 head、当前实施导航、开发共识配置和项目边界；原生证据保持各自原始来源。 |
| Hepta 最新读取的 main | `ce74c9f0c8a7d09748f91271f39b8fe4f5457853` | 相对 `c5623ed` 前进72提交。compare截在300项后，完整分层树核出457文件变化：449新增、8修改，research305、tools152；56个根项中54项相同，codex-rs和工作流未改变。13份重点材料全文取得，未声称457份全部语义审阅。 |
| 已核研究发布基线 | `16a4db7dd4dd0446413829446440f1e05f7b276f` | 独立research/chain-history-budget-20261229-a053分支，父d02b540；此前138新文件基础上再增25文件、334012字节，新增树、父提交、每份正文与远端ref核同。本文后续增量的实际提交另附发布回执。 |
| Owner修复发布 | `b7315fb361cf22f8302f6c72b1ca7fc3b64aedab` | 独立修复分支三份正文及Git blob核同；未并入main。 |

先前8ecbbc9→c5623ed的148路径检查保持有效；本次c5623ed→ce74的compare触及300项上限，已用完整分层树补齐457项。目录与摘要覆盖、13份重点材料语义审阅和实际执行证据分别记录。普通Owner在ce74仍用cache[identity]加载Stem；独立b731修复分支的payload摘要/CAS资格不能直接移植为main已通过。

### 1.1 开发文档与实现层次

当前实施导航列出 **26 packages、39个注册procedure、18个模块M00–M17**，具有共识、模型公地、经济、恢复、网络、状态、性能和模块技术规范。它区分原生组件、开发owner、受控入口、普通产品入口与独立验收。18个模块的产品入口数均为0，product_integrated和independent_accepted均为false；原生开发CLI仍真实存在。

权威配置保持runtime_implemented=false、work_profile_qualified=false、active_consensus_implementation=null，以及生产候选、生产激活、公测和release ready全部false。这些是项目自己的验收状态，不能由某个开发CLI成功替换。

来源：[当前实施导航](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/architecture/CURRENT_IMPLEMENTATION.md)、[权威状态](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/consensus-mainline.json)、[Hepta固定head](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/ce74c9f0c8a7d09748f91271f39b8fe4f5457853)、[研究发布基线](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/16a4db7dd4dd0446413829446440f1e05f7b276f)、[完整457项增量与重点全文](https://chatgpt.com/library?file_id=libfile_fde3_f-928560fc4bb48191b179a8a45001e18e_8da960a3c0b48191a74898256d846263&account_id=personal)。

## 2. 本轮工程推进

| 工作 | 实际结果 | 尚缺证据 |
|---|---|---|
| Owner缓存身份 | 新五例在原实现中两例失败；V28R1候选53唯一全通过、0skip；修复已发布。 | 普通消费者持久生命周期、真实采用与下一请求。首次临时目录原件丢失与留存复验分列。 |
| B05持久会话 | V67恢复41个缺失种子对象；V68新A在原8GiB磁盘入口拒绝、0Cargo；V69只读观察后，独立V70新A实际exit0，总220.212905381秒，17命令0。新ELF为232379064字节、SHA256 b26cae17…9696d1。 | V70仅构建，0Clippy/ELF测试。B71固定绑定新A完整报告、依赖与目标目录，原八例与资源门保持，已通过根静态复核，尚无B71通过声明。原A缺失与原B失败仍保留。 |
| C PluginManager | 原请求actual0；434发现、4首PASS、430skip、0retry，总411.506748秒。V80按原版本恢复244块、7份大正文，完整644成员包已保存。 | 这是原请求原件恢复，0新增原生执行；真实FinalUse、learner、allocator、Credit、采用和普通下一请求仍开放。 |
| P2P源码与M20 | V86单次定向读取取得4433个历史metadata对象；V87再以一次定向获取取得六个所需blob，生成恰好19对象的恢复pack，实际0/10.962116128秒，35命令0；8份原diff摘要及原仓库前后状态一致。根另核19对象原生pack与82项证据。 | V87只有隔离恢复包和原仓库dry-run；0真实导入、0M20重跑、0commit/push。真实19对象导入与原M20门分别推进，五项资格旗保持false。 |
| 最新Hepta Cell | 上游报告最终410/410、0skip；根核对其13份被测源码与当前正文、测试后摘要全部相同。 | 三crate投影不等于完整workspace或下游Agentd；本轮没有重新执行410项。 |
| 28维读出接口 | 独立loader已完成固定资格；新只读消费器的controls、consume、verify三阶段均实际0，1536旧行/768镜像对的F64分数位与预测全部相同，独立核验14322项。完整93成员包已保存。 | 0新轨迹/训练/Owner调用/在线采用。它消费external retained-history，不是普通Owner的numeric32→Stem入口；在线28维特征与状态、租约/撤销、终端一次性和冷恢复仍需对应实现。 |

B05的release-finality服务与PoN概率确认分别验收。局部持久会话测试不改变链的分叉选择或确认语义。M20本次总14.732秒、前24命令0、第25命令0.518秒内失败，25个owned cleanup完成、剩余子进程为空；不能将其记为超时或提交成功。

V65恢复程序完成两根588项前置盘点后，在读取原A ELF前退出；created_targets和publication_attempts均为空、payload_write_bytes为0，cleanup_errors为空。原运行成功与后续输入缺失是两个不同事实；未观察到删除者，不作归因。原失败和恢复失败都保留，不能通过取消旧保护门补写成功。

V70保留了实际构建终态、完整报告、依赖文件、3404行目标目录记录和4+1监督命令。核心96成员包已持久保存；两份约2.21MB源码守卫与全部日志仍按原版本补收，232MB ELF正文未下载到本地。目标端构建记录对ELF做了完整摘要，B71还会在实际执行前后重新核验同一文件；远端记录与本地取得正文分别记账。V68原失败没有保留当时磁盘字节数，V69/V70的后续容量观察不用于回填它。

V87恢复包原始对象共1973699字节：1 commit、12 trees、6 blobs；其中六blob为1921060字节。完整pack为529995字节，索引1604字节。原79份Git文件、refs、index、shallow、两份暂存JSON及工具守卫前后相同，隔离库额外对象数为0。正确恢复指定历史对象并不授予模型发布或公网数据可用性资格。

来源：[V70实际核心原件](https://chatgpt.com/library?file_id=libfile_fde3_f-614e034b36f0819197d1bd703389e8ef_8da960a3c0b48191a74898256d846263&account_id=personal)、[V87完整实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-9e0a7c6036148191b4eacd890fc5346e_8da960a3c0b48191a74898256d846263&account_id=personal)、[C原请求完整恢复包](https://chatgpt.com/library?file_id=libfile_fde3_f-6783063859808191b564a34bfc9b393e_8da960a3c0b48191a74898256d846263&account_id=personal)、[只读消费器完整实际原件](https://chatgpt.com/library?file_id=libfile_fde3_f-cb52090c28fc81919d242b2d10337cc3_8da960a3c0b48191a74898256d846263&account_id=personal)。


最新ProgramCell只接受有界数值JSON：状态宽度1–32、事件宽度1–16、规则数1–128、输出宽度1–32，按固定首匹配规则进行整数状态更新；不存在从JSON执行任意程序文本的路径。它是离散阈值矩阵内核，不能直接当作连续HCSN或已经学习的新基础模型。类型化readback保持原kernel，Sparse eligibility拒绝Temporal和ProgramCell的重解释；返回历史观察不授予学习、执行或采用权。

来源：[ProgramCell](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/codex-rs/hepta-neuron/src/program_cell.rs)、[上游410项原记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/research/cell_system_review_20261231/rust_readback_validation/FINAL_INTEGRATION_TEST.json)。

## 3. 学习质量与表示接口

### 3.1 本轮固定2×28字段

V30在旧表示与预算下得到两个不可行结果；V31区分旧下界与新增特征后的可行域。V32在固定TRAIN上扩展出28维候选，新增unknown_bayes、clock_gate、majority、last四特征。这些特征依赖完整观察历史和过滤状态，其效果不能全部归于旧神经状态。

V34只在原CAL与固定字段上评价，0重新优化/新轨迹。原门为静态至少+5个百分点、保护族至少−2个百分点。H三门通过；E在forced从120/128降至116/128，−3.125个百分点，被拒绝。H选择在V36前固定。

V36只消费保存的历史后续面板：1536行、768镜像对；没有新轨迹、LP或字段重选。

| 场景 | parent正确/256 | 固定H正确/256 | 修复 | 损失 |
|---|---:|---:|---:|---:|
| static_iid | 180 | 230 | 50 | 0 |
| markov_iid | 202 | 204 | 8 | 6 |
| forced_iid | 240 | 240 | 0 | 0 |
| static_long_shift | 182 | 232 | 54 | 4 |
| markov_high_hazard | 182 | 190 | 14 | 6 |
| double_switch | 230 | 234 | 4 | 0 |

六个有限门通过，累计130修复、16损失。总正确数1216→1330，同面板unknown_bayes为1334；H相对它三族较好、三族较差。74176项独立检查通过不增加样本数。该结果尚未回答新任务、长期保持、普通产品净收益或HCSN独占优势。

### 3.2 最新上游2×48字段的新观察：两候选拒绝

最新c5623ed中的R4使用另一套 **2×48字段**，与本轮2×28不同。预冻结协议在六个已知生成场景使用新seed，两个候选全部报告，0LP/优化/校准/字段选择。上游原件记录1536episodes；主程序251904次核心调用，加冷消费252034次。独立整数参考与浮点bank的决策变化为0，最大q误差上界约1.9027e−15。

| 场景 | H相对parent | E相对parent | 原质量门 |
|---|---:|---:|---|
| static_iid | +8.59375pp | +8.59375pp | 两者通过 |
| markov_iid | −0.78125pp | −0.78125pp | 两者通过 |
| forced_iid | −0.78125pp | 0pp | 两者通过 |
| static_long_shift | +22.65625pp | +17.1875pp | 两者通过 |
| markov_high_hazard | **−4.6875pp** | **−3.125pp** | **两者拒绝** |
| double_switch | 0pp | 0pp | 两者通过 |

总体均值为正不能抵消保护族回退。高切换场景H为4修复/16损失，E为4修复/12损失；数值复核通过并未解决任务保持问题。协议以镜像seed对为统计单位，保守区间保持原样。此处是上游运行的身份核对与审阅，0根新执行；原provider为HeptaRuntime ROG CPU fallback，不能记成新的Colab成功。

来源：[预冻结协议](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/PROTOCOL_ZH.md)、[结果摘要](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/SUMMARY.json)、[独立检查](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c5623ed32d7597f9e06e07064596ab5c579cc114/tools/hcsn/posterior_validation_20261230_r4/results/INDEPENDENT_CHECK.json)。

### 3.3 有限数学结论与实际接线

若有效编辑d、正尺度s_j满足c=Σ_j s_j|d_j|，则给定特征行u有：

\[
|d^T u|\le c\max_j|u_j|/s_j.
\]

这是编辑增量的逐行界。未来统一保持还需要未来特征上界、parent有效margin、状态生成误差及部署输入范围；有限TRAIN的RMS和面板margin不自动提供这些条件。

若η是真实条件概率P(Y=1|history)，相同信息下的Bayes决策d*满足：

\[
R(d)-R(d^*)=\mathbb E[|2η-1|\mathbf1\{d\ne d^*\}].
\]

这个结论要求正确生成律。当前bank为有限HMM混合，而六场景含网格外参数及确定翻转，不能将其后验当作所有实际场景的真条件概率。下一候选要明确区分表示改善、模型错设与新增状态作用。

运行时存在三套不同合同：旧读出F32[2,24]；本轮研究F32[2,28]；生产Stem的F32[28,width+7]。同样出现数字28不代表兼容。旧model.py全文绑定runtime_id；生产Owner固定加载Stem。需要独立版本和严格shape/dtype/特征顺序/来源检查，完整冻结过滤状态，定义终端事件只执行一次，并保证trial/CAS不修改共享缓存。224字节研究权重不是完整在线状态或运行成本。

### 3.4 对保持失败的精确诊断与有条件准入

V26只读取R4已保存的1536行、768镜像对，重核12组原质量比较。高切换族中，parent与last虽都正确196/256，但有36个不同预测，分别18次修复、18次损失；相同准确率不能推出逐行等价。在源协议给定生成律下，last与真实Bayes决策一致。逐行精确条件风险给出parent、H、E相对该决策的样本条件超额风险约0.03792848、0.07562376、0.06811319。该量对固定观察逐行积分标签条件分布，既不是新样本准确率，也不是总体风险置信区间。

V27证明了一项明确有前提的保留门。设真实条件均值为m=E[Y|X]，原决策b与候选c取±1；当c≠b时，条件风险差为−cm。若有确实覆盖m的区间[l,u]，只在c=+1且l≥0、或c=−1且u≤0时更改，条件风险不会增加。对给定参数范围的二状态过滤，四角包络和观测更新的单调性给出递归覆盖。实际有限检查覆盖6138个前缀、42966次包含关系；允许全范围翻转时，门非常保守。错误参数范围在“++−”上的反例会放行真实风险增加1/5的决策，因此参数覆盖是必须验证的前提。

来源：[V26完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-01664f68c2408191a78d841fda04b882_8da960a3c0b48191a74898256d846263&account_id=personal)、[V27推导与精确检查](https://chatgpt.com/library?file_id=libfile_fde3_f-309d102ca35c8191bbb18bdf72b1118d_8da960a3c0b48191a74898256d846263&account_id=personal)。

### 3.5 Q30概率支持丢失与静态子模型修复

对ce74中的原整数参考，V29R1检查K=1、h=0、p=3/4、均匀先验下两条构造观察路径：32个同号观察后接33个反号观察及其镜像。Q30状态在第19步归零一个分量；h=0时，归零分量成为吸收边界。第65步整数决策与精确Bayes决策相反，条件错误率3/4与1/4相差1/2。证明使用原递推；实际130次更新及24项边界控制共979项检查退出0。路径具有正概率，本文没有估计它们的总体出现频率，也没有将参考行为称作原生实现不一致。

原V29的终端摘要仍保留，但其73198字节完整结果在临时文件系统重连前未持久保存，已丢失。V29R1是明确的新复验，保存了45128字节新结果；两条路径摘要与旧终端完全相同，不声称恢复了旧结果正文。

V30在这个静态子模型中改用有符号计数D=n₊−n₋，不再用定点概率表示决策状态。令Q=65536，p表示Q16整数参数；后验赔率为(p/(Q−p))ᴰ，精确决策为(2p−Q)D>0时取+1，否则取−1。固定p、均匀先验、h=0的全部合法历史均满足此推导。游标最多2³²−1时，绝对乘积不超过65534(2³²−1)<2⁴⁸，足以用有符号64位整数精确表示。20字节BSC1格式绑定p、游标与D，并校验范围、奇偶及溢出。

参考实现实际退出0，执行502328项算术与状态谓词检查：全部65535个合法p、131070个单观察状态、11055个计数网格状态、21450个网格更新、两条构造路径、四个最大游标状态及14个拒绝控制。它闭合的是这个子模型的精确决策表示；不是后验概率计算、一般Markov/混合模型、生产ABI或Owner采用。未更改原Q30内核，0新统计样本、0原生编译、0训练和0线上采用。

来源：[V29R1完整复验](https://chatgpt.com/library?file_id=libfile_fde3_f-cab675aa800c819196ab07ad9411f6c6_8da960a3c0b48191a74898256d846263&account_id=personal)、[V30证明、实现与实际检查](https://chatgpt.com/library?file_id=libfile_fde3_f-d6ca1faa64ec81919bc10403ede195f4_8da960a3c0b48191a74898256d846263&account_id=personal)。

### 3.6 最新研究与生产进度的区别

ce74新增材料包括非负后验编辑R5、定点belief、语义权重编译和金融反馈field。R5原Colab任务d6274ae5-16fd-4f44-bc77-5d26193f0a6a仍有未知终态；取消意图不等于已停止，不新建key重放。单行Farkas未取得见证或给定预算下的局部数值，不能证明联合约束可行或不可行。

定点belief公开恢复记录包含95次受控调用（60 kernel、35 integration），不是95个独立任务；语义编译器固定六个F32案例和18个拒绝控制也不构成跨任务质量验证。金融field已有Colab 12/12实际结果，保留源STATUS中的冻结前0执行语义，不能用旧STATUS否认后来的RESULTS。Phase4 Agentd Cell提交、动作、同一LedgerWriterV2和Artifact CURRENT仍需普通入口证据；本次457项增量没有改变codex-rs生产源码。

来源：[V28全文与增量原件](https://chatgpt.com/library?file_id=libfile_fde3_f-928560fc4bb48191b179a8a45001e18e_8da960a3c0b48191a74898256d846263&account_id=personal)。


## 4. PoN共识与系统安全

### 4.1 当前共识的准确含义

当前目标pon-nakamoto-v1包含独立区块有效性检查、累计已验证required work的分叉选择、难度调整和概率确认。旧PoCO-BFT已退出开发目标；现行配置关闭validator voting、quality-weighted chainwork、自动BFT fallback及自动hash-only fallback。Hepta-PoH在文档中指共享智能系统，不是另一套隐藏投票共识。

共享智能系统要分别建立：对象字节取得、评价通过、链收录、本地有权采用、真实使用和结算。链排序不能代替其他业务事实。历史训练贡献、模型质量、内容可用性、执行收据和新鲜共识工作也各有不同声明。

本轮继续处理防御性工程和功能正确性。涉及破解密码保护、原语硬度或量子攻击研究的部分不开展；B25保留未执行与未闭合，不能删除该lane后称原门通过。未满足的共识工作资格不由其他组件测试补齐。

来源：[PoN协议概览](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/protocol/pon-nakamoto-v1/README.md)、[明确选择与关闭项](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/config/pon-nakamoto-v1.json)。

### 4.2 工程验证的关键边界

| 边界 | 需要成立的条件 | 当前距离 |
|---|---|---|
| 区块与执行 | 版本、长度、规范化编码和资源门先于昂贵处理；确定性迁移、错误身份、恢复路径可重放。 | 多个局部原生profile已验证；完整普通入口与持续负载仍独立验收。 |
| 质量与模型来源 | 提交绑定源模型、授权任务、评价版本及保持集；评价与贡献者职责区分；奖励关联实际采用和用途。 | 最新新观察存在保持失败，长期跨来源/类别净收益开放。 |
| 激励与重复计费 | 一个语义操作、一次采用、一次可结算用途有一致身份；撤销、重组、重试和冷重开不重复付款。 | Credit/Owner局部功能推进，完整业务流水尚未同树闭合。 |
| 节点独立性 | 字节身份、发布来源、使用许可、运营者独立性各自有证据。 | 多个公钥或多台自有设备不能直接视为独立运营者。 |
| 外部副作用 | 概率确认、资金成熟、本地授权和外部ACK顺序明确；未知执行经过对账。 | 局部进程退出用例不等于任意断电、外部执行或生产服务资格。 |
| 故障输入成本 | 消息/并发/队列/对象预算有界；取消和回收真实生效；拒绝路径成本有测量。 | 零压力控制不代替原压力门，平均速度不代替尾延迟。 |

经济兼容性还需要完整成本账：贡献者训练/编辑成本、评价者验证成本、保存者带宽和保留成本、真实用户收益与资金来源。对同一模型的重复包装、无效版本累积和未使用对象不能仅因有收据就获得同等长期奖励。这里提出的是应实现并验证的计费合同，不把它当作当前已具备的机制。

## 5. 去中心化模型权重与Cell分发

### 5.1 BT方式可行的部分

分块、按内容定位、多peer并行获取适合不可变模型权重。BEP5的DHT返回peer定位信息，BEP52描述v2文件树与piece layers；模型版本还需要完整语义依赖。

一个release manifest应同时绑定：版本和父版本、Cell/张量角色与坐标、dtype与字节序、layout、tokenizer、路由器、连接器、量化尺度、runtime ABI、必需依赖及验证后的对象摘要。接收方要在组合前校验这些条件。

设版本V的依赖闭包为D(V)，节点已取得且验证的集合为S。可加载至少要求D(V)⊆S、所有必需角色唯一、连接兼容、布局与ABI一致。全网Cell数量多或已取得大部分字节，并不自动满足这些条件。每次加载固定release根，CURRENT在准备完成后原子切换；运行中的owner持有明确版本，不能混装不同版本的同名Cell。

来源：[BEP5](https://www.bittorrent.org/beps/bep_0005.html)、[BEP52](https://www.bittorrent.org/beps/bep_0052.html)。BEP52页面仍标记Draft，本文不改称正式已接受标准。

### 5.2 现有证据与分布式系统缺口

已有固定版本互补分片、metadata和runtime wheel分发、源离线typed重开、选定Cell原生消费，以及真实HCSN四模块权重和状态续接。固定6成员HCSN对象的P2P传输和离线6F消费有完整原件，对应负控制未调用模型。固定3-of-6离线codec在128子集检查中84次恢复、44次按条件拒绝，范围是该对象与codec。

上游C27两主机发现/故障切换属于同一运营者；本轮V83是固定源码物化。这些不建立公网独立保存者、长期保留、全网完整模型拼装或生产CURRENT/FinalUse业务闭环。内容摘要验证解决字节身份，持有一张对象目录或peer列表也不证明这些对象在未来仍可取得。

数据面应让小metadata和大权重分开排队，优先所需Cell，支持多源并行、热Cell预取和不可变缓存。增量权重限制父依赖链长度，并定期形成可独立恢复快照。版本垃圾回收必须考虑活动owner、rollback窗口、冷重开依赖和未结算用途，不能只按最新版本覆盖旧块。

下一轮验收应包含独立运营者、冷/热缓存、错误版本、缺失必需Cell、部分节点离线、发布者离线、缺片修复、撤销和新进程恢复。副本数只在故障域独立性有证据时才有对应含义；复制到三台同一控制者的机器只能作为部署功能测试。

## 6. 吞吐与架构重构

### 6.1 当前性能结果能说明什么

V27R1固定到达短突发完成18场景、14016次模型调用、576逻辑请求；基线158提交/130busy，候选288提交，九组持锁时间均缩短。但两组重放更慢，另有一组响应p95约为基线3.092倍。每场景仅32请求、64Hz、到达窗口0.484375秒，使用tmpfs；不能据此报告生产链TPS、物理持久化或WAN扩展性。

新R4记录核心、bank、特征、读出、冷消费和独立检查成本。核心与bank时间包含在完整观察时间内，不能重复相加；字段点积的速度也不能省略状态更新、数据移动、对象验证和采用成本。完整字段2×28仅224字节不代表模型在线执行只需要224字节状态。

### 6.2 有效吞吐的定义与实验

同一请求cohort应分别报告接收、有效、确认、质量准入、采用和真实使用速率，同时记录失败、取消、重试、返工和队列长度。条件概率分解可写为：

\[
\lambda_{used}=\lambda_{offered}p(valid)p(confirmed\mid valid)p(accepted\mid confirmed,valid)p(adopted\mid accepted,\ldots)p(used\mid adopted,\ldots).
\]

它不需要独立性假设，但不能把不同时窗的计数机械相乘。对资源k，到达率λ、每请求平均需求d_k和可持续容量C_k至少要满足λd_k<C_k；这个必要容量条件本身不保证尾延迟或公平性。

正式benchmark应固定源、协议、模型规模、输入分布、节点和网络条件，持续注入直到稳态或明确饱和；同步记录CPU、内存、磁盘、带宽、验证成本、状态增长、恢复时间与p50/p95/p99。权重分发还应测首次可用Cell和完整可加载模型延迟。仅给处理空块、少量内存请求或单机局部kernel的速度，无法判断完整系统吞吐。

### 6.3 保留与重构

| 应保留 | 应重构或补齐 |
|---|---|
| 明确类型/版本/来源、规范化对象、确定性replay、持久intent、独立见证、owner生命周期与CAS。 | 训练/编辑、评价、权重可用性、链排序/结算、本地授权/采用分为可独立测量的层，交接责任明确。 |
| 内容分片、typed解码、断源重开、原状态迁移与恢复边界。 | 完整release依赖图、独立运营者发现/保留/修复、持续访问缓存与版本回收。 |
| 固定来源测试、质量门、资源账、失败与原始证据。 | 普通业务入口贯穿RunStart、实际forward、评价、发布、确认、采用、FinalUse、Credit及冷重开。 |

```mermaid
flowchart TD
    A["授权任务与普通请求"] --> B["类型化轨迹与候选编辑"]
    B --> C["独立质量与保持评价"]
    B --> D["P2P Cell数据面"]
    C --> E["链上版本与确认记录"]
    E --> F["本地授权与版本采用"]
    D --> F
    F --> A
    F --> G["FinalUse与Credit"]
    G --> E
```

### 6.4 可借鉴的共识设计

Bitcoin-NG将leader election与transaction serialization分开；Prism分解提议、投票和交易传播职责。可借鉴的是让必须串行的排序和可并行的数据传播分别扩展，不能直接继承论文的性能数值或安全条件。Narwhal/Tusk与Bullshark提供了数据传播与排序分离的另一组设计经验，适合在相同业务负载、带宽和节点条件下比较。

当前项目边界禁止外部/备用共识引擎，因此这些需要独立协议设计与验证，不能暗作运行时fallback。优先补齐当前普通入口和持续测量，才可判断下一步收益来自共识顺序、权重网络、验证工作还是状态存储。

来源：[Bitcoin-NG，NSDI2016](https://www.usenix.org/conference/nsdi16/technical-sessions/presentation/eyal)、[Prism，CCS2019](https://doi.org/10.1145/3319535.3363213)、[Narwhal and Tusk，EuroSys2022](https://research-explorer.ista.ac.at/record/11331)、[Bullshark，CCS2022](https://research-explorer.ista.ac.at/record/12229)。

## 7. 后量子防御工程

当前不能宣称整条链完成端到端后量子资格。五项资格旗仍为false；普通消费者、身份、协商、轮换、持久恢复和迁移是否一致采用目标标准，需要逐个实际调用方核对。一个库可调用、一个对象编码通过或一个历史corpus存在，不能证明所有生产路径完成迁移。

这里继续核对既有标准库集成、算法/参数标识、规范编码、版本协商、密钥轮换与撤销、旧状态恢复、混合过渡合同和跨实现功能互操作。密码分析、原语硬度评估、量子攻击算法与破解研究不开展，相关未执行项不标闭合。

清单需要覆盖交易和发行身份、peer握手、治理/升级、权重发布、评价者身份、恢复根和历史离线对象。旧字节的兼容与迁移由明确版本合同决定，不能仅替换一个签名函数后沿用旧验收。

## 8. 接续执行与原闭合条件

1. **推进已具备前件的工程执行。** B05基于实际V70新ELF完成B71的原Clippy和八例资格；测试是否通过只依据真实终态。P2P将V87已核19对象精确导入，再单独通过原M20提交与push门。C完整原件已恢复，继续真实业务接线。未知执行不自动换key重放。
2. **推进实际消费者生命周期。** 2×28 loader及保存行只读消费者已通过固定资格；下一接口显式声明external retained-history，验证租约、撤销和只读状态不变。普通Owner在线28维特征生成、终端一次性、冷恢复和真正采用继续单列，保持numeric32→Stem合同。
3. **解决动态质量与表示误差。** 继续根据V26逐行诊断和V27有条件准入构建候选；静态子模型已有V30精确计数表示，一般Markov/混合模型单独研究。预冻结训练、选择和新验证职责，保留强基线、状态消融及每族保持门。同一失败heldout上的推导与调参不增加独立验证样本。算力优先正式HeptaRuntime Colab/Kaggle，使用实际可用资源并保持原请求身份。
4. **完成同一双仓普通业务流水。** 固定输入、数据授权、候选、评价、发布、确认、本地采用、下一普通请求、FinalUse、Credit和新进程重开由同源的一条运行串起。组件控制、mock和手动拷贝对象不代替业务验收。
5. **扩大独立运营与持续负载。** 在明确运营者、网络和费用条件下测量权重保留、来源离线、缺片修复、持续请求和状态增长；以实际故障域计算覆盖，保留负结果。
6. **继续长期研究。** PoN未知参数与证明义务、跨来源/类别稳定收益、状态/激活全成本及完整后量子迁移均需独立证据。原记录中的18个未知参数与13个证明义务不凭记忆补造名称，也不因概念可行而标已完成。

矩阵维持原31个id、capability和closure_condition，只修改当前状态与证据。指定profile已满足的项保留其完成范围；普通入口、独立公网、持续质量等后续条件仍在原行中。

## 9. 原件保全、时序与交付

执行环境曾断连；恢复后持久workspace中的V23主报告与CSV摘要一致，而先前/tmp和/a053-retained临时副本已丢失。Git与Library中已保存的原件仍可恢复。C按现在实际保留块重新盘点，不沿用重连前剩余数量；重新取得原版本日志不算重新运行。没有把副本恢复回填成旧未知请求的终态。

原d02研究发布共138新增文件、109唯一blob；16a发布再增25文件、334012字节。三份大行JSON使用可逆gzip并固定mtime=0，原字节摘要和恢复路径在LARGE_EVIDENCE_MAP中；完整原ZIP保留于Library。没有修改仓库大文件阈值或allowlist。真正just fmt执行退出0，但规则没有匹配Python格式组，因此不称Python全面lint或全仓CI。

| 原件 | 身份与范围 |
|---|---|
| [Trillionnium_Chain_Audit_V23_Complete_History_20261229_a053.zip](https://chatgpt.com/library?file_id=libfile_fde3_f-47d6473e512c8191b539ef4324b80ca8_8da960a3c0b48191a74898256d846263&account_id=personal) | 114850B，SHA256 385c1f3f88913bf5ad3bd3237ab031e362987b55ab28015ce4705882a0e76a00；旧主报告243853B、CSV8852B，原字节与Library V23一致。 |
| [研究发布完整回执V35](https://chatgpt.com/library?file_id=libfile_fde3_f-a328fe37e6848191a2e3d8a4046b0cfe_8da960a3c0b48191a74898256d846263&account_id=personal) | 231成员、1220653B，SHA256 c9446a1b73af2f775b2696ac51eb6af296b16942f58960abe988f4f3f0c29646。 |
| [V34完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-bb35dc94c8408191b5c57ffa8f16a67e_8da960a3c0b48191a74898256d846263&account_id=personal) | 41成员、1674416B，SHA256 8b6713372c27461fdf8ca9ab7d53af35c1d9c2f129d4272b1779fc7fc37d2251。 |
| [V36完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-0bfa52064fd48191b3fb48208ec7f25c_8da960a3c0b48191a74898256d846263&account_id=personal) | 41成员、1865571B，SHA256 a8a6d55efd8804330041b755fe32074f1d6a0766db0c1b7b1df6a756a8bdcde7。 |
| [运行时接口合同](https://chatgpt.com/library?file_id=libfile_fde3_f-3ae0576dc3988191ab186332bada449c_8da960a3c0b48191a74898256d846263&account_id=personal) | 旧读出、研究读出与生产Stem的完整区别，15727B，SHA256 039bba48c3d6789476b448c7c79aec2126b4ac9759b44bf322a73f93240b820b。 |
| [P2P V83完整原件](https://chatgpt.com/library?file_id=libfile_fde3_f-66805b70ef08819186b1a6150e912667_8da960a3c0b48191a74898256d846263&account_id=personal) | 159成员、3040799B，SHA256 1ca867e34147e3c8df239780094c0395aad06d136d9e3ef3e43a0ed3482e67e1。 |
| [M20固定候选包V84](https://chatgpt.com/library?file_id=libfile_fde3_f-385456adfda48191b09518303a9495b1_8da960a3c0b48191a74898256d846263&account_id=personal) | 43成员、1337494B，SHA256 c771c50a25b6535fa1d88330e1a342d30677b42a37bae5c23ab6adfe4e540932。冻结不等于实际提交。 |
| [B05原失败与两份完整只读盘点](https://chatgpt.com/library?file_id=libfile_fde3_f-e9e7e893958c819187ff6ea110d99fc1_8da960a3c0b48191a74898256d846263&account_id=personal) | 120成员、2167207B，SHA256 2a40c43ce376942905260a535e7b2ee9127265d671ae498061f3e24e5409d79d。 |
| [B05固定依赖恢复包V65](https://chatgpt.com/library?file_id=libfile_fde3_f-b413bfcb6c1c8191a2394e0779365a1d_8da960a3c0b48191a74898256d846263&account_id=personal) | 16成员、435568B，SHA256 76af41da2f55ed666803faedc9fdb5f9f0988b8b1f850240f8e5db5f4be776eb；只恢复126缺项，0B测试。 |

研究发布基线：[16a4db7](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/16a4db7dd4dd0446413829446440f1e05f7b276f)。Owner修复：[b7315fb](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b7315fb361cf22f8302f6c72b1ca7fc3b64aedab)。两者均有独立分支与来源，没有改记为main已合入。

每次推进都依据上一结果处理具体缺口；没有创建小时续研任务，也没有用长时空转作业替代推导、实验与工程验证。
