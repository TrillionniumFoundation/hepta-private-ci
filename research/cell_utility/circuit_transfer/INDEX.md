# 从智能体示范到独立学生

**已完成本机授权回放、小型可撤回学习、四机按需计分、共现分片和独立计价复算。尚无依据启动真实用户训练、跨设备自动合并、正式 PoN 支付或宣称已经形成基础模型。** 两仓均为公开仓库。本分支公开代码、公开资料复算和私有研究检查点的验证摘要。模型原件留在原设备，未写主线。

[最新联合结论与验证](EVIDENCE_SPARSE.md) · [四批完整证据](EVIDENCE_PROTECTED.md) · [四批与回退](SUPPORT_GATE.md) · [等缓存对照](CACHED_GRADIENT.md) · [上一轮联合结论](EVIDENCE_MENU.md) · [架构与论文](DESIGN_REVIEW.md) · [数值终态与计价](EVIDENCE_NUMERIC.md) · [教师接手与计价](EVIDENCE_FOLLOWUP.md) · [二十小时联合结论](EVIDENCE_20H.md) · [两仓审计](AUDIT.md) · [最新分支复核](UPDATE217.md) · [06:59 分支](UPDATE207.md) · [先前分支与退出计价](UPDATE198.md) · [此前分支更新](UPDATE190.md) · [主干合并反例](UPDATE195.md) · [Chain 独立索引](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/README.md)

| 问题 | 直接证据 | 当前处置 |
|---|---|---|
| 四台设备能否只在需要时回答 | [定点区间](SPARSE_SCORE.md)和[两代跨机](CELL_WIRE.md)合并核对 34560 次，2466 个分片回复一致 | 首次安装和反复询问分别与直接下载比价 |
| 回路可以根据共现自行调整吗 | [四批布局](CELL_LAYOUT.md)三源 1267 → 1166 次询问。四次留出都减轻峰值 | 现有权重重新分配未收回成本，撤回后仍需复验 |
| 教师接入要不要等待 | [确定性等待](WAITING.md)与[独立随机选择](ARRIVAL_RISK.md) | 四批六语同时保护时，随机中途启用受限。尚不可自动发布 |
| 新主干是否改变编辑结论 | [三种受限策略通过](TERMINAL_PAIRS.md)，B17 失败。[共享计算](UPDATE217.md)有变慢项 | 没有直接编辑优于反传的成对证据 |
| 同时保持旧动作并学会新的任务 | [四批](PROTECTED_FOURTH.md)六语 2397 → 2570，锚点 472 个均保持。新六语另有 128 项被破坏 | [回退取舍](SUPPORT_GATE.md)随损失成本而变 |
| 缓存和权重编辑谁带来收益 | [逆矩阵共同复用](CACHED_GRADIENT.md)后 260 事件 32.710 对 32.956 ms | 没有普遍替代反向传播的证据 |
| 增加回路是否有益 | [按语言选择来源](LANGUAGE_ROUTE.md)比三源共用读出少 4 条 | 合并前先核对新增示范和独立任务收益 |
| HIA 能否精确计价 | [两种原生程序](PRICE_HIA.md)各 203 例，另有 507 个小步观测 | [十条公式已复算](PRICE_SIGN.md)，完整机器检查仍超时 |
| 新来源加入后何时能记账 | [八种状态与退出余量](UPDATE198.md)重算净增 8、只给正增量计分反而累计 26 的反例 | 若所有人都可退出且无新保障，固定表可保证的总额为零 |
| 来源退出能否准确撤回 | [两架构](MENU_RETRACT.md)各核对 864 次事件，每次 2,320 个实例，选择与独立批解一致 | 只撤回受控小头上的动作监督，最后一个支持者退出才减少训练行 |
| 固定表示上直接编辑比反传快多少 | [训练目标](MENU_OBJECTIVE.md)与[两机实测](MENU_COST.md)显示三源 E5 直接解比线性两步拟合快，正确数 413 对 425 | 线性两步在四种语言上退步。整体没有无条件替换证据 |
| 多个有用编辑能否相加 | [E6 组合反例](UPDATE195.md)和[整任务路由界](MENU_MIX.md) | 合并后均值下降。互斥执行的费用上限很低 |
| 有独立结果时能不能从别的 Cell 学 | [新题库](CALC_REPLICATE.md)三端在线对 402、364、455/1,491，冻结旧头 339，最强固定动作 336 | 要靠新题结果学习。原有程序直接跨库只有 24/1,000 |
| 合计增益能否保证各户不亏 | [跨库独立复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/1f1275b2f37bca47af339f44ae5adbd4b24ba556/qualification/trajectory-useful-learning/circuit_transfer/CALC_POOL.md)在 24 条路径上给出固定补偿反例 | 只有事后条件界，未结算 |
| 能否独立复现 | [联合命令](CALC_REPRODUCE.md)从五份原始文件重建 [14 项结果](calc_reproduced.json) | 13 项逐字节一致，计时项核对得分、选择及误差 |
| 其他智能体工作时能否同时学习 | [四个进程、51,493 次训练回调](TEACHERS.md) | 公开模拟宿主可先预测后见标签，学习和影子建议分权。现实产品仍缺独立同意和使用回执 |
| 来源越多越好吗 | [多源合并](TEACHERS.md)、[状态](HISTORY.md)、[动作代价](COST.md)、[共享来源撤回](UNION.md) | 不能按示范次数付费。去重后仍有 4/24 个加入顺序中途退步 |
| 会否自发长出高效回路 | [自解码](README.md)、[固定图上界](FRONTIER.md)、[逐请求路由](REQUEST.md) | 稀疏图 27.21%，联合岭 39.50%。预设专家图不足以证明涌现 |
| 学生能否自己查工具做决策 | [单日](FLIGHT.md)、[多日](FLEX.md)、[续查价值](STOP.md)、[27 节点图](TREE.md) | 条件图做对 5,252/5,280 题，降低调用但没胜过所有规则。任务限定为本机只读航空模拟 |
| HIA 是否有用 | [Q24](NATIVE.md)、[融合](FUSED.md)、[原生控制](NATIVE_GRAPH.md) | 原生程序在实跑中选择下一项查询和停止。52,172 次调用核对一致。当前逐项接口较慢 |
| 直接写权重能否替代 BP | [固定读出](WRITE.md)、[全部隐层](HIDDEN.md) | 固定小头直接解有适用范围。隐层直接更新取得新流增益，伴随旧流下降和更高时间成本 |
| 有用工作如何证明 | [正确数和成本的精确定价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/689dfd0c117cb8756d19d70f319355cb42aed477/qualification/trajectory-useful-learning/circuit_transfer/PRICE.md) | 校准对照与四来源图正确数相同，少 568 次查询。按独立、未曝光消费任务的净增益评估，旧材料不得再次算新挑战 |

