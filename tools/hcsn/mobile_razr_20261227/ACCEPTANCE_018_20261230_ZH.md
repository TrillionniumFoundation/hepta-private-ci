# razr 018 实机验收补充记录

日期：2026-12-30。对应代码发布：`63eaf70380de813e1f229815273d5f68a5910ea5`，版本 `568766018`。

本记录汇总 018 版本的实际验收进展，包括源码发布时已经取得的历史回执，以及发布后新增的回执。它只增加验收文档，不更改已冻结的源码、权重、JAR、APK 或资格统计。原 README 中的发布时状态保留其时间含义。设备私有 UI、账户数据、原始任务指令、设备标识、签名材料和完整私有回执不进入本记录。

## 当前结论

| 目标 | 实际取得的证据 | 状态 |
| --- | --- | --- |
| 手机本地 GPU 后台备忘录 | 三次独立 018 Notes 任务完成写入与重新打开回读；第三次含 12 次真实 NPU 业务输入 shadow；实际状态仍来自 GPU，物理屏输入 0，外部模型调用为 false；原资源释放已确认 | 这三个指定任务通过 |
| 普通 App 权限下的 Hexagon NPU | 真实 QNN HTP 图创建、执行与释放，原生回执及最终 018 JAR decoder 核对通过 | probe 通过 |
| NPU 对真实业务输入的 shadow | 58 份原件、12 次业务比较、1 次 readiness probe，原校验器和 CPU 13 对复算通过 | 该次真实 shadow 通过 |
| NPU 作为业务状态提供者 | 当前业务输出仍来自 GPU；NPU 回执 selected_for_business=false、state_committed=false | 未启用 |
| 京东搜索 | 登录浮层关闭成功；随后搜索入口的实时观测连续性变化导致第二个动作拒绝，没有提交搜索 | 未闭合 |
| 携程航班查询 | 已定位为初始 prepare 剩余预算 9494 ms、返回 9521 ms，晚 27 ms；019 已完成预算修复及 HOST 资格 | 未闭合 |
| 原控制虚拟屏最终释放回执 | 原携程及新增 shadow 控制 release 均已读回原请求的完成回执 | 原释放已确认 |
| 通用手机 RSI foundation | 当前仍为 4092 参数、32 输入特征、64 状态、28 输出头、epoch 1；没有新语义编码器或预训练 checkpoint | 未闭合 |
| 全 App、主屏任意并发及断开开发主机使用 | 尚未取得覆盖这些条件的完整验收 | 未闭合 |

AI MAX 的持久 HeptaRuntime 通道当前可用，本地工作环境也已恢复。原请求结果已协调，019 构建和 HOST 回归在 AI MAX 上完成。没有因断线重新发起原手机 Start，也没有把连接恢复当作业务成功。

## 1. 三次 Notes 任务

第一项任务使用手机 GLES HCSN 业务路径完成新建、标题、正文、离开、重新打开及精确回读。原任务回执包含 goal_verified=true、tool_workflow_complete=true、cleanup_known=true；12 次 GPU forward、6 次模型决定，另有一次 readiness。每次任务的 5 个逻辑操作均绑定拥有的业务虚拟显示，物理屏输入计数为 0。

该原始任务的独立历史审计读取 43 份原始文件，完成 312 项检查与 5 个跨文件连接核对。清理阶段的 control 观察不再满足新的 live/currentness 准入，因此严格 consumer 仍拒绝把清理观察当作新的运行授权。历史业务成功与新的动作授权分别处理。

第二项 Notes 任务带有显式 NPU probe selector，笔记业务仍由 GPU 完成，同样取得成功及原资源释放回执。它不是 NPU 业务任务。

第三项 Notes 使用显式 shadow selector，取得 12 次业务 GPU/NPU 同输入比较，完成保存、重新打开、内容回读和原资源释放。业务账本包含 6 个策略决定、5 个已接受动作和 5 次 GPU 状态提交。NPU 没有提交状态。

这些结果不包含锁屏长期运行、用户主屏持续手动操作压力测试，或任意备忘录应用的通用保证。

## 2. 实际 NPU 结果与范围

普通应用命名空间的原始回执记录如下：

