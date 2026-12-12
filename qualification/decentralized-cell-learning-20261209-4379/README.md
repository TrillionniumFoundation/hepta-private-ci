# Hepta 去中心化 Cell 学习：研究原件与准入部件

## V13 在线写入的代价、授权撤回与跨环境重建

- [OpenAI Agents 与 LangGraph 的离线组合](integration_v8/agent_cross/README.zh-CN.md)在 16 个状态的受控世界里，以两个框架记录的 64 条单步转换解出 176/176 个未示范多步目标，任一单源只有 16/176。记忆表加同一搜索算法也解出全部目标。撤去一个授权组后回落，重新授权并演示可恢复。
- [300 次接入的同解对照](integration_v8/acceleration/README.zh-CN.md)表明，逐轨更新时维护逆矩阵比重解快，32 条一批时重解更快。控制提交频率、参数、预热和输出一致性后，仍需结合真实到达量选择算法。
- [压缩编辑和三域迁移](integration_v8/stream/README.zh-CN.md)给出单项收益和共同写入的谱界。384 行在电信 m 上用 0.300 秒完成 300 次更新。再冻结设置做 15 次跨来源对照，均分 68.96%，全维编辑为 69.94%，残差反传为 70.36%。旧任务的边际增益不能直接相加，也不能替代新任务验证。
- [离线副本](integration_v8/agent_replica/README.zh-CN.md)断联期间得到过期决策，追平后日志仍有撤回行。[按有效组恢复](integration_v8/agent_replica2/README.zh-CN.md)只拉取两条有效行，验证了逻辑删除与恢复，未验证介质擦除。
- [精确舍入](integration_v8/dyadic_exact/README.md)和[HeptaRuntime Kaggle 交叉复算](integration_v8/dyadic_cross/README.md)分别核对 1,152 个小头系数和手写数字读出。两环境普通求解有 0/144 个小头逐位相同，验证修正后 144/144。数字分类均为 339/397，普通直接解速度更高。

~~~sh
python -B verify_sources.py
python -B integration_v8/acceleration/verify.py
python -B integration_v8/stream/verify.py
~~~

限研究目录。没有启用生产采集、结算或训练权重替换。以下为[上次提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/02f454df37067a7c00124707d2d6a01932dd3f3b)及历史批次。


## V12 离线 SDK 接入、第三域在线更新与完整数值界

- [官方 SDK 接入](integration_v8/agent_live/README.zh-CN.md)使用本地确定性教师，真实调用 Runner、审批和回调。14 个教师会话中 7 条样本生效。学生实际选择工具，4 项测试撤回前全对、撤回一组后 2 项正确，参数与独立冷训一致。两个在途会话授权撤回后，迟到结果没有新增事实。
- [电信实验](integration_v8/telecom/README.zh-CN.md)从六组公开归档得到 50,819 次可见决策。训练新教师使用 300 条轨迹的实际开闭时刻，峰值重叠 57 条。六种更新和 11 个快照对 705,540 次冷解预测完全一致。新来源的有序元组得分从 58.06% 提至 66.39%，原三来源共用新头会退步。按已知来源分派可保持旧输出。隐藏来源后，首次出错才切换的保留规则能保持整轨迹命中，代价见[推导](integration_v8/telecom/PROOF.md)。
- [HCSN 整轨与岭头误差](integration_v8/dyadic_bounds/README.md)从冻结参数和新序列重建实数参考。在原正则 0.01 下，粗上界只保证 18 个布局，投影上界与直接区间均覆盖 32 个布局。更弱正则与更严格门槛有反例。

~~~sh
python -B verify_sources.py
python -B integration_v8/telecom/verify.py
~~~

SDK 和整轨数值复算请在临时副本中按各自说明运行。真实账号、生产模型和链端采用均未启用。以下为[上次提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/500ea20f969f9d3370726597c0b9d75193e2bfe5)及历史批次。


## V11 从可见轨迹到有向分派与自主增边

1. [固定每轮 204 条轨迹](integration_v8/interaction/README.zh-CN.md)后，五来源轮换比原双教师均分高 2.52 个百分点。开发集对所有分组和有向边的选择在共同留出集上的优势有限。知道教师来源时，独立交叉熵头 68.38%，定向共享岭头 68.82%，差值区间跨零。
2. [HIA 分派](integration_v8/hia_graph/README.zh-CN.md)将有向选择编译为不同的两个产物。服务比较通过 64 个例子，字节数相同。两份原生函数各遍历全部 65,536 种输入，九个槽位在 9,659 个留出前缀上量化预测无变更。未启用服务采用。
3. [航空闭环](integration_v8/closedloop3/README.zh-CN.md)的硬图在扩展档案中缺一条边，丢失 144 个任务。开放回退恢复 1,398 个任务。空图也能长出 14 条边，减少提议但增加工具读取。另对旧航线面板做勘误。跨夜中转旧实现使用首日库存。按第二程实际日期修正后，5,320 组中的 588 组最低价或可用性变化。历史 V8 结果只对应旧模拟器。
4. [第七次私有 Kaggle 复核](integration_v8/dyadic_kernel/README.md)采用新 33 条序列，动态分组和奇数批。原生仅 1/8 种布局与自身单例全字段位同。补齐、拆单和固定序稀疏计算各自 8/8 位同，三个版本的基准值有别。

~~~sh
python -B verify_sources.py
python -B integration_v8/interaction/verify.py
python -B integration_v8/hia_graph/verify.py
python -B integration_v8/closedloop3/verify.py
python -B integration_v8/dyadic_kernel/verify.py
~~~

[上一版提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/65e025b5011bc38d07425476f28f5285062cf8fe)及各批原始结果继续保留。


## V10 五教师迁移、批宽与查询收益

[五教师原始数据和复核](integration_v8/general/README.zh-CN.md)覆盖两个公开模拟基准的历史代理输出。共同留出的 17 个档案共 744 条轨迹。剔除无用户输入的开场并同步调整历史后，冻结双教师头对新来源的动作得分为 62.49%。按五个来源统一评估，双教师为 64.03%，联合五教师为 66.27%，旧来源下降 1.41 个百分点。31 个非空子集、75 种单步扩充中有 14 种退步。每个教师训练试次数相同，总量不同。

[第六个独立 Kaggle 结果](integration_v8/dyadic_scale/README.md)覆盖 32 条新序列和 48 种组合。96 个统计重解经整数复核。相对原生单例的扩展数值门通过，逐位差异另可定位到 9×9 增广矩阵。仅替换 6×6 的吸收列无法保证完整状态的逐位一致。

[零售询价试验](integration_v8/closedloop2/README.zh-CN.md)中的 99 个留出询价，目录建议将总调用从 470 降至 459，节省全部来自一个模拟档案。遮蔽同款证据后，特征模型比预定静态排序多查 6 次。训练获取、复用边界和动态库存须单独计入效用。