## 后续实验如何改变判断

| 后续问题 | 结果和可复核范围 |
|---|---|
| 能在批准的模拟回调里实际运行 HIA 吗 | [端侧控制器](HOST.md)回放 51,493 条事件与两个对照一致。工作量相同的 Python 读出更快 |
| 能保留旧动作并学习新源吗 | [首选保护和来源适配](MARGIN.md)能保持已知来源，使用一个头时的严格约束把可用改变量压到 1% 以下 |
| 训练时连边，预测时只查自己有用吗 | [四端联立训练](LAPLACE.md)每阶段搜索 316 项。[独立复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/3c7a9a71b9809963aeaa3b9de85a75b3d1e6ebf3/qualification/trajectory-useful-learning/circuit_transfer/PEERS.md)八阶段均未通过全部质量对照 |
| 换成邻居通信，如何检查数值 | [四进程树消元](TREE_WIRE.md)、[位宽](WIRE.md)、[能量残差证明](ENERGY.md)、[端侧证书](PEER.md)在 56 个调度覆盖 97,850 个重复判定位 |
| 协作究竟省多少流量 | [同样压缩的集中对照](GATHER.md)比端侧 Q27 更省。[下行可选补充统计](MIX.md)沿树再省 24.03%，需多求解 62 次并额外开放 85 个接收端与来源对 |
| 加入者能否按训练量获奖 | [归因](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2abb375cbae1357064bcd50c1e280b880d183c52/qualification/trajectory-useful-learning/circuit_transfer/COALITIONS.md)发现平均和边际异号。[序贯评估](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/2abb375cbae1357064bcd50c1e280b880d183c52/qualification/trajectory-useful-learning/circuit_transfer/SEQUENTIAL.md)仍缺独立样本 |

## 扩展、迁移和真实硬件复核

| 问题 | 结果 |
|---|---|
| 多分片是否必然更好 | [3、6、12、24 端实验](GROW.md)与[独立复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9629c9472faf6a29811ce346e75cb7fdfe72012d/qualification/trajectory-useful-learning/circuit_transfer/GROWTH.md)。固定材料仅 2/8 折逐级不降，增加材料为 3/8 |
| 分量优势去哪了 | [拆分](LOSS.md)定位到来源对齐与共享头。原来源对齐时 8/8 折领先同大小重排，换教师再合成后只有 2/8 折领先 |
| 可以只靠当前回合过去的动作恢复吗 | [在线反馈](TRACK.md)更新投票从 60.08% 到 60.27%，需要约 9.15 倍读出。前三步固定选路降至 58.02% |
| 保持与新来源都达标时谁更快 | [编译坐标扫描](SPEED.md)与[提前停止](CURVE.md)。固定步数给出错误印象，三遍门槛下 Adam 第 29 步 188 ms，直接三遍 377 ms |
| 真实跨设备计算是否能复现 | [四台设备](FLEET.md)各自计数，再双机求解与本机核对。16 个共享或扣除模型共 16,120 个权重逐项相同。四台机器由同一操作者调度 |
| 传输优化是否带来可结算价值 | [应用字节、重算与读取范围](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/42a44416854e307cce8103f65d2d2ccefb192ecd/qualification/trajectory-useful-learning/circuit_transfer/DELIVERY.md)需分别定价，转发权限不能由价格推导 |
| 能否在另一类任务复现 | [电信双外留](TELE.md)分离用户工具和助手动作，12 折中互选合成仅 4 折同时超过重排和合并 |
| 只共享首选动作可否改进学生 | [四端 40,084 个回答](PROBE.md)复算一致。双教师相对纯参考全动作提高 1.36 个百分点，工具目标下降 0.68 个百分点 |
| 能否避免丢掉旧工具命中 | [互补分支](GUARD.md)逐项保留，但把回复判为工具的次数增加。独立[同伴记账](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/b287c61e8b2fb05627219d47964ce26fe83e90b0/qualification/trajectory-useful-learning/circuit_transfer/DISTILL.md)发现整体贡献正数仍有 26 项最后加入时有害 |
| 不同工具词表能共享什么 | [二分类共享头](BRIDGE.md)128 条时高于同特征本地 3.40 个百分点，旧任务下降 0.50 个百分点。[同目标计时](BRIDGE_CLOCK.md)表明小头直接解有优势 |
| 能否在线知道何时停 | [校准回退](SCOUT.md)减少 53.125% 新训练读入，但联合达标仍为 4 折。按已知接口分两头升至 10 折 |
| HIA 能否实际执行迁移 | [原生双头](BRIDGE_NATIVE.md)复现 430,080 次判定。[每批六张小表](SUBSET.md)对大批相对逐位实现约快十倍，小批更慢 |

## 直接编辑、工具迁移与真实运行时