| 项目 | 实测值 |
| --- | --- |
| Backend | QNN HTP，backend id 6 |
| QNN 运行时 | 2.37，build v2.37.0.250724175447_124859 |
| 图规模 | 174 nodes，212 tensors |
| 输入 | 31 个零特征加 bias=1；64 个父状态值均为 0.5 |
| native open | 约 549 ms |
| graph finalize | 约 55.345312 ms |
| 一次 QNN graphExecute 调用（手机 App 侧计时） | 约 3.925417 ms |
| 一个原 profiling event | 3339 微秒；不累加嵌套 profiling 事件 |
| 状态最大绝对误差 | 0.00026428699493408203，阈值 0.005 |
| 输出头最大绝对误差 | 0.001015007495880127，阈值 0.02 |
| 业务状态提交 | false |
| 作为业务后端 | false |
| CPU fallback | false |
| close | 约 251 ms |

NPU 原始回执审计完成 130 项检查；最终 018 JAR 上的真实 decoder/selector 验证完成 7 项操作。这些检查不是新的业务执行次数。

旧严格 signal 路径仍保留。实机能力查询显示 abort 支持、finalize signal 不支持、execute signal 支持；018 的显式 v2 retire-and-drain 模式允许原调用真实返回后清理，取消后的实例永久退役，迟到结果不能提交业务状态。本次实际运行没有触发取消，也没有验证执行中取消的延迟上界。因此不声称硬实时 deadline 或即时中断。

该结果证明小型现有 HCSN 图能够在此设备的 NPU 上执行。它不代表大规模 LLM 的 token/s、INT4 吞吐、长上下文容量或持续功耗表现。

### 真实业务 shadow 已完成

新增任务包含 58 份完整原件，原冻结校验器接受 12 次 probe=false 的业务比较和 1 次 readiness probe。独立审计重新运行校验器，得到与原结果相同的完整对象，并核验 66 条纯读取命令、前后目录清单及记录的普通应用身份。

实际 NPU/GPU 最大绝对误差为状态 0.00046819448471069336、输出头 0.009125709533691406，均在原 0.005/0.02 阈值内。ROOT 另用原权重和 CPU 参考实现复算同一 13 对输入与父状态：GPU/CPU 最大误差为 5.960464477539063e-8 和 9.5367431640625e-7；NPU/CPU 为 0.00046813488006591797 和 0.009125471115112305。复算没有新增手机执行、训练或权重修改。

12 次业务 QNN graphExecute 的最小/中位/最大值为 2.530157/2.780599/5.761979 ms；独立 HTP 事件为 1908/1965.5/3088 微秒，未累加嵌套指标。native open/close 分别 473/242 ms。这些是一次任务中的观测值，不代表端到端延迟或稳定性能上界。

第一次原件读取因 Android shell 不向外部 stat 继承 FD3 而失败，原失败保留。r2 只把两个描述符元数据读取改为通过 stdin 继承已打开 FD，原路径/UID/大小/摘要和前后身份检查不变。新增原 shell 回归后，私有 collector 的本地及 HOST 各 178 项检查通过；随后 ROOT 对同一已完成任务进行一次成功读取，没有重放任务。

业务状态仍来自 GPU。全部 shadow 以该轮 GPU parent 为输入，尚未验证 NPU 状态连续递推。正式 NPU provider、取消时序和完整业务验收仍待闭合。公开的 [collector 说明与模板](evidence/npu-shadow-collection-r3/README.md) 区分真实结果与经过脱敏、需要重新绑定和验证的源码模板。

## 3. 京东失败与 019 候选

018 在真实京东后台窗口中关闭登录浮层，并验证关闭后的状态。第二个 OPEN_SEARCH 动作准备时，同一目标窗口中的搜索入口范围发生变化，错误为 GENERAL_APP_ACTION_GENERAL_APP_AX_CONTINUITY_TARGET_STATE_CHANGED。

原始读取记录中，一次完整观察耗时 10972 ms，后续准备读取耗时 7206 ms；该次拒绝后，旧动作窗口剩余时间上界为 8794 ms。若后续的新观察和派发准备读取各耗时 7206 ms，仅这两次读取就需要 14412 ms，至少超过该上界 5618 ms，尚未计入模型与其他校验。该计算用于验证原窗口耗尽时必须拒绝，不表示实机已经执行了这两次后续读取，也不声称所有读取耗时相同。原结果保持失败，没有搜索提交或第二次输入 claim。目标业务资源和控制虚拟屏已释放。

019 r2 源候选选择退役旧提案、重新观察并生成新提案。原 600 秒任务预算、模型轮次预算、task/runtime/resource/gate、原 1500 ms 准入及每个新动作的原 16 秒 preparation 约束保留。旧 NODE/FRAME 恢复路径不变。新分支限定精确的未 claim TARGET_STATE_CHANGED，最多一次；新的完整观察产生新 UUID 和新模型轮次，第二次失败结束。