~~~sh
python -B verify_sources.py
python -B integration_v8/general/verify.py
python -B integration_v8/dyadic_scale/verify.py
python -B integration_v8/closedloop2/verify.py
~~~

保留 [V9 交付](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a1963bd471cd4d9d8cb9af669ad54a702eb504f8) 和此前材料。下列记录中的文件数均与对应版本配套。



## V9 首次到达概率修复、真实教师状态和零售闭环

本次在 integration_v8 下扩展同一组可复算脚本，并保留 V8 原件。固定 V8 提交为 0ab9d5387090ded24c1852412765f333b967bbb6。原生产代码、运行开关、链仓和其他分支保持原状。

| 结果 | 研究入口 |
|---|---|
| 原 V2 的参数超差在冻结输入上可定位到指数矩阵下吸收列。独立 Kaggle 任务的 V3 同版本精确汇总通过原 10⁻¹⁰ 门。18 阶固定列算法消除四个锚的批宽差，1,285 个合成矩阵均复查 | [数值推导](integration_v8/dyadic/README.zh-CN.md)和[真实回执](integration_v8/dyadic_run/README.md) |
| 同一两层模型直接求两块权重得到 58.89%，交叉熵反传 66.62%。保序连接可恢复 66.82%，与单层岭头相同 | [实测与修正](integration_v8/bp_real/README.zh-CN.md) |
| 168 种代理状态经 Qwen3-0.6B 实际编码，模板单独预测为 58.22%。压缩计数可降上行量，但同一模板的信息上界为 62.67% | [编码](integration_v8/runtime_tau/README.md)、[聚合与增量重解](integration_v8/codec/README.zh-CN.md)、[可辨识性](integration_v8/adapter2/ALIAS.zh-CN.md)和[计数状态](integration_v8/adapter3/README.zh-CN.md) |
| 在新供体上，逐组投票在 975,375 个双组重标中误放 265 个。经有条件的路径一致性恢复后全部通过 | [独立供体](integration_v8/transfer/README.md) |
| 在 33 个自主只读零售任务上，历史模仿只完成 7 个。规则示范蒸馏和直接规则各完成 33 个。真正需要库存的 26 个任务中，纯档案模仿为零 | [模拟器和独立复核](integration_v8/closedloop/README.zh-CN.md) |

先在只读目录核对原件，再复制到可写临时目录做复算。下列命令不向外部服务发起任务。

~~~sh
python -B verify_sources.py
python -B integration_v8/closedloop/verify.py
python -B integration_v8/dyadic_run/verify.py
python -B integration_v8/dyadic/replay.py
python -B integration_v8/runtime_tau/reproduce.py
python -B integration_v8/transfer/reproduce.py
~~~

以下为历史交付记录。各批文件数及状态以相应提交的清单为准。



## V8 公开轨迹、原生读出与路由实验

所有变更均位于 qualification 研究目录。保留本次增量前的提交 82322aaa6dc07030fb611e74b0c1fb14ec922b47 供核对。下文 V3 至 V7 各项的文件数、旧运行状态与结论对应各自提交。没有改写旧失败记录。

| 入口 | 这批完成的验证 | 仍需解决 |
|---|---|---|
| [历史代理学习](integration_v8/teacher/README.zh-CN.md) | 1,980 条公开模拟轨迹，留出 384 条，5,090 个动作。共享岭头 66.82%，完全一致的可见类别序列 7 条 | 新授权用户、学生状态分布、工具参数及整项任务成功 |
| [推导](integration_v8/teacher/THEORY.zh-CN.md) | 固定读出可逆汇总，按原目标选跨块模态，任意删除的精确回放覆盖 | 新结构自发分化、未见收益和真实通信成本 |
| [撤销](integration_v8/adapter/README.zh-CN.md) | 浮点更新有 1 个冷训摘要反例。同版 Q30 重聚合与 Q24 头在 854/854 例一致 | 生产多所有者持久撤销、去重与模型迁移 |
| [实际新头](integration_v8/adapter2/RECEIPT_Q30.json) | HeptaRuntime Linux 资格程序 54 批、79,258 个整数分数逐项相同，74,168 个竞争间隙复核 | 原生证据限历史特征和冻结模型 |
| [两轮 Kaggle](integration_v8/runtime/README.md) | Qwen3-0.6B 真实前向，首批留出 24/24，独立反向干扰题 35/48 | 更广泛的真实供体和非平衡角色 |
| [HIA 原生路由](integration_v8/teacher/hia/native_run.json) | 5,330 次原生调用，静态时刻表筛选把工具调用从 9,138 降至 4,419，保留 4,375 个最低价命中 | 时刻表变化、策略优于结构基线、真实服务收益 |
| [组合查询](integration_v8/post_v7/circuit/ARITY_THEOREM.zh-CN.md)与[复核策略](integration_v8/post_v7/optimal_review/README.zh-CN.md) | 延续 V7 的有限查询界、可核验宽度和顺序核验 | 有效独立来源和真实预算 |

以下命令在此目录只核对已留存的记录。实际运行 HIA 共享对象和完整模拟的说明见上方历史代理学习入口。模型归档和源码摘要按原始字节固定，复算时请在可写副本中操作。

~~~sh
python -B verify_sources.py
python -B integration_v8/teacher/verify.py
python -B integration_v8/adapter/verify.py
python -B integration_v8/adapter2/verify_q30.py
(cd integration_v8/runtime && sha256sum --quiet -c CHECKSUMS.sha256)
~~~

此版本继续作为草稿接受审阅。生产在线学习、链上有用功结算、基础模型成形和全面替代反向传播均未获准入。



本目录固定了此次审计得到的可复算研究材料：线性权重编辑内核、已有 SCAN 实验的完整 BP 对照、实际 Q24 CellHead 编辑与 Circuit 冷恢复、Cell 路由稳定性推导，以及一个冻结 HIA 整数检查程序的正式证明与原生执行。其中包括真实 HCSN producer 的失败与修复记录、两个实际特征域的精确数值审阅、原 owner 的 Objective 语义输入和签名 Episode 绑定，以及不伪造 Outcome 的有界 Decision 只读视图。V4 还核验了显式新 producer 版本的只读 native consumer，给出固定行撤销及样本空间求解边界，并保存受管 Qwen 权重身份和依赖超时原件。源码和顺序补丁均供审阅；本 PR 的全部变更仍限于 qualification 目录，未激活生产在线训练入口或链上奖励。