| 复核事项 | 结论 |
|---|---|
| 主线和并行研究新增多少证据 | [第 25 次检查](UPDATE25.md)重算前瞻留出和尾部风险。[第 26 次](UPDATE26.md)复核原生偏置回滚。可撤回不推出质量改善 |
| Rust 能否从同样位置学出同一组数 | [三个 Linux 端](RUST.md)与[ARM Mac](RUST_FOUR.md)各自重算 120 个 Q24 头和 860,160 次头分数，和原结果相同。使用独立的三库投影 |
| 能否一次严格写入 128 个新目标 | [原生编译器与有理数证明](HARD.md)发现所有主设置都有冲突。[整数解](INTEGER.md)恢复 39 个舍入失败，得到 72 个可行解。[独立下界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/31b92f72e73cdffe0c56a73f07d9c2efb185b1e6/qualification/trajectory-useful-learning/circuit_transfer/EXACT_EDITS.md)全部匹配 |
| 会调用是否等同于会选工具 | [工作流迁移](WORKFLOW.md)发现软保持在 128 行设置下降 17.39 个百分点。[调用代价](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/31b92f72e73cdffe0c56a73f07d9c2efb185b1e6/qualification/trajectory-useful-learning/circuit_transfer/WORKFLOW_PRICE.md)也不支持升级 |
| 直接把历史加长是否足够 | [嵌套观察](ALIAS.md)中，完整可见历史同样本经验上限超过 99%，不同任务和教师之间精确复用为零 |
| 什么连边有用 | [触发角色分派](ROLES.md)的固定 UT 将工作流 128 行首动作从 63.07% 提到 68.74%，删任务选边仅 64.12%。[分角色证据](ROLES_PARTS.md)与[计价复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/31b92f72e73cdffe0c56a73f07d9c2efb185b1e6/qualification/trajectory-useful-learning/circuit_transfer/ROLE.md)区分观察收益和选边收益 |

## 在线学习、主动查询与通信

| 进一步核查 | 证据和决定 |
|---|---|
| 三个 Rust 库的实际回归 | [补丁和逐项结果](JUST.md)两个 Linux 投影各 509 项通过，第二端放宽了时限。保留初次失败，未改生产代码 |
| 任务计划和接口不同还能迁移吗 | [十二个模拟档案](MODE.md)的主设置固定分派总分领先，但两组彩信低于不调用 |
| 得到反馈后怎样限制损失 | [历史门控](RESERVE.md)把每回合最坏前缀限制在 −0.4 模拟单位。[HIA 原生状态](LIVE.md)逐项核对 543,824 个建议。没跟随的标签也可能[另收费](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/13d78670ac90de863d77b55dcf9fb63f01e858c3/qualification/trajectory-useful-learning/circuit_transfer/RESERVE.md) |
| 拒绝查询后看不到反馈怎么办 | [缺失反馈与实际终局](PAID.md)的 HIA 试验会付费抽查。主策略答对 4,916/5,280，低于校准对照。额外查证有[独立计价下界](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/721a4db5b29fec375d4325c3945c92c58b19bbbe/qualification/trajectory-useful-learning/circuit_transfer/PAID.md) |
| 一个邻居能否替代全读 | [四端实际交换](LINK.md)每套传输减少三分之二，四套总分均高于各自学习，只有两次高于全读。无票对照里换边 48 次也没有一次动作改变 |
| 贡献估计更准是否足够 | [相同历史和改边重放](CREDIT.md)中估计误差下降 4.45%，四次都没能同时超过原选路和同带宽轮询 |
| 宿主接管占多大作用 | [MCP 的实际子进程](MCP.md)有 154/176 次由规则接管。[撤掉接管的复测](BIT.md)仅靠结构做对 22 次，允许记录一个额外布尔观察后为 176 次，与手写对照打平 |
| 谁应得到贡献分 | [Chain 独立复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/6cd12716ad04b36fa55e3c40d823bc944653d89f/qualification/trajectory-useful-learning/circuit_transfer/MARKET.md)逐项重放 112 条路径。[按发送方枚举](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/6cd12716ad04b36fa55e3c40d823bc944653d89f/qualification/trajectory-useful-learning/circuit_transfer/SUPPLIERS.md)显示平均边际与最后加入贡献有 25/64 个符号不一致 |

2026-12-26 12:14 UTC 再查两仓主线未变。Hepta 的 e814 研究线增加了[有延迟的原生学生选择](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/89368d5295baaee35787b1f35f71e09a2c26f649)和[十项拟合锁定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/84f0d72dcf345c6f44efce40607761ec590bef7b)。本次只据文件变动和提交说明标记进度。Chain 对[431 个引用的更新](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/428c912e5ef95f53b3475158be56f861d7c8c4a1/qualification/trajectory-useful-learning/public_fit_next.md)报告 304,988 个路径与对象组合，原面板最大独立匹配仍为 31/60。本分支当前目录 245 项本地测试、Chain 对应目录 85 项和上一级门控 22 项通过。

## 预训练语言模型的内部写入

[模型校验](TINY.md) · [主比较](PROJECTION.md) · [精确搜索](RAY.md) · [四台设备](TRANSFER16.md) · [接收方重算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a213e3f9a52eadcb970b9b68b7422d3dd21b8d0e/qualification/trajectory-useful-learning/circuit_transfer/SELF_CHECK.md)

五层 260,032 参数模型的末层直接编辑，缓存后快约 34–37 倍，加入公共前向只快约 1.19 倍。调整写入幅度后仍只命中 2.01% 的工具真值，分角色岭头为 33.99%。7 种更新在 C 模型上的 27,398 次首选均与计算结果相同。压缩到 16 维的 3,712 个联合更新系数跨端一致，但八轮质量都低于未压缩直接解。12:44 UTC 两仓主线不变，Hepta 并行线另有[学生恢复条件重算](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d3517927a7969f6c47ce14855207f581db219cc5)，此处未计作语言模型的测试。

[外加动作适配器](FACE.md)可把已有结构头送到完整 512 词表，双精度复现全部 3,914 项，但这要求宿主显式路由。加入模型表示后组均从 55.89% 降至 55.38%，未取得迁移证据。[精度检查](FACE_MATH.md)表明单精度在另设的并列和最低一位差异样例上失败 61/64。

## 未见工具和来源权重

[未见同名工具](UNKNOWN.md)的 400 个请求中，条件连边首选正确 329 次，读取 429 组字段。固定名称加描述为 337 次，读取 800 组。调换邻居字段仍为 329 次。这里没有执行外部工具。

[第 27 次主线复核](UPDATE27.md)独立重算所有 145 对有限策略。两个来源单独都不退步时，合并后仍可能变差，必须按共用阈值和任务占比重新评估。

[任意分组权重的最坏变化](MIXTURE.md)可由至多两组实现。[5,280 项重放](POOL.md)中，风险训练和均值训练得到相同可达图。去重学生相对全查的总体目标提高 0.146，特定两组合并会下降 0.181。