019 r2 候选及配套 consumer 已完成独立审查、实际组合 JAR 构建和正负资格。组合 JAR 为 1771d5f9fe7c3f283cd60e6f6a65ba602d837919aac095a111fa02ea6cb16d65；未签名 APK 为 2e7f4c1966642f31b23667292f374c8340c7b95b6098969706ff805b1673a324。实际 HOST 资格去重为 2091 项当前断言、96 项旧版对照，配置 98 项另列。四项旧结构断言的失败回执保留，对应行为和019精确差分另行验证；没有改写旧失败或声称旧套件全部原样通过。

本记录更新时019尚未完成签名安装和真机复测。JD consumer 仍区分新轮次数值链成立与真实商品结果面资格，不把 HOST 通过改写为查询成功。

## 4. 携程与主屏任务的关系

稳定存在的无关主屏任务不是一律拒绝后台任务的条件。018 发布源码仍检查目标 App 的拥有关系、显示、用户、真实窗口 token、当前任务历史和读取期间的物理状态一致性；用户旋转主屏、改变显示状态或让 AM/WM/Recents 快照失去一致性，仍可能触发拒绝。没有将这些拒绝改成对主屏任务的自动清除或迁移。

018 原 broker 与 permission 记录已取得并交叉核对。其初始 prepare 请求剩余 9494 ms，实际返回耗时 9521 ms，晚 27 ms；失败链为 PROFILE_PHYSICAL_AFTER_LAUNCH / PROFILE_MONITOR_READ_DEADLINE / TASK_LOCATION_CENSUS，模型轮次和业务输入均为 0。该记录证明请求时限耗尽，没有证明主屏已有任务冲突。

019 保留物理显示和真实 owner 检查，对新建的 user10 携程 prepare 请求在原 21500 ms 总准备预算内重新分配：初始 cap 为 12000 ms，仍预留至少 6000 ms 后续预算，socket 仍被实际请求 deadline 截断。其余 App 的 9500 ms cap 与原后续 7000 ms cap 不变；没有延长原失败任务或跳过初始化 owner 验证。

018 原终态接合路径已对该失败任务取得 process exit=0、真实 output EOF、原 worker 已退出、原 journal 退役和当前资源 absence 的证据；这证明业务资源清理，不证明航班查询成功。该原控制虚拟屏 release 已从原持久请求读回完成结果，未重复执行。新增 Notes shadow 的控制屏释放也已确认。

## 5. Foundation / Cell / Neuron / HIA 的实际缺口

当前 checkpoint 仍为 16432 字节，SHA-256：

`cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced`

本轮没有新增大规模模型训练。当前核心输入是 32 个显式控制特征。真实词面、完整 UI 语义与目标约束还依赖外部的有限解析、候选过滤和字段拷贝。核心在相同 features 与父状态下输出相同分数；单独编辑输出头不能恢复输入表示已丢失的区别。

针对现有 018 JAR 的表示审计使用 6 对明确标注的合成输入，完成 24 项检查。它不是手机模型训练。此前 33 个 finish-head 参数编辑仍保留其原有限任务范围。

本轮先核对 main `fc44989916a2832869db235845924ad403825b2d`：相对 `8f76f94205906ce70aeb6d8c558cb5b1524d609b` 增加 36 个提交、145 个文件，集中在 encoder/control reduction、belief、continuation 和 HCSN cost/reset 理论；tools tree 与 hcsn_foundation_20261227 tree 未变化。随后进一步核对 main `ecbec8d2b56780f706d6e0d5b44fc528086f6700`，仅新增 3 个提交、6 个真实生成分布约束下 NDU 训练的理论文件，没有修改手机源码或 foundation 权重。

进一步检查 main `a344ea8e4c45f4105bd9aa1bc7ac6109be872c24`，相对已审计的 `150d86734f323326bdee2cc64099614ad49a31c8` 新增 50 个提交和 262 个文件，包含新研究权重及消费者。ROOT 已阅读全文和源码：[leased_stem](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a344ea8e4c45f4105bd9aa1bc7ac6109be872c24/tools/hcsn/leased_stem_20261230) 与 [完整重放编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a344ea8e4c45f4105bd9aa1bc7ac6109be872c24/tools/hcsn/replayed_feature_edit_20261230)。