仓库基线为 `7b19b2269f57776d464d0f5364dd601a2765ba2b`。所有修改限于本目录。相邻的链侧研究改动在 [Trillionnium-Chain draft PR #1090](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1090)，其准入与共识边界应单独审阅；[原发布回读](audit/chain_publication/PUBLISH_DELIVERY.json) 固定 head `e88f40b549bc7ed5c27157279fb11ee54b516926`、tree `48166a8ad5eb9c712826829a11cdadc969d7a839`，该 PR 的目标是已有研究分支，未激活 main。

## 当前进度 V7：在线读出、角色耦合和有成本的验收

| 问题 | 实验或证明 | 边界 |
|---|---|---|
| 每个前缀都交付一次线性头 | 首版三角追加慢于重解；小样本重写后，3072 维首提议 / 公开正例的 8 前缀总中位时间 263.422 / 294.611 μs，较两种批量布局中更快者约 1.865× / 1.705×；无 top-1 差异 | 8 个已曝光拟合入口、同精度、同交付次数。若只交付最终模型，不应向批量法收取额外 7 次求解费 |
| 重复键和撤销 | 固定 8 键、每条模拟流 4096 个带号事件；保留首次正则化写入副本的失败。修复后 168 个检查点中 162 非空过原门、6 个全空返回空值 | 仅 8×4 个计数不足以证明真实来源、授权或去重；重复事件不能代替新任务 |
| 内容与跨键连接 | 13 个实际旧探查，4 个单例在任务内中心化后全部消失。改用绝对反馈后出手且公开通过从 5 次升至 7 次，去单例又降至 5 次。三组切断跨键块均未改变动作 | 有非零计算边、拟合目标改善，没有证据说明边本身新增成功。共享全候选头的 8 个已曝光选择各可被某个单次错标改变，同一次错标最多改变其中两个 |
| 按整组或任意子集放行 | 固定六角色全过才放行，与按角色分别放行是不同合同。M=32、每角色 2 错的固定模式下，事前一次抽齐、首次失败停止，按角色查完再换的期望净值由预付 −41.993 改为 +14.291 ticks。任意子集的旧 9 簇例可在读标签前免掉 8 ticks | 要求未执行费用可取消、不可重抽。无望筛查只允许早拒。检验不能代替真实收益、诚实来源与长期结算 |
| 真实输入边界 | 固定代码中终态通知仅有最后消息摘要或空，不能恢复完整工具轨迹。签名 fixture 的后续托管提交遇 HTTP 499，状态 MAY_HAVE_BEEN_SENT，回收 0 件 | 本次调用数与费用未知，未重复提交，也未把上一批向量套到新的签名输入 |

[映射](CURRENT_PROGRESS_V7.json)和[台账](integration_v7/BLOCKERS_CURRENT_V7.csv) 为当前入口。57 项为 **16 CLOSED_LOCAL、11 QUALIFIED_COMPONENT、7 OPEN_INTEGRATION、17 OPEN_PROTOCOL、6 OPEN_SCIENCE**。7 行更新证据或剩余条件，状态未提升。219 个引用、150 个不同 SHA-256 已核实原件与包内位置。

### 审阅入口

- 在线读出：[每步变化](matched_head/PREFIX_RESULTS.zh-CN.md)、[字典压缩](matched_head/COMPRESSED.zh-CN.md)、[错标敏感度](matched_head/CONTENT_COUNTERS_AND_SENSITIVITY.zh-CN.md)、[仅观察过的候选](matched_head/observed_edges/OBSERVED_EDGE.zh-CN.md)、[单例消融](matched_head/SINGLETON.zh-CN.md)。两份审计脚本的实际运行字节保留为完整 .py.xz，文本副本各去掉一个末尾空行。
- 费用与边界：[必须全过](mandatory_cohort/README.zh-CN.md)、[同质与单个未知高错角色的调度](mandatory_cohort/SCHEDULING.zh-CN.md)、[无望时提前拒绝](semantic_circuit/stratified_queue_v1/FUTILITY.zh-CN.md)。
- [终态事件覆盖](native_turn_item_coverage/README.zh-CN.md)、[签名输入提交状态](encoder_signed_fixture_v6/README.zh-CN.md)。上批 V6 的本地完整提交 `694de414…` 与本次新增的 10 个组件提交分开固定；V6 初次远端身份查询遇 API 限流，仅完成只读查询，未写入分支或 PR。本目录保留 [本地 V6 复建清单及原回执](integration_v7/ASSEMBLY_ORIGINALS_V7.tar.xz)，增量 Git 对象不递归装入所提交的树。原 `just fmt` 对本次 14 份 Python 源所在范围执行，退出 0、字节不变；它没有为这些路径注册 Python 格式化器。

## V6 历史证据：真实编码、已观察动作与可验证的批次边界

| 证据 | 结果 | 适用范围 |
|---|---|---|
| Qwen3-0.6B 编码及 Rust 回放 | V4 的 CUDA 前置条件失败。V5 校验 9 项资产，CPU 一次加载、一次前向；739 字节、297 tokens，1024 个 FP32 输出的 Q24 归一化独立整数复算全部一致。原 Rust owner 读回测试 3 通过、286 跳过 | 输入为独立协议样本，非原认证 run。已记录回放不等于在 Rust 调用中执行真实模型。与旧 3072 维头不能互换 |
| 两个实际数值域 | 旧 V2 risk 权重峰值缩放差 3.4538471e-10，主项来自 feature 输入差。精确最优值之间若要用同一头同时通过，必要容差至少 1.7269229e-10，超过原 1e-10 | 保留原失败，未改门限。V3 新域的运行尚未确认，分配结果未知，不宣称通过或释放 |
| 提议、修订与撤销 | 保留位置错配拒绝；改用 request_id 并核 native 轨迹，首提议、公开反馈和模拟提交分开计数。Rust 独立 3 项测试与 256 种撤销子集；完整公开奖表下稀疏重算与全量重放相同 | 限旧数据。若只准用原有探查，64 个撤销子集缺反事实而必须暂停。原生提议不等同于外部教师的真实执行 |
| 配平固定头 | 同精度、输入和标签，12 组直接法、GD、CG 均达相同残差门。全 3072 维 λ=2、公开通过标签，中位微秒 148.639 / 739.772 / 587.252。另用手写语义键做内容对照，1152 个换位控制保持选择内容 | 局部更新时间排除编码、通信、验收等成本。该主组位置输出为恒定 D；内容法已更换表示，不能套用计时或外推普遍替代 BP |
| 整轨迹簇分层抽查 | 同一抽签给出任意已承诺子集、角色与池的同时下界。9 簇穷举 512 个固定错误布局，每布局 60 种抽签，32 个子集：最坏下界失效 3/60 | 小例没有任何正的池下界，联合规则始终拒绝。另一个手算例池下界 +12、角色各 −6；不能只凭池的正收益分配个人信用 |

[证据映射](CURRENT_PROGRESS_V6.json) 及 [台账](integration_v6/BLOCKERS_CURRENT_V6.csv) 是上一批的入口。57 项为 **16 CLOSED_LOCAL、11 QUALIFIED_COMPONENT、7 OPEN_INTEGRATION、17 OPEN_PROTOCOL、6 OPEN_SCIENCE**。10 行补证或更新条件，状态未提升。202 个引用、133 个不同身份全部对应包内原件。原 CSV 和 LF 可读副本逐记录相同，SHA 分列。

### 如何核对本批结果

- 编码入口：[原资产与后端拒绝](encoder_preinstalled_v4/README.zh-CN.md)、[CPU 实际前向](encoder_preinstalled_cpu_v5/README.zh-CN.md)、[原 Rust owner 的记录回放](encoder_owner_replay_v5/README.zh-CN.md)、[可观察行为来源](agent_action_source_audit/README.zh-CN.md)。
- 旧 HCSN 参数差：[数值域与必要容差](fixed_epoch_aggregation/canonical_dyadic_v3/HISTORICAL_RESULTS.zh-CN.md)。新实验只保留 [当时的受管分配状态](fixed_epoch_aggregation/canonical_dyadic_v3/PROVIDER_STATUS_AT_CUT.json) 与已冻结的输入和推导，不推定已释放。
- 读出和撤销：[已观察提议](observed_action_stream/README.zh-CN.md)、[同输入与精度的比较](matched_head/README.zh-CN.md)、[改为内容表示的对照](matched_head/CONTENT.zh-CN.md)。
- 批次核算：[分层推导](semantic_circuit/stratified_queue_v1/README.zh-CN.md)、[解析与全枚举结果](semantic_circuit/stratified_queue_v1/FINDINGS.zh-CN.md)。共同失败位、已承诺成员、抽查费用和干扰边界均属于前提。
- [17 个组件提交及身份](ASSEMBLY_INTEGRATION_V6.json)。首次仓库格式化只将一行 Rust 导入展开为两行；[实际测试原文](observed_action_stream/projection.executed.rs.txt) 和 [两种 SHA](observed_action_stream/PROJECTION_FORMAT_IDENTITIES.json) 均保留。第二次原格式门检查 39 个文件，逐字节不变，未重跑测试。上批 `1c9adea3…` 的发布与 8 页回读封存于 [完整原件](integration_v6/ASSEMBLY_ORIGINALS_V6.tar.xz)，当时 765/765 路径与 blob 等同、6 个 checks 排队。该记录不代表 V6 CI 结果。

## V5 历史证据与适用范围

[57 项台账](integration_v5/BLOCKERS_CURRENT_V5.csv) 与 [175 条证据引用的包内位置](CURRENT_PROGRESS_V5.json) 对应 106 个不同 SHA-256。相对 V4 更新 11 行证据与剩余条件，状态保持 16 项 `CLOSED_LOCAL`、11 项 `QUALIFIED_COMPONENT`、7 项 `OPEN_INTEGRATION`、17 项 `OPEN_PROTOCOL`、6 项 `OPEN_SCIENCE`。原 63,578 B CRLF 账本完整保存在 [整合归档](integration_v5/ASSEMBLY_ORIGINALS_V5.tar.xz)，63,520 B LF 可读副本逐条逐字段相同，两个字节身份各自列明。

| 问题 | 现有证据 | 不能据此推出 |
|---|---|---|
| [语义输入](objective_json_feature_producer/README.zh-CN.md) | 原认证 Objective 正文另增 canonical JSON profile。5 个定向测试通过；双摘要、当前 run 与 Replay、可逆字节映射和固定范围均受检 | fixture driver 不是实际预训练编码器；相同静态目标不能区分沿途不同动作前状态 |
| [Decision 与 feature 绑定](decision_feature_join/README.zh-CN.md) | 真实签名及 SQLite 路径，两个 run 的稳定成员身份、当前 cut、重复拒绝、Q48 整数统计和测试内 Q24 读出。首轮 11 通过、1 失败，修正对照后仅该项通过；未在 fix/fmt 后重跑 | `DENY_ALL` 只读；签入非零概率不代表已知外部 teacher 的行为概率。实际单样本头是平凡常数；另一个非恒定解使用人工对称输入 |
| [状态与动作收益](state_value_diagnostic/README.zh-CN.md) | 旧 3072 维、8 fit + 8 已曝光 select，精确 ridge 改善惩罚目标约 0.1892，16 次仍全选 A，select 2/8 与常数相同 | 指标下降不保证路由动作改变。原固定二专家 select 上限 5/8 与下行的四候选实验不同 |
| [结构共享](semantic_circuit/README.zh-CN.md) | 手工文法中 5/8、6/8、8/8 是少弃权的覆盖增益。203 个划分混合在成对世界净 +1373、独立世界 −590；强制成对分别 +1697、−306 | 已曝光历史、离线 32 个候选探查，超原六动作预算。合成世界有生成分布前提，不能算作新用户、隐藏评测或在线已接线 |
| [错误传递及批次审查](semantic_circuit/CDE_INDEPENDENT_REVIEW.zh-CN.md) | 24 键共同前缀偏移中三种策略均有 128/128 世界误连。预先固定批次下提前拒绝少查 60978 次，保留放行结果 | 池级净收益不保证每个角色贡献非负。仅对冻结反事实、有效均匀抽查和事前策略的“放行且非正”联合事件给界，未完成共识或实际结算 |

[组装记录](ASSEMBLY_INTEGRATION_V5.json) 对应 6 个组件提交。独立复核两个 join 归档的 65 个分阶段源码身份、6 份紧前源码与 13 份最终源码。首次远端格式化任务启动结果未知，原身份已禁止未来启动，查询和处置回执完整保留。随后将相同输入预先按摘要校验后在独立目录执行原 `just fmt`，41 个文件逐字节不变（24 份 Rust、7 份 Cargo 上下文、10 份未注册格式化规则的 Python）。这是交付快照的格式检查，未重跑模型或 Rust 测试。原 PR `a099cac2…` 在七页 GitHub 回读中 639 个路径及 blob 全部等同，6 个 checks 当时仍在排队。历史回执不表示 V5 的 CI 结果。

## V4 历史证据与适用范围

[V4 的 57 项台账](integration_v4/BLOCKERS_CURRENT_V4.csv) 和 [152 条引用的包内对应位置](CURRENT_PROGRESS_V4.json) 记录 16 项 `CLOSED_LOCAL`、11 项 `QUALIFIED_COMPONENT`、7 项 `OPEN_INTEGRATION`、17 项 `OPEN_PROTOCOL`、6 项 `OPEN_SCIENCE`。相对 V3 只更新四行证据与剩余条件，状态没有提升。原 56,827 B 的 CRLF 台账完整保存在 `integration_v4/ASSEMBLY_ORIGINALS_V4.tar.xz`，可读 LF 副本的全部字段相同，二者 SHA 分列于当前进度文件。V3 和更早的冻结记录仍按其历史时点解释。

| 本批工作 | 可复核结果 | 边界 |
|---|---|---|
| [新 producer 版本的原生只读消费](fixed_epoch_aggregation/consumer_v2/README.zh-CN.md) | 两个相关 Rust integration binaries 的 13 个测试通过；10 个独立冷进程中 8 个合法组合共 32 次 FP64 readout，另 2 个错配在 forward 前拒绝；32/32 读出符合精确二进有理数舍入界 | 仅消费 4 个原候选与两套已记录的 feature 域，`DENY_ALL`，无新任务或新 flow；未消除原参数等价门 `FAILED` |
| [真实 owner 边界](fixed_epoch_aggregation/owner_boundary_review_v1/OWNER_INTERFACE_MAP.zh-CN.md) | 47 份原文逐一固定，分清 Ledger、Memory、artifact owner 的既有保证和统计消费缺失语义 | 只读审查不等于获得认证、跨 owner 原子提交、可撤销采用或恰好一次消费；旧 join 草稿没有执行资格 |
| [固定行撤销与状态依赖](fixed_epoch_aggregation/RETRACTION_AND_STATE_DEPENDENCE.zh-CN.md) | 合法子集的精确 downdate、无数据 bias 退化、保留目标残差界与三项固定有理数控制 | 删除一个 readout 训练行不等于删除原输入留在后续递归 state、其他 Cell 或已采用模型中的影响 |
| [样本空间精确复核](fixed_epoch_aggregation/sample_space_ridge_v1/README.zh-CN.md) | 两个真实 4 行 × 7 feature 域分别独立恢复原八个最优系数及目标；两域共 8 个候选目标与超额均逐项严格相等，两个解析控制取等 | 4 次小型精确分解、5 列回代；无浮点 solver、新模型或新样本。取舍取决于实际可调维度与样本量，跨 owner 样本核仍需交叉内积 |
| [Qwen 受管权重核验](encoder_managed_weights_v3/README.zh-CN.md) | 单份 `model.safetensors` 只读 1,503,300,328 B，SHA 与原 revision 的权重 pin 相同；依赖安装超时与两次回收失败原件保留 | 只证明大权重身份，目录中的小资产不完全相同；0 模型加载、0 forward，未恢复已资格的 encoder backend |

V4 的 Rust 消费记录对应格式化前实际 binary，后续 scoped fix/fmt 的最终源另列身份，没有把旧 binary 的 SHA 赋给新源。`integration_v4/FORMAT_OWNER_CONTEXT_AND_HISTORICAL_SOURCE.json` 记录精确 3ffe 原 Cargo owner 上下文及旧静态审阅草稿的路径映射：仅文件扩展名增加 `.txt`，13,973 B 原文和 SHA 不变。该草稿没有编译或执行；后续实际 Decision join、统计重建、canonical JSON 资格及独立 3,072 维诊断于 V5 另行核验。

`ASSEMBLY_INTEGRATION_V4.json` 记录 9 个部件与身份整理提交的映射。V4 按原 formatter 执行 `just fmt`，13 份源码/原 Cargo 上下文字节全部不变。旧 PR `91db1b44…` 的发布与独立 GitHub 六页回读在 V4 完整归档中：当时 553 个 blob 身份全部相同，6 个 checks 仍为 queued。该历史回执不代表 V4 远端 CI 结果。

## V3 历史证据与适用范围

[CURRENT_PROGRESS_V3.json](CURRENT_PROGRESS_V3.json) 与 [57 项完整台账](integration_v3/BLOCKERS_CURRENT_V3.csv) 是该批在 `91db1b44…` 的历史进度入口：16 项 `CLOSED_LOCAL`、11 项 `QUALIFIED_COMPONENT`、7 项 `OPEN_INTEGRATION`、17 项 `OPEN_PROTOCOL`、6 项 `OPEN_SCIENCE`。这次更新了 9 行的证据与剩余条件，状态未提升；143 个带 SHA 的原始引用都有包内文件或完整归档成员对应。旧组件清单保留原冻结字节和时点，不能用其旧状态代替当前台账。 台账原 CSV 的 53,710 B、CRLF 与原 SHA 完整封存于 assembly 归档；链接中的 LF 显示副本逐记录、逐字段相同，两种字节身份分列在 `integration_v3/CSV_LINE_ENDING_PROJECTION.json`。

| 本批工作 | 实际结果 | 适用范围和剩余条件 |
|---|---|---|
| 原 HCSN producer 与有序 rank-one 修复 | 原 batch Gram 出现两对各 1 ULP 的非对称，strict validator 拒绝；新规则按固定样本顺序累加完整外积，保留 strict 验证，实际得到 4 个候选 | 新规则仍未通过原参数等价门：scaled difference 为 3.45384712269183e-10，大于原 1e-10；失败原件、全部尝试、重复/epoch 拒绝控制均保留 |
| 两个实际特征域的精确审阅 | baseline 与 partition 各对全部 4 个候选复算 ridge 最优差距；另独立计算全部 6 个候选对的输出差异界 | 两域 feature bytes 不同。baseline/merged 的全数据目标差距约 1.28e-21；精确算术通过不能替代失败的参数门，也不能推出生产净效用 |
| 原始输入与状态定位 | 4 行、28 个 feature 中仅 risk 坐标的 4 个值不同；6 组完整 density 状态共 126 个元素逐位一致，最早差异位于 observe 0 | 源码与原件均支持该 profile 为 FP64；定位到独立 first-hit/risk 路径，未测定具体 kernel 因果，没有新增模型 replay |
| Objective 语义输入 → feature witness → signed Episode | 5 个 feature 控制与 4 个 join 控制实际通过；原 V1 编译失败、V2 四个 join 失败、V3 修复与 V4 格式化记录完整 | 真实 owner/encoder 调用入口，测试使用显式 fixture backend；生产已训练 encoder 的固定 profile、在线轨迹和 learner 采用仍需接入 |
| Outcome 前的 Decision 监督视图 | 原 ledger owner 的 5 个实际控制通过，145 个由 filter 跳过；append、trust、unlearning、完整 ledger binding 和输入/目标隔离均受检查 | 只读取已准入、当前有效的事实；不构造奖励 DatasetSnapshot，不授予 Replay/Training。未知 teacher propensity 不能填 1，须另立来源类型 |
| encoder profile 恢复证据 | 原 1,024D Qwen、旧 3,072D Q24 与 byte profile 的身份分开保留；受管恢复在资源预检被阻断，完整回收与释放原件保留 | 本次恢复新增 forward 为 0；没有把不同 encoder profile 当作可互换或宣称实际模型已恢复 |
| epoch 迁移与序列模仿推导 | 明确仿射迁移的充分统计与 penalty 变换、非线性反例、误差残差界；区分 teacher/student 分布以及条件联合恢复时间 | 有界、条件性命题；内部 reset 不会自动恢复外部世界，未给出通用 BP 替代或 foundation model 成功保证 |

本批 3 次修复规则 producer proposal 与 1 次 merged solve 是 readout ridge 的求解计数。BatchedFlow 本身还执行 `matrix_exp`、continuation solve，snapshot 验证还执行 Cholesky；完整 wall 原件包含这些工作。无 BP 不表示训练中没有数值求解。独立 Fraction 审阅中的“0 浮点 solver”仅描述该审阅本身。

## 已有证据与适用范围

| 组件 | 已完成的工作 | 证据边界 |
|---|---|---|
| 固定特征权重编辑 | 最小范数精确解、不可行性见证、Rust checked-i128 内核、独立 Fraction oracle；当前格式化源码通过 Rust 8 项、Python 13 项、相同冻结 153 例跨语言对照 | 有限固定特征与有限 guard；整数容量超限为不确定。零模型调用的代数检查不能代表训练速度或全局保留 |
| 实际 CellHead / Circuit | LP、SLSQP、整数构造、r=32 四种候选的完整参数材料化、独立进程 head replay、SQLite Circuit 恢复和实际 child 执行均通过 | 同一组已曝光的 16 个开发状态；历史结果查表 11/16→12/16 不代表新任务执行、独立泛化或用户收益 |
| 原点合同整数最优性 | 精确必要下界与实际可行整数解在 L∞=11,442,199 Q24 单位相等；保留 11 次构造尝试和完整 SMT 的 60 秒 UNKNOWN | 仅对冻结 mask、点合同和原生整数语义成立；固定候选 SAT 不单独证明全局最优 |
| r=32 特征域 | 取回实际参数后，对全部 3,072 维整数 feature box 证明 guard、target 和 child margin；独立身份替换控制已补强 | 最大参数增量 11,501,740；约束更强，未证明该新合同最优性，也未证明原始 prompt 到 feature 距离的稳定性 |
| Episode / 策略 artifact | 实际 CellHead codec、holdout provider、sealed Episode 投影和真实 artifact 冷解码；共同构建为 438 passed、2 skipped，另有 32 次实际 head 读出 | 后续 owner 语义正文与 witness/join 接口见本批新增；实际训练 encoder 的生产 profile 及完整在线来源绑定仍需接入，缺失 teacher 完整行为分布不会被补造 |
| 公开 SCAN 对照 | 回收三种 BP 方法的完整终态、24 次 checkpoint check、原预测与标签；独立复算 2,199 项身份、算术及数组断言 | 803,975 参数的公开单实例；2,568 新任务、1,000 旧任务。2,199 是断言数，不能当作新增模型样本 |
| Circuit 数学 | softmax 混合增益上界、共同参考点与延迟历史收缩、保持路由总质量的 clone 分裂、删除扰动上界、编辑向 DAG/固定点/argmax 的传播界 | 依赖已声明的域、增益、共同加权范数、调度和延迟假设；没有把这些假设当作真实模型已具备的性质 |
| HIA `row_gain` | 同一 Core/object/ELF 的独立精确证明、35 例原生控制与正式服务的三项 claim；正式 baseline/candidate 各完成同一 35 例 | `outcome=unchanged`、`adopted=false`。证明对象是一个固定整数检查函数，未证明学习收益或代码优化 |
| 网络增长与 PoUW | 固定函数空间的 oracle 增益、非 IID 联邦 ridge 充分统计、功能新颖度、条件性单调采用的限定推导 | 能力真实性、长期净效用、隐私和共识激励仍需集成与科学验证；可观察轨迹不足以唯一识别 teacher 的内部机制 |
| 学习信用与共识进展 | 有界效用的总改善信用上限、严格正学习进展不存在普适保证、明确 Bernoulli 子模型的信息成本、条件全窗口诚实进展界 | 四个命题有明确前提；固定 Chain 配置的 13 项联合共识义务仍 open，未改变 HOLD_NO_GO 或 production_activation=false |

## 阅读入口

- [线性编辑推导](weight_space/WSP_ADMISSIBILITY.zh-CN.md)、[当前源码冻结](weight_space/SOURCE_FREEZE.json)、[当前格式化源码实测资格](weight_space/native_formatted_v1/FORMATTED_NATIVE_QUALIFICATION.json)。
- [Q24 实际反馈编辑总览](action_edit/README.zh-CN.md)、[整数最优性完整推导](action_edit/independent_review/INTEGER_OPTIMUM_PROOF.zh-CN.md)、[原生材料化与 Circuit 原件](action_edit/native_materializer/README.zh-CN.md)。
- [全维度 r=32 推导](action_edit/Q24_ROBUST_EDIT_DERIVATION.zh-CN.md)、[真实参数域复核源码](action_edit/verify_robust_native.py)、[Episode 与策略 artifact 接口](episode_pipeline/README.zh-CN.md)。
- [完整 BP 结果、成本与公平性分析](bp_comparison/BP_COMPLETED_COMPARISON.zh-CN.md)、[2,199 项原始独立审阅](bp_comparison/BP_COMPLETE_INDEPENDENT_REVIEW.json)。
- [路由与异步收缩](circuit/router_gain_derivation.zh-CN.md)、[编辑误差传播](circuit/edit_circuit_perturbation.zh-CN.md)、[HIA 正式结果与信任边界](circuit/hia_closure/STATUS.zh-CN.md)。
- [网络增长和 PoUW 设计](design/NETWORK_GROWTH_AND_POUW.zh-CN.md)、[Cell/Circuit 源码映射](audit/cell_circuit_source_map.zh-CN.md)、[链侧审计](audit/CHAIN_AUDIT.zh-CN.md)。
- [学习增长、验证成本与持续共识信用](protocol_math/LEARNING_PROGRESS_AND_CREDIT.zh-CN.md)、[固定 Chain 配置原件](protocol_math/CHAIN_JOINT_CONSENSUS_SNAPSHOT.json)。
- [实际 HCSN 与原参数门失败](fixed_epoch_aggregation/ordered_rankone_v2/RESULTS.zh-CN.md)、[两个数值域的精确目标](fixed_epoch_aggregation/ordered_rankone_analysis/README.zh-CN.md)、[仿射 epoch 迁移推导](fixed_epoch_aggregation/AFFINE_EPOCH_MIGRATION.zh-CN.md)、[全部候选的独立输出差异界](fixed_epoch_aggregation/independent_discrepancy_v2/README.zh-CN.md)、[原 feature/state 定位](fixed_epoch_aggregation/batch_feature_diagnosis_v1/README.zh-CN.md)。
- [Objective feature 与签名 Episode 入口](objective_feature_producer/README.zh-CN.md)、[Outcome 前 Decision 视图](decision_supervision/README.zh-CN.md)、[真实 encoder 恢复记录](encoder_profile_restore/README.zh-CN.md)、[序列模仿与外部恢复条件](protocol_math/SEQUENTIAL_IMITATION_AND_RESET.zh-CN.md)。
- [当前 57 项进度与完整引用映射](CURRENT_PROGRESS_V7.json)、[原冻结权重编辑清单](weight_space/component_blockers.json)、[原冻结 Circuit 清单](circuit/component_blockers.json)、[独立审阅](independent_review/)。旧组件清单保留历史时点，当前剩余条件以 V7 台账及各具体合同为准。

## 当前源码与历史执行身份

新增 `action_edit/` 保留首次 LP 与早期 feature-envelope 源码，当前版本重新计算实际 head 身份，拒绝替换权重但沿用 claimed digest 的输入。LP 与 SLSQP 的同约束比较逐元素核对同一 A、b、bounds、c；SLSQP 使用预先固定的零增量初值，HiGHS 使用原生初始化。两者均通过原整数门，但浮点目标和量化后的增量不同。六组 Adam 的损失不同，原失败原件不能用来推出 BP 普遍无效或通用训练加速。

原点合同与 r=32 合同分别列出数学结论。后者对实际 head 的最大 guard score 漂移上界为 4,194,286 Q24 单位，guard margin 下界 801、target margin 下界 66,335、child margin 下界 29,469。这些界位于冻结 encoder 的整数坐标域中。四份候选各自的实际 head、请求和完整进程成本在 `action_edit/native_materializer/`，不同候选和反复 replay 的成本不混作一次训练或新样本。

`episode_pipeline/` 保存 14 份最终 Rust 源文件、五个顺序可审补丁、实际构建原件和失败历史。438 passed、2 skipped 是与 sibling materializer 共享构建的 scope test 总数，只计一次；格式化前 binary 与最终格式化源码的身份分开保存。后续 artifact replay 使用另行真实构建的最终 binary，原件记录这 32 次 head 读出，没有为格式化重新执行 scope tests。

`weight_space/` 顶层的三个 Rust 文件是通过仓库 formatter 后重新编译、重新验证的当前入口；Python oracle 维持 v3 原字节。新资格没有复用旧二进制的身份。

| 身份 | SHA-256 |
|---|---|
| 当前 `edit_admissibility.rs` | `836a7f50173434aaef62b45f85470d7d2fccabe55ed012e18296ee50d9e949b7` |
| 当前六文件 source freeze | `7a279076132c48f1c275ac231b810c6554f1d378edae11f9105f789b548d42df` |
| 当前实测二进制 | `4dbf6bfafa5fabe1d6ad5793ade907e5be97516c0208878f12dd8e6bf7281560` |
| 当前实测资格报告 | `412247ce26ed0ecd6f779a3aacfc760b21771fa20add93302ce5d4a0cd88d0c9` |
| 共同 153 例输入冻结 | `41df75ec9e658c350834cf85c5196b34e9f67f8d7be49477faf346cdc853467b` |
| 旧版 Rust 源码 | `27a3fd20f4b40746813d7e47090e80958b15bb187198ee28ed268ac8be713a75` |
| 旧版实测二进制 | `55497a89313afe98ea2d32441589935b34f8e07a228cc1e17dde480f5a0caf2d` |

当前资格实际使用 Linux、rustc 1.95.0，以及基线原始 `justfile`、`scripts/format.py`、`scripts/just-shell.py` 构成的隔离 formatter fixture，运行 `just fmt` 和 `just fmt --check` 后执行 8 + 13 + 153 检查。该 fixture 只改变当前研究入口，未格式化旧基线或历史原件。完整命令、耗时、日志摘要及原 formatter 字节在 `weight_space/native_formatted_v1/QUALIFICATION_BUNDLE.zip` 中。

旧版 v1、v2、v3 来源、先前 verifier 的 malformed-input 修复及失败历史继续保留。为了保留已执行字节，并防止 changed-`.rs` formatter 改写历史，旧 `.rs` 源和旧全目录快照收入 [EXECUTED_WEIGHT_SOURCES_BEFORE_FORMAT.zip](weight_space/history/EXECUTED_WEIGHT_SOURCES_BEFORE_FORMAT.zip)。旧 `WSP_ADMISSIBILITY` 报告、`SOURCE_CHANGE_NOTE.json` 和 `native_v3_snapshot/` 中的哈希属于旧执行域。历史文件不是当前源码身份的替代物。

`circuit/SOURCE_FREEZE.json` 固定 45 个最终文件；`circuit/HISTORY_FREEZE.json` 固定 59 个历史文件。历史旧失败与正式完成原件分开保存，冻结内容均按原字节导入。`.o`、`.so` 是该证明所绑定的原始 artifact，不能按名字重新编译后冒用原收据。

## SCAN 结果与完整成本

原模型在最终集合为新任务 0/2,568、旧任务 996/1,000。原结构化编辑 replay 为新任务 2,563/2,568，旧任务 996/1,000，257 个参数改值。完整 BP 网格下，embedding/head 的主要与严格规则都选择原模型；全参数 BP 主要选择为 2,561/2,568、992/1,000，严格规则选原模型；稀疏 BP 的两种规则都选择 2,557/2,568、996/1,000，152,718 个实际改值。

两个 rulegen 方法的拟合数据与最终新/旧集合分别重合 684/170 个 command ID。剔除这些 ID 后，全参数与稀疏 BP 分别正确 1,877/1,884、1,873/1,884 条新命令。公开任务、拟合交集与原编辑的任务结构先验必须一并解释，不能称为同信息盲测。原编辑原预测数组未包含在回收归档中；它的指标已核对原始结果、身份与计数一致性，未声明逐样本重算。

| 实际阶段 | 整阶段 wall，秒 | 专用 cgroup CPU，秒 |
|---|---:|---:|
| 原编辑已知程序 replay，完整 CLI | 179.3681 | 489.4438 |
| embedding/head 完整 BP 网格 | 345.3891 | 1,026.7950 |
| rulegen 全参数完整 BP 网格 | 6,448.2948 | 24,514.9097 |
| rulegen 稀疏完整 BP 网格 | 8,940.1696 | 32,523.5831 |
| 三种 BP 共享最终读出 | 111.2195 | 242.5109 |

原编辑真实 update 为 128.0504 秒，外层为 179.6895 秒；三臂 BP 网格与共享读出的阶段 wall 合计 15,845.0731 秒、CPU 合计 58,307.7988 秒。合计 wall 不是跨任务日历耗时。原程序历史合成、候选搜索与失败成本未知；单次执行也没有计时方差，因此本目录没有宣称通用端到端训练倍率。

## 完整性校验与只读复算

从本目录运行以下命令。Python 需 3.10+；完整数组复算另需 NumPy。第一条只使用标准库，校验完整文件集、大小与 SHA-256；`SOURCE_MANIFEST.json` 自身由 Git commit 绑定，不递归包含自己的摘要。

```sh
python3 -B verify_sources.py
```

原 BP 的 22 份 JSON 以 `BP_ORIGINAL_JSON_v2.tar.xz` 无损封装，三个预测 NPZ 与原始 sealed input 保留原 ZIP；SHA、ZIP CRC 与成员原字节均已核对。原 629,799 B JSON ZIP 完整保留在原 `e02b7677…` Git 历史和用户审阅包中；当前 139,780 B TAR/XZ 的 22 个成员逐一与原 ZIP 相同，包装变化与两种身份见 `bp_comparison/archives/BP_ORIGINAL_JSON_v2_REPACK.json`。下面只解包固定原件并重算原数组，不调用模型或训练。选择一个尚不存在、位于本交付目录之外的输出目录：

```sh
python3 -B verify_sources.py --extract-bp /tmp/hepta-bp-readback-4379
python3 -B bp_comparison/review_bp_evidence.py \
  --archive /tmp/hepta-bp-readback-4379/v2 \
  --editing-root bp_comparison/official_edit \
  --predictions-root /tmp/hepta-bp-readback-4379/predictions \
  --split /tmp/hepta-bp-readback-4379/sealed_input/data/split_sealed.npz \
  --out /tmp/hepta-bp-readback-4379/BP_REVIEW.json
```

预期 JSON 中 `all_checks_passed=true`、`checks_count=2199`、`raw_prediction_audit.performed=true`（终端摘要使用 `checks`）。输出含调用者的实际绝对路径，因此移动目录后的 JSON 字节摘要可以不同；原始输入摘要、数值结果与断言必须相同。`ASSEMBLY_VALIDATION.json` 记录原 ZIP 布局的实际只读复算；`bp_comparison/archives/ARCHIVE_REPACK_VALIDATION.json` 记录当前 TAR/XZ 布局的成员等价与同一 2,199 项复算。两者均不新增模型实验。

### 独立内核的复现入口

以下只用于有意重现当前原生资格。它是独立研究模块，未加入 `codex-rs` Cargo workspace；本次已经按上面的当前源码身份完成实测。编译产物放到交付目录之外：

调用方必须解析 CLI 的明确结果状态。其进程可能以 exit 0 返回 `error NumericalRange`；这表示有界整数计算未能给出结论，不能把进程成功退出当作编辑获准。

```sh
mkdir /tmp/hepta-native-recheck-4379
cd weight_space
rustc --edition=2021 --test edit_admissibility.rs -o /tmp/hepta-native-recheck-4379/edit_tests
/tmp/hepta-native-recheck-4379/edit_tests
rustc --edition=2021 edit_cli.rs -o /tmp/hepta-native-recheck-4379/edit_cli
python3 -B -m unittest -v test_edit_admissibility.py
python3 -B run_native_controls.py \
  --binary /tmp/hepta-native-recheck-4379/edit_cli \
  --out /tmp/hepta-native-recheck-4379/native_controls.json
```

HIA 正式资格依赖冻结的 installed checker、Safe Core/x86/ELF 模型、Z3、SysV caller 与 loader 假设；其精确请求和结果在 `circuit/hia_closure/official/`，独立脚本和 SMT 原件在同目录。请先阅读 `STATUS.zh-CN.md` 的信任边界，再决定是否重现远程服务操作。归档中的历史修复脚本是执行记录，不是本交付的自动安装入口。

## 交付约定

`SOURCE_MANIFEST.json` 是当前目录的最终身份清单；`INITIAL_COPY_MANIFEST.json` 与 `ASSEMBLY_COPY_RECORD.json` 记录历史复制事件，早期 destination 的摘要可能被后续明确记录的版本取代。原件中的绝对路径和旧状态保持原样，阅读时以本 README 的相对路径入口和各自 freeze 为准。

`ASSEMBLY_INTEGRATION_V3.json` 记录前批的提交映射、完整身份复核、原 formatter 结果与精确范围；`ASSEMBLY_INTEGRATION_V2.json` 保留上一批原始提交、逐成员身份和跨包请求绑定的历史记录。三个研究包与 Episode 的原始归档保持完整逻辑文件，归档 SHA 与成员 SHA 分别固定；新包装不冒用旧容器身份。该集成复核只检查字节和映射，没有新增 solver、native、encoder 或任务调用。

后续的具体缺口包括：把已具备的原 owner 语义正文、typed feature witness 和 Episode join 接到实际固定训练 encoder；未知行为概率的外部 teacher 来源合同；当前 grant/epoch/Decision/Episode 的完整生产绑定；共同 parent 下联合候选的完整 Circuit 净效用与原子采用；隔离的新任务测量、多用户真实并发与成本；去中心化聚合和长期共识信用。开放科学与协议条件保持各自明确的验收对象；本目录中的 source artifacts 和准入部件不等同于去中心化 foundation model 已实现。

## BP 归档体积修复

原发布提交的 JSON ZIP 为 629,799 B，超过现有 512,000 B 单 blob 上限。后续提交将完整相同的 22 份 JSON 改用 139,780 B 的 TAR/XZ 容器；没有改动阈值、allowlist、原 10 个提交或数据成员。`verify_sources.py` 在创建新输出目录前检查 TAR 的相对路径、重复成员、普通文件类型和总展开大小，并按原 `v2/` 布局逐文件输出。原 ZIP 外层 SHA 不移植给新容器。

## V3 原件与格式检查

`integration_v3/` 保存完整 57 行台账、143 条引用的包内对应身份、独立包审阅及原 formatter 回读。按原基线 `justfile` 和 formatter 对 V3 的 39 份源码/原 owner Cargo 上下文执行 `just fmt`，实际 exit 0，全部源码字节不变，没有重跑测试或模型。Cargo 上下文仅恢复真实 Rust 2024 edition 发现规则；源码片段目录不能独立构建，应在完整冻结基线应用相应补丁。

encoder 历史归档原为 953,306 B；完整 ELF 文件和其余 171 个完整文件分别收入 275,448 B 与 332,928 B 的 TAR/XZ。172 个 payload、mode、uid、gid、mtime 与旧容器逐项相同，旧外层身份与先前 Git 历史保留，新容器不冒用旧 SHA。未改 512,000 B blob 门、allowlist、workflow 或已发布历史。旧发布与 CI 原回读按各自 head 和时间保留在 `integration_v3/ASSEMBLY_ORIGINALS_V3.tar.xz`，其中 9b 的 11 项 CI 于该次读取仍 queued，不能当作本批最终 CI 通过。