[Chain 独立重放](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4fb37fd2d48fd0f74c88ba0509f91142e5f2a7b3/qualification/trajectory-useful-learning/circuit_transfer/RISK.md)从五份公开数据复算所有分组计数与 HIA 调用路径。[主线第 28 次增量核验](UPDATE28.md)复现 40 次生成与 3,328 组对偶检查。并行线的秩一改动能恢复动作词元，旧故事仍有大幅变化。

[从条件图写成六轮网络](LOOP.md)在未改动的通用执行器上复现原图。[只读矩阵转成 HIA](PLANES.md)能在 456 次调用内完成 28,726 次决策。64 项满批快于解释遍历，单项慢，预展表仍然适合这张小图。不能把编译等同于学会未知算法。

[三次主线更新](UPDATE31.md)复核 147 参数预注册与数值区间。允许负影响的 343 张小图中，局部非负仍有 234 张存在根部退步的取值。先合并共同后继的所有路径再定界，可额外证明 14 张图不退步。

[同一投影同时服务动作与语言](SHARED.md)恢复 2,008/3,914 个完整词表首选。全部已保护文本首选不变，另 269/2,632 个旧文位置发生变化。计入前向的中位 1.56 倍提速伴随质量差异。

[末词元配对](SUFFIX.md)仅换一次标点，联合校正从 2,023 个动作正确降至 0 个。额外保护减少 79 个新动作字母，却使普通旧文的首选变化增加 37 个。

[转交图的原始回放](DIVERSITY.md)存在上游逐题与汇总冲突，[数据核对](VERIFIED_PLAN.md)排除了三份完整但相互矛盾的记录。原分数只保留追溯用途。

[更正后转交结果](VERIFIED.md)覆盖 22,100 个完整且汇总一致的结果。跨域多语言方向多救回 50 次但调用更多，Verified 方向多救回 11 次，仍未胜同入度对照。

[固定表示的可达上限](UPDATE33.md)从主线人工例落到十对配置。[独立枚举](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0118e55f182ad7567ded92bb84aca1230e156144/qualification/trajectory-useful-learning/circuit_transfer/HANDOFF.md)发现有 22 和 42 种重连能多救回且少调用。

[只在失败后按用量选边](CALLS.md)有一套项目外留总体提高，但 17/37 个初始配置退步。两组跨域均未超过静态成本选路。

[四设备实际分片计算](CALL_WIRE.md)重建 80 张路由表、9,719 个历史重试。撤掉一端可使多语言测试净分下降 10,698，也有端撤掉后反而提高。

[十个候选保留两个](HUB.md)后最低净分保留约 98.15%，十种状态都少救回任务。简单强者排序选中同两位，单端缺席后有重试全集中到一位的情形。

[风险阈值上界](UPDATE35.md)重跑主干两组数学资格计算。下一步按[预定容量和尾部计价](CAPACITY_PLAN.md)检查集中重试是否仍值得。

[每端接单上限四分之一](CAPACITY.md)时，十个候选都能接单的风险方案两次都胜过均值，两次都输给仅两位接单的方案。Verified 还低于停止。

[主线 v6 和保护方向复算](UPDATE38.md)中，直接解相对 Head-Adam 的三个非零拟合阶段缩短为约 61%，五组最后均回退到原 E6。新方向算术执行通过 14/14 项，未训练新模型。

[逐项派单](PREFIX.md)只看已选同伴的结果，20,064 个失败位置上主方案守住全部前缀损失和接单上限，但 157/160 条流低于停止。

[32 次限额](LIMIT.md)相对 250 次多救回 436 项，也多用 80,851 次调用。同样 32 次时，冻结先验比更新多救回且更少调用。

[原生 HIA 在线控制](LIMIT_HIA.md)逐步复现了全部 20,064 次选择和 7,304 次更新。包含 Python 打包后，耗时是普通 Python 的 4.32 倍。

[复用 C 会话](LIMIT_BUFFER.md)在同轮计时中比逐包调用快 3.80 倍，仍需普通 Python 耗时的 1.82 倍。

[固定四字节读写](LIMIT_WORD.md)经过全状态核对，同轮 CPU 降约 8.3%，仍比普通 Python 多约 42%。

两份真实 E6 的[主机重放](REGISTERED.md)和[HIA 双向修补](PATCH.md)均通过。原生终端分数在[临界输入](TERMINAL.md)会改变动作，[精确比较](TERMINAL_EXACT.md)消除了已见差异。[固定分布重新计价](UPDATE46.md)显示选择组的三个偏移程序都无法同时严格胜过原 E6 和立即停止。

[纯 HIA 整数判定](TERMINAL_INTEGER.md)在两台机器上都比主机慢。[Q30 先判、模糊时精确回退](TERMINAL_FAST.md)通过 39,311 条测试。普通随机按批快于主机整数，临界组仍慢。结论只涉及给定概率下的终端选择，不涉及训练收益。

[真实 E6 线性空间](E6_RANK.md)中保留全部旧比较没有可编辑方向。[三个最小范数头](E6_HARD.md)把全部 5,742 条代理约束做到可行。[原 Actor 评估](E6_POLICY.md)又在 128 个新模拟场景发现，三个头的效用仍与原 Direct 相同。WAIT 均值目标改善，仍有四个可达负优势状态，12 个候选均未通过。

[四套转移律](E6_LAWS.md)中三种 WAIT 方案的相对收益为正，绝对效用仍低于停止。[完整即时上界](E6_SERVICE.md)表明原律和中性律下所有即时策略最高只能持平。知道环境规律并允许等待查询的参考程序在四种条件下都能胜出。

[到期读取](DEADLINE.md)用同一条规则在四套律的 1,024 个新世界中都比立即停止高约 0.003423。提交率只有 6.90%，且依赖原信道下界。没有神经网络更新。

[Chain 最坏情况证明](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bb65f749593bf68a920cacefb374c98d14d05865/qualification/trajectory-useful-learning/circuit_transfer/DEADLINE_BOUND.md)给出允许独立符号时的精确最优增量。[HIA 实现](DEADLINE_HIA.md)在两台设备复现相同对象和动作，逐条仍慢于 Python。