新研究基座为两层、宽64，37380个F32参数与30个F64记忆参数，316个连续状态；NPZ为156746字节，摘要 a6033e935f82dbb06b7c54c66f9ec9e7103404314e0f5670a09ebcc216f5614e。它具有b/ready/theta状态、事实槽、固定版本、采纳、回退和跨核心全历史重放。输入仍是已有字段语义的numeric32；实验的最终动作依赖已识别回执的事实槽，不能当作语言或多模态foundation能力。该权重尚未部署到razr。正在建立独立Android参考消费者，不把旧64状态模型或现有NPU图重新标为此模型。

已阅读全文的 LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md 区分真实生成条件分布 P 与学习的预测分布 Q：Q 变得更乐观不等于真实生成能力提升。其 WSP 接口要求冻结新旧候选身份、真实轨迹及评价/成本定义，再用有效误差界下的正收益间隔决定采用更新。该稿没有新采样、改变模型权重或执行 provider；该理论稿本身没有新的手机训练权重可直接部署；随后新增的研究权重及其尚未完成的手机接入已在上文单列。

新理论要求表示保留动作合法性、条件转移、成本和终值等控制信息，并为近似误差给出条件；它没有把未测量的表示误差置零。当前成本/reset 文稿也区分确定性 frozen-rate mean-flow、预期事件积分和真实随机 spike/reset，不能将不同机制的“事件”混作一次实机证据。

HIA 目前提供真实的本地 ARM64 张量边界程序，包括维度、有限值、范围和 bias 检查。整个模型、全部工具执行器及所有 Cell/Neuron 学习路径尚未由 HIA 原生实现。要达到目标，需要语义表示、真实任务轨迹、独立留出任务、受保护权重编辑、状态更新与回滚，以及量化/端侧数值验证共同闭合。

运行配置已退役 24 个旧 LLM profiles；上述 Notes、JD 和 Flight 任务未使用外部模型。这不等于目录中所有历史模型资产已经删除。

## 6. 构建、清理与保留范围

018 完整冻结 HOST 资格为 1322 项当前检查加 82 项旧基线对照，共 1404 项；另有 98 项运行配置检查。公开 Java、native 和 consumer 子集保留各自计数口径，不能重复相加为更多手机业务测试。

已安装 APK 的 SHA-256 为：

`b2f8513babddc9590f272314638afe919429db92fda0bf3e58477a36130a7e83`

本次已核验并删除 326 个精确冗余文件，释放 allocated bytes 433418240，约 413.34 MiB。这项清理有独立记录，不与其他可能重叠的旧清理数字重复累计。

仍保留唯一源码、签名材料、许可证、最终产物依赖及未替代的必要基线。8 个缺原稿 family 对应的 64 个继承 class 仍依赖原基线 JAR；完整从零源码构建尚未闭合。不能为了只保留一个目录而删除仍必需的构建输入，或把尚未验收的 019 替换为最终版本。

## 7. 原始证据摘要

下表摘要用于关联已读取的私有原始文件；仅凭摘要不能重放操作或证明当前状态。原始文件由原拥有者保管，不随本次文档公开。

| 记录 | SHA-256 |
| --- | --- |
| 第一项 Notes 原 RESULT | a050b00897dc8df6d25df470ee78492f1289baf15cc1ce6856c843016d5e8194 |
| 第一项 Notes 历史审计 SUMMARY | 66d4ab9ef5ac71c593bc7a5c097d807a264f608d2260d54f073a3c62027c10cb |
| NPU probe Notes 原 RESULT | e75a6c8ebca1cc7319400669beae460b283aeb3c44a804d48aa0c7937269029b |
| NPU 原始只读汇总 | 58be7ae062f6f2db483a2a98a73cbde7026b696e50ba8bb059c6ae6eafd430a1 |
| NPU 原回执独立审计 | 100334b01662555266375acff73448f9f2c1d179c08dc7c3c69f469e87d8ce01 |
| 京东原 RESULT | 91d93b893e3ba60e563483eb41d60e10191b3ef0a5cc07a5bb721be2ec85d1c7 |
| 携程原 RESULT | b38aac323fde5fa3e516546c993726d4aa776fe91727b9bced1265d6d285e9e4 |
| 携程原 completed broker origin | b88a5ac0e5ab1eda8dbcbcb2be1b176db2c692483f8fa7a44e89be6247e74287 |
| 携程原资源 absence proof | 38874b068e0217687c8db685784027b3681fdc2bfc44b69cbfdfd2c05c07a40d |

原未知请求和真实业务 shadow 已完成核对。后续继续019签名安装与后台真机验收、独立NPU业务状态递推、最新研究基座的手机移植及最终依赖清理。当前状态为指定备忘录任务和真实NPU影子推理通过，通用foundation与其余业务目标仍未闭合。