[延迟成败反馈](CALIBRATE.md)让 16 个模拟来源在共享信道上保留参考保证的 95.56%。64 次发布中仍有 10 次回落。部署准确率变为 84% 后，固定规则相对停止亏损约 0.01568。

[反馈停用](DRIFT.md)在中途降至 84% 时保住正的整段收益。降至 60% 时，晚三批停用就可能令整段收益转负。

[三邻居回路](CUE.md)在同组强信号训练下 8/8 折通过，同组变化后的平均暴露少 34.2%。弱信号只有 5/8 折胜本地。分组变化时，直接合并让 13.53% 的健康端被停用。

[一位预警与四机复验](CUE_BIT.md)核对 768 条选择及 1,536 次首次停用时刻。减少消息位数但比原完整回路多暴露 2,354 个请求，物理调度仍由单一控制端中继。

[两仓新进展](UPDATE49.md)重跑并行样本量分析和 SDK 汇总，核对四张服务表和 147 组航空净分。更精确的对称信道只新增一个费用与失败率组合，跨域先验的主比较仍为零。

[澄清与模仿的边界](CLARIFY.md)在 384 个模拟状态中分别计价。三笔详情预算下，纠正方向增加 24 次正确，额外准确反馈再增加 36 次，仍有 60 个状态无法完整读取目标。

[三域措辞迁移](CORRECTION.md)直接编辑阶段快约 15 倍，加编码后仅省约 5.2%，且旧文变化 41/329。BP 保护版没有合法航空输出。

[统一代号的网络内编辑](SLOT.md)在 72 个规范化训练输入全中，新模板最好的不等式解正确 36/72。六个候选均未采纳方向，主比较还改变 53/293 个新旧文首选。独立 C 复核六个模型的首选和服务动作一致。

[软化分差证明](SLOT_CERT.md)给出 16 个多分类编辑精确代价界。接近软最优时仍有 79 至 849 条分差未达标。

[配对求解](SLOT_COMPARE.md)将同一 16 个问题的求解及写回从 362.33 降到 17.09 CPU 秒，9 组写回值有差异。校准动作一致。此处仅比较两个直接求解器。

[实际写回和 BP](SLOT_HARD.md)中，余量法消除 3,562 个分差欠量，3,409,392 项全部满足。主设置仅 3/12 轮更新墙钟短于 BP，仍没有采纳收益。

[词语与候选绑定](ANCHOR.md)恢复了 52/96 次方向采纳。在 90% 反馈时主组合净增 0.005469，在 100% 时损失 0.005078。纯词面和置乱直接法略高，预训练优势未证。

[同一目标的代价界](ANCHOR_COST.md)确认直接解和共轭梯度都通过 16 组。更新墙钟中位数直接法领先 11 组，主设置含编码为 494.8 对 501.2 毫秒。固定 Adam 过 4 组。

[15 端停采及撤回](ADMIT.md)中原生 HIA 两机复现 106,496 轮。15 端共用同一偏移时，边界误开约 26%。在独立批次条件内，零信号平均只需 240 项先导。

[18:34 复核](UPDATE55.md)清点最新 110 项并行提交，重算十五端统计证明、原生迁移汇总和 380 种历史选择。三个参与端在正常模拟中亏损。

[四机两次派发](WINDOW_LIVE.md)中，HIA 仅为 576 轮中的 512 轮发出后续采集。62,929,920 项模拟反馈完整复算。整轮共用偏移时，正反两个边界分别误开 17/64 和 18/64 轮。

[512 端原生判断](RANKED.md)检查任留至少一半和任意三份改数。两机 7,552 帧复算一致。持续偏移时，强正和强反分别仅 71/128、59/128 轮通过最坏名单。

[合并六个秩判断](FUSED.md)在两台 CPU 上各比较 16,077 帧无差异。预打包调用提速 3.96 / 3.29 倍。包含宿主取分位点后仍慢于 NumPy。

[HIA 内部求秩](HISTOGRAM.md)用 246 字节工作区去掉分位点输入，两机各核对 12,491 帧。完整路径快于上一版，在第一台领先两种 NumPy 对照的中位时间，在第二台落后。

[19:24 复核](UPDATE64.md)新增 87 项参考提交，62 个文档对象核对一致。20 端计价重算确认缩短等待不保证累计获益。

[多教师在线选择](EXPERT.md)比固定校准多命中 86/3,914，工具真值分组从 40.56% 降至 39.59%。23,870 次回合信用撤回逐一一致，忽略撤回裁剪则有 85 次选头偏差。

[补查历史分数](LAZY.md)将候选预测降到 44,904 次，逐项结果相同。每前缀平均保留 18.26 个未完成输入，最坏一次撤回增加 147 次读取。

[连续撤回和动作泄露](CREDIT.md) 给出 265 字节的计分上界，实测峰值 88 字节。已知候选和分差时，1,981 个模拟动作可以唯一确定。

[每槽一次随机方向](BALLOT.md) 只引入三位外部教师时常有负迁移。四源同训仅 2 组胜过目标单训，本地一位表决也无法稳定改善。

[固定是否调用，只换工具排序](RENAME.md) 三源按角色改正 49 次，改错 17 次，二值决定逐项未变。收益集中在零售 Claude。

[外部教师究竟贡献多少](SOURCE_EFFECT.md) 8 组全胜降为 5 组。同任务和相同行数时航空 +1.454、零售 −1.002 个百分点。

[37,166 个电信位置复核](SOURCE_TELE.md) 四源比同目标单训高 0.710 点，仍比原头少对 53 次。另八种交互设置只一组通过。

[按已完成示范扩表](EXPAND.md) 32 回合混合新模式平衡命中从 17.395% 到 22.077%，强制替换旧模式从 60.740% 降至 12.366%。

[词表、历史与反馈](FEATURE_GAP.md) 在 32 回合混合组从 22.077% 到 26.107%。三项全开时不可表示 10,242.5 个、输入歧义 4,843.5 个、距事后表格 21,343.5 个。

[768 次换词与更新](ROLLING.md) 直接活跃列重解、全维递推、共轭及加速梯度墙钟分别为 564、701、1,847、6,612 毫秒。仅限固定平方损失读出。

[HIA 原生残差检查](RESIDUAL.md) 核对 3,072 次更新，对 2,193 个不同输入各改动一个系数后仍有 1,439 份通过。它只验所给统计下的损失。

[配平作用维数](MATCHED_UPDATE.md) 全 257 维时递推 23/24 次更快，活跃子集时搬运抵消优势，重解 24/24 次更快。

[紧凑更新](PACKED.md)把六条流总 CPU 从 462.421 降为 380.223 毫秒。同样布局下递推相对重解的配对中位优势只剩 6.044 毫秒。

[动态词表四端合并](SYMBOL.md)共 180 个权重头复算相同。128 回合 144 个加入次序中仅 30 个不降。撤去槽 2 后多对 276 次。

[固定度数的双边换边](SWAP.md)在开发时提高 0.779 点，留出时下降 0.111 点。四端固定偏好最多连续交换四次。

[在线更新路由与 HIA 抽图](ADAPT_GRAPH.md)在 912 个模拟任务中从冻结图 26.247% 到 26.707%，仍需额外 98,326 次读出。14,592 帧原生结果一致。

[只看所选边](OBSERVED.md)每位置只读一个头，恢复了完整反馈相对均匀图增益的 30.18%。两台 CPU 的回放摘要一致。

[仅抽查一名备选](SHADOW.md)在四分之一位置加读，主方案恢复 48.62% 的增益。相同预算的累积首选为 52.21%。

[双教师共同学习 16 维表示](LATENT.md)三折 CPU 直接解 19.68 毫秒，交叉熵反传 2,542.43 毫秒。前者在 12 组均落后，平均 22.20% 对 27.57%。

[22:00 全分支和证据复核](UPDATE88.md)确认 6,344 个可见分支，重加 TicketTalk 来源小计和 Chain 五份计价分片。自然对话与模拟工单的直接学习排序相反。

[跨教师复用表示](REUSE.md)在 128 回合时，固定旧表示直接改读出六个方向全输给冻结表示交叉熵。只用新教师原始输入求岭头 27.92%，拼接旧表示 27.74%。

[四端学习如何执行真实训练作业](DISPATCH.md)在 576 个请求中独立复核 1,742,429 个系数。配对在两端与本地选择完全一样，在另两端增加计算。

[22:30 两仓复核](UPDATE94.md)重算 9,411 段对话与 76 个并发归因组合。TicketTalk 的初始转换获益，随后八轮增量读出在三次初始化均少对整段。

[原生 HIA 学门槛](DISPATCH_HIA.md)在一个执行端驱动 576 次实际求解，所有权重摘要一致。控制 CPU 2.122 毫秒对整数宿主 1.963 毫秒，近似平局需回退。

[由 HIA 直接判断比较精度](DISPATCH_SAFE.md)在 165 帧用时 0.711 毫秒，带检查的 Python 为 3.544 毫秒。人工边界中 451 项需要回退。

[SDK 直接观察智能体运行](AGENT_SDK.md)在 32 个同时开始的任务下，严格绑定同一版本只写入 1 个，事前选择只学习的延迟提交则写入 32 个。脚本教师混合后，新组合 21 个位置只给出 10 个建议。

[SDK 学生按自己的反馈执行](SDK_STUDENT.md)的互补组中，两端单独各做对 3/15，合并后的下一动作模型为 6/15，直接解需求集合与单项查表均为 15/15。换一个与教学完全相容的规则后，新组合五题全失。

[23:00 两仓复算](UPDATE99.md)核对 188 次分支提交和 14 份数值文件。整段校准改变了增量求解的方向，事后挑偏置仍未超过单遍 BP。

[公开对话预测未来工具集合](TALK_SET.md)首轮 4,700 题中，误用变化中的交叉项只对 90 题。输入对齐且需求去重后直接解 762 题，隐层反传 937–999 题。

[按组合直接解](TALK_COVER.md)将首轮全对提高到 1,264，联合隐层反传 1,281 到 1,323。候选四项时，整套多覆盖 59 题，单个需求少命中 129 次。

[删除未出现类别与来源撤回](TALK_COMPACT.md)在 14,075 个前缀和 48 次单来源撤回中精确复算。首步紧凑岭比同初值紧凑 BP 中位少对 34 题，四项候选少覆盖 100 题。

[首轮文字扩大到 2,048 维](TALK_WORDS.md)后，开发选择的直接法完整命中 1,489，反传 1,433。限选四项覆盖却少 18 段。去掉跨块项另少对 161 段。

[跨块乘积求解](TALK_BLOCKS.md)第 64 步在 4,700 段恢复两种决定，误差界仍有 2 个首选和 10 个四项候选未决。所算方向传输量约为一次稀疏汇总的 171 倍。

[23:30 两仓复核](UPDATE105.md)重建两个超过 300 项的路径差异，另一 SDK 学生分支在 44 个共同对照位置的成功数和调用数均与本分支相符。

[按训练输入连边](TALK_HUB.md)复算 41 种共享中心和尾部分组。128 个高频中心加共现分组少对 7 段，仍传约 70% 的字节。没有同时达到两项 99% 质量和一半通信的组合。

[x86 与 ARM 复算](TALK_PEER.md)中 41 个分组方案均给出相同决定。迭代法两处正确总数相同而逐段决定不同。保留 ARM 警告及替代乘法复核。

[无损统计传输](TALK_WIRE.md)在同一整数编码下将完整法降至 3,074,006 字节。最少上行未带来最少总流量。80 次单来源移除还原一致，前后差值会暴露贡献。

[两端从原文独立重建](TALK_MACHINE.md)后，特征和标签相同，两个 zlib 版本在 42 个方案上的流量记录相同。另见 [Chain 的 677 种分组](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d9579b6fdc74983d963a594329bf7bc88fcf2369/qualification/trajectory-useful-learning/circuit_transfer/RELAY_GAME.md)。

[真实 HIA 打分和精确排序](TALK_HIA.md)中 737,900 个分数逐项相等。Q24 十个未决选择只需重算 446 个乘积。原生八列路径目前慢于稀疏数值库。

[零点复查](UPDATE110.md)核对 51,584 个公开判分的分组计数。IFEval 同题两组记录的最保守净增为 222，由原模型均零命中子集的 +232 与其余题的 −10 组成。

[IFEval 原始公开判分](ANSWER.md)核对 4,328 个位置。p50c 在可直接观察的 100 条首回答中，空转非空的子集净增 41，双方非空的子集净减 3。完整面板上后者增益仍不能确定为正。

[有依赖的工具](SDK_ORDER.md) 在本地 SDK 跑完 219 个偏序。重复同一偏好仍放弃 85 项，按环追问 45 次后全部完成。仅凭训练证据不能排除四项任务改变规则。

[补问规模](ORDER_SCALE.md) 证明了只用第一轮偏好就能预选最少的一批问题，验收时仍只用成功记录。枚举六工具全部 130,023 个偏序，最少 97,630 次，逐环需 125,391 次。

[00:30 复核](UPDATE115.md)核对 98 份变动文档与 22 份数表。原生回路增加分片有 12/32 种净退步。秩五通过指定编辑，未保护的另一任务有 31/48 次改变。

[公开轨迹的偏序覆盖](ORDER_PUBLIC.md)仅 84/240 条成功测试轨迹符合串行、不重复且至少两项。零售可排 36 条，限制为相邻证据后仅 5 条。

[重复工具调用](ORDER_REPEAT.md) 的 171 条成功序列，转移表完整复现 113 条，反传 32 遍平均 113.67 条。反传第 8 遍更高，预先知道精确清单限制了外推。

[同序上限](ORDER_BOUND.md) 与 [电信留出](ORDER_TELECOM.md) 的 20 折经两种算法逐项复核。电信转移表复现 231/585 条，固定优先级上限 262，加剩余清单后上限 493。实际条件表只复现 175 条。

[HIA 转移表](ORDER_NATIVE.md) 实跑 4,938 次增量、80 次合并、240 次减表和 36,407 次选择。按名次压缩传输缓冲区减少 73%，只遍历可用项的 Python 仍稍快。

[支持限制](ORDER_SPARSE.md) 显示精确状态可用任何有票动作时至多复现 356/756，默认已复现 344。开发集选出的局部例外反而下降。

[局部成对排序](ORDER_PAIR.md) 在同一批 756 条成功序列中把默认 344 提升到 354，开发选择达到 350。电信两类主规则退步。

[01:00 复查](UPDATE124.md) 覆盖两仓 536 篇更新文档。受控 Transformer 移植证明已知架构下的可达性，八键纠错留出仍失败。按六方全部次序核算，正平均贡献不保证每次有益。

[无清单自主执行](ORDER_PROMPT.md) 移除未来需求后，近邻完整同序从给定清单时局部排序的 354 条降至 8 条。加入停止并精确搜索路径得到 12/756，仍低于整段众数 22。

[按批反馈](ORDER_FEEDBACK.md) 把首次任务的完整复现从 4 提高到 11/289，增量全部来自电信。重复请求从 8 提高到 85/467，只看同根历史达到 98。

[01:17 两仓增量复核](UPDATE130.md) 核对 70 篇变动文档与 16 个数据对象。1,004 段留出会话中解析方案少误发，但整段准确和拟合速度均落后普通八遍反传。

[逐事件核对](ORDER_JOINT.md) 在已有同根历史的 467 个重复请求上，加入异根记录新对 22 条、原对变错 35 条，与独立汇总界相符。

[01:25 更新](UPDATE133.md) 复算后续分块实现。三个种子的解析拟合均快过两组 BP，整段命中仍落后，调整统一或两阶段阈值也未追平。

[不使用任务编号的记忆](ORDER_MEMORY.md) 让完整复现从 96 提高到 123/756，新增 45 条，改错 18 条。去掉零售后净减 2 条。

[按历史收益选邻居](ORDER_NEIGHBOR.md) 自适应一位邻居复现 121 条，本机 123 条，全部合并 79 条。在所有教师都未见过的 213 条上没有增加命中。

[01:38 复核](UPDATE139.md) 把两次不同的 E6 构造分开。首个方案直接转移后 41 个环境的决策时序改变。Chain 五次操作只对应两个不同的采用输出。

[逐条采纳与可达上限](ORDER_ADMIT.md) 在全体未见的 213 条上，候选中只有 3 条含正确答案，本机已全部答对这 3 条。调整选路不足以改变该结果。

[按相似度上界减少查询](ORDER_LAZY.md) 将 1,641 次逻辑访问降到 466 次。756 条决定和 2,268 次退出对照均与相应全查一致。

[拼接与概率表](ORDER_NOVEL.md) 在全体未见的 213 条中可沿既有边拼出 88 条。共享加票只对 2 条，本机加票对 3 条。

[正确路径的精确排名](ORDER_RANK.md) 在全体未见的 213 条中只有 43 条具有正概率。四种模型各自的前十六名都只覆盖 32 条，均是历史有整段的请求。

[01:59 两仓增量复核](UPDATE145.md) 中 Qwen 完整模型的三种编辑首步均少对一题。Chain 路由胜自身三名专家，仍低于更大候选池中的最佳单模型。

[扩展相邻动作支持](ORDER_BLEND.md) 使全体未见任务中可生成的正确路径从 43 增到 88，前十六名覆盖却从 32 降到 30。

[固定十六个候选并保留新组合](ORDER_RESERVE.md) 的主方案从 32 条降到 29 条。按一阶表保留八位可找回三条新组合，同时挤掉七条正确路径。

[只观察教师第一步再接手](ORDER_TAKE.md) 在全体未见任务中下一步共享对 185 条、本机 183 条，完整余串却只有共享 2 条、本机 4 条。

[主动接手的全分母收益](ORDER_VALUE.md) 在 213 条全体未见请求中共 1,518 个动作，共享接手 66 次仅完整替代一个动作。逐题事后最优也只有 19 个动作。

[用历史实绩限制接手](ORDER_GUARD.md) 使共享学生在原顺序从 −145 变为 +41，本机同规则 +4。全体未见请求一律旁观。HIA 的 31,463 个整数判断全部一致，小批调用较慢。

[四批试验全部 24 种次序](ORDER_TIMELINE.md) 下，共享均优于旁观、14 次优于本机，7 次同时通过所有分域与未见请求条件。稳定正值来自本机已见的重复任务。

[02:32 主干与新增分支更新](UPDATE155.md)复核 E6 同支持编辑与 Adam、Qwen 完整生成、四端求解和 Chain 的五折文件路由。直接法在限制范围内拟合更快，端到端的质量和规模优势尚未建立。

[接手后失去教师答案](ORDER_CENSOR.md)重新生成下一批。共享在 24 种顺序中有一次总分转负。按过去得分选学生仅 8 种满足各项约束，全体未见任务没有接手。

[抽查用提议长度](ORDER_LENGTHS.md)覆盖停止反馈的 72 组轨迹。发布聚合计数用于独立计算抽查功效，未公开逐请求记录。

[02:55 两仓主干复查](UPDATE159.md)核对新增五臂时钟门。固定按比例混合不能保住原版平均回报。按各组等权重算，门控 Adam 的分布外占比临界值为 4.23% 和 5.15%。

## 独立终态、工具调用与跨题库迁移

[独立数值终态](CALC.md)让四个模拟接收者只看各自过去的计算器示范。本机答对 13/1,318，四端共用 35，人工库 61，组合 67。四端未超过人工对照。

[工具执行](CALC_SDK.md)用本地 Agents SDK 启动 4,857 次学生程序，逐一核对 18,271 次调用。返回数值 4,855 次，其中 176 次与官方答案相同。

[示范预算对照](CALC_MATCH.md)澄清本机 13 对共享 35。让单个来源也覆盖全部历史题后，最强单列为 40。仅用同一批四列均可用的题时，八种选择都对 37 题。[独立复算](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/0309c4a69d9c5fb7cef32d6f187766f5bbc48bbb/qualification/trajectory-useful-learning/circuit_transfer/CALC_OUTCOME.md)已核对八批逐步调用。

[03:03 UTC 分支增量](UPDATE161.md)覆盖 14 个移动分支，复核 161 份文档的对象及八份量化收据。31 维等长投影完整合并为 199/512。跨版本迁移按边界保存检查点四次快于重扫，三次快于先求和。

[接手后的缺失示范](CALC_HANDOFF.md)按 192 条独立维护的历史回放。主规则在原顺序接手八题，失去一道正确。放开门限后四端单独从全反馈 35 题降到 17 题。

[四进程精确路由](CALC_WIRE.md)将 3,459 次全查询减到 2,527 次，实际应用字节减少 16.25%，1,318 个程序选择保持不变。词项仍含敏感信息。[贡献与复算成本](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/6cb6cc9d3ea6e2d3a5e503b9c8901e5bbc650112/qualification/trajectory-useful-learning/circuit_transfer/CALC_CREDIT.md)已按每个接收者复算。

[算术选择器](CALC_EDIT.md)在只反馈所选程序时，直接块更新、线性反传、残差反传分别对 62、60、61 题，均低于按相似度的 67 题。候选全知上限只有 114/1,318。

[SVAMP 外部迁移](CALC_TRANSFER.md)中，直接写入与残差反传各对 24/1,000。只取前两数绝对差对 232 题，其中 207 题在完整扩展候选中都没有答案。

[直接学习基础动作](CALC_ACTIONS.md)在已见题库的三种顺序分别对 272、274、268 题，超过固定差值 232 题。只反馈实际动作时都低于 232。打乱后一端少对 3 题。[独立简单对照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/327e3bedd38cc3de96d1a6b3ee5135917a015ed6/qualification/trajectory-useful-learning/circuit_transfer/CALC_EXTERNAL.md)说明了原来的门槛为什么不够。

[03:42 UTC 两仓更新](UPDATE172.md)核对 16 个移动分支和 178 个 Markdown 对象。相同合成权重遇到信号反转仍会退步，原有成功身份和总成功数需要分开验收。

[CogComp Aggregate 迁移](CALC_REPLICATE.md)中，固定三端在线学习对 402、364、455 题，冻结旧读出对 339 题，最强固定动作 336 题。原补偿在新题库上使一个接收端最坏净亏 11.88533 分。

## 多语言与稀疏回路

[双源分步](MENU.md) · [核验预算](MENU_BUDGET.md) · [历史价值](MENU_VALUE.md) · [开发标签](MENU_LABEL.md) · [三源与冻结表示](MENU_THREE.md) · [退出与重放](MENU_RETRACT.md) · [独立核对](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/MENU_CHECK.md)

[四端自选连接](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/MENU_GRAPH.md)答对 1,028/2,320，比同边数固定图多 8 条，全连接还多 15 条。另见[固定算术图](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/CALC_GRAPH.md)、[在线试探](CALC_PEER.md)和[随机对照](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/9b22925288319322929c75947a626235accadc17/qualification/trajectory-useful-learning/circuit_transfer/CALC_CHOICE.md)。

[两仓联合复现](MENU_REPLAY.md) · [最新摘要校验](verify_joint.py) · [核验输出与时间范围](joint_heads.json) · [增量审计](UPDATE182.md) · [前次分支](UPDATE190.md) · [6,348 个可见分支](UPDATE198.md) · [主干更新](UPDATE195.md)

## 阻碍真实部署的证据缺口

1. **采集和撤回**。尚无真实多方宿主的逐用途授权、删除回执、隐私预算或失联后的远程副本处置证据。矩阵和支持集合本身可能包含个人信息。
2. **学生质量**。当前终局试验有明确的结构化输入和有限查询集合。开放任务需要独立拥有者的新数据、可比较服务结果、旧能力保持和同预算强基准。所有公开面板均已暴露。
3. **跨端组织**。同一操作者已完成多设备数值复算。需要按实际拥有者、未见任务、总算力分别扩展，加入断连和来源撤回，测每个新增节点的净贡献。无法从固定连接或计数自动推出基础模型。
4. **接受和结算**。节点原生执行接口不直接接受此类学生。目前没有新鲜挑战、独立消费、正式激活、链上支付或生产安装。旧源文件面板即使按最大匹配仍缺至少 29 个位置。该缺口只约束原面板。
5. **发布范围**。两个研究分支从既有 e814 研究提交分出。多台 CPU、HIA 与 Python 结果无权替代全量 Rust 构建、多平台 CI 或真实设备验证。每节给出适用边界和复核步骤。
