# 前瞻有限总体评价协议 V1

状态：SOURCE_ONLY / PROSPECTIVE_DESIGN。本文冻结数学评价范围和输出顺序，不是媒体下载、模型执行、统计或求根授权。唯一后续执行者仍为 runtime；实际 SOURCE/RUN/输入/环境/资源与运输须另外终审。本次所有媒体、模型、native、根与训练调用为 0。

## 1. 固定总体与不可替换条款

总体为已保留官方 test-dev.txt 中 30 个 capture，严格保留该文本顺序；完整名单与每项 weight={numerator:1,denominator:30} 见 FINITE_INDEX_V1.json。每个 window_start 固定为 0，past=[0,1,2,3]、future=[4,5,6,7]。不因输入缺失、执行失败、cell 不支持或结果不利删除行、改权重、换帧、换 seed 或补另一 capture。

metadata receipt 仅证明已取得目录/split/README 文本与名字交集，当前 0 JPEG/0 解码/0 模型；官方 ZIP 大小与成员索引不等于本地已取得像素。README 的 Credits、Terms 和 SOURCES.md 要逐源核对，许可资格由独立来源阶段处理；本文不扩大使用授权。未具备许可或数据资格的行保留 reason/status，不能为了维持完整矩而读取它。

这是一份固定有限 benchmark：不使用“IID n=30”或“新自然总体独立校准”措辞。固定后新评分一旦揭示，后续调参再用这些数据应标为 development；原 21/34-capture 数据已有使用史保持不变。

## 2. 执行前冻结的六类身份

| 类别 | 必须固定的内容 | 不允许的替代 |
|---|---|---|
| 数据 | 30 索引/顺序/权重、archive/member 身份、window、原预处理与 shape/typed hash | 仅 capture 名或“同来源” |
| 模型 | image/video checkpoint/config、adapter/HCSN 源、FP32 环境、seed/RNG/state 合同 | 只换 SHA 标签、复用别世代输出 |
| 在线策略 | 原 train bank、cell 特征与阈值、旧 proxy atom 映射、catalog/solver/source/真实预算 | 预先装入新评分或新 census 最优 |
| 目标 | image 目标 frame 3、video 目标 4–7、15 计划、配对/缺省/失败规则、量化单位 | 将图像重建改叫未来预测 |
| 成本/时钟 | 8 generation + 1 setup、owner/资源价格、cleanup/close、native 工作单位、host 单列 | 平均未知费、免掉已付 setup |
| 证据与资源 | 每阶段调用上限、无重试/有限重试规则、部分输出、seal、readout、存储/墙钟/内存门 | 成功后补决定哪些失败应保留 |

数据准备与 scorer 可拥有 future 私有字节；它们必须与 policy/encoder/decoder 输入路径隔离。纯数据完整性/类型资格可按预声明读取未来文件的身份和格式，但不能将未来像素、统计、损失或可导出的标签送给在线选择。新的全部数据和执行协议应在任何未来评分前冻结；数据资格失败保持原行。

原模型、原旧 policy 与其 source/namespace 不变。新的有限 census 目标具有单独 digest，不伪装为旧 CellLaw 或旧 GroupValue。原 21-row validator、每组 21 支持/5 计划和宽度 128 保持；任何新 evaluator 扩展必须另版审查。

## 3. 两条读取路径和封存顺序

### 3.1 过去路径

每个请求仅收到固定 past 4 帧及其来源/hash、capture ID、只由 past 计算的两个特征、真实 owner frontier/余额。特征沿 S01：frame 3 三通道字节和；相邻 past 帧绝对差和；固定阈值决定 4 个 cell。记录实际新 cell 归属，不能预填全部落入旧支持。

在线原策略读取旧 21 条 bank；旧 self-exclusion、不支持 cell 拒绝与真实付费 setup 原样保留。若某请求不受支持，记录 unavailable/失败及已付费，不用隐式免费 copy 或新 bank 补救；任何显式 fallback 都是另一已冻结策略。

### 3.2 原始输出和在线选择 seal

模型看到的仅 past 与自身生成状态；所有 required output/prefix、线上选择、原始 native 响应、真实费用、owner admission/complete/stop/close、失败/partial、RNG/模型世代身份先保存。之后对本轮**全部**请求的输出与在线选择形成不可变集合 seal；seal 应覆盖失败行及未产出状态，不只覆盖成功文件。

slot 1 copy 的实际 outbox/ack、0 NN、真实输出 bytes 与收费依原 common-owner 合同；不能只凭公式把一条未执行的 copy 记录为已交付。learned 和 video 原 decoder 的每个前缀、数值环境/生成历史要与固定来源绑定。

### 3.3 后置 future scorer

scorer 只在验证全轮 seal 后读取 future 目标并产生损失。必须验证输出哈希、窗口/时间对应与同 capture 配对，保留全部 rows。策略执行进程无 scorer 返回通道；后置损失不能使本轮在线选择、输出、seed、cell、样本或预算改变。

不能先逐 capture 评分，再据早期得分停止/替换后续 capture，却仍称全 30 前瞻 census。资源耗尽或运行失败可停止实际工作，但所有尚未完成项留在分母和缺失区间中，事实完整度为 partial。

## 4. 15 计划配对矩阵与真实路径的区别

一条 canonical learned-image + full-video 轨迹可提供 image 重建与四 video prefix 输出。若经源审和固定实际资格建立**相同输入、参数、RNG、数值环境、状态历史下，计划差异不改变所引用前缀输出**，可据这条轨迹与已验证 copy 目标组合 15 项内容收益。结果必须标为 derived_content_counterfactual；这不是 15 条计划分别执行的 owner/墙钟/失败轨迹。

未建立该前缀等价时，未执行计划的值保持区间或 unavailable，不借用另一计划输出。若选择真正逐计划运行，则须另冻调用与费用上限，并在评分前一次性决定，不能看到结果后补跑较有利计划。

每条记录至少区分：

- actual_online：本请求旧策略实际选出的计划、真实运行与成本；
- canonical_output：专门为后置 census 产出的固定参考输出，其实验开销不加入或抹掉在线账；
- derived_content_counterfactual：有前缀复用依据的未执行计划内容分数；
- actual_plan：如确有独立该计划实际执行，附自己的 owner/成本/失败记录；
- missing_or_invalid：保留有效区间、失败类别及证据，不制造输出。

所有行必须有同一 model_family_generation；capture 级执行 binding/frontier 则分别保留，不能为了比较而伪造为同一请求状态。

## 5. 调用范围提案与执行前剩余门

本包不生成 invocation，也没有实际预算批准。下表是后续最小完整内容评价的**源推导工作上限提案**，只在上节前缀复用资格成立后适用；不得把它记录为已实际消费。

| 工作 | 固定范围/上限 | 计数语义 |
|---|---:|---|
| canonical 输出 | 30 capture × 每完整 image/video 10 NN = 300 NN | 每 capture 的原 image 2 根调用与 video 8 根调用；不含重试 |
| 旧在线 Copy15 请求 | 30 请求 × 最多 10 NN = 300 NN | 依真实选计划逐项计数；copy/absent 可更少；失败仍计实际 |
| 在线 native | 每请求至多 3 个原组，总至多 90 次 | 包含实际启动后失败的调用，失败 W 仍可未知；不补一次免费重试 |
| 后置 scorer | 每 canonical capture 的 1 图像 + 4 视频损失 | 只取 sealed 输出；缺失则区间，不起模型 |
| 后置 15-plan 内容矩阵 | 固定 30×15 个逻辑条目 | 派生算术/评分成本单列，不叫 450 条真实 owner 执行 |
| census/区间/oracle | 另冻有界 evaluator | 不用本表给旧 native 放宽 21/128 门 |

300+300 是两类明确不同路径的 600 NN 上限，不是必然实测数；任何 runtime 核查发现更严格计数应在第一次实际冻结前修订、保留历史。额外模型资格、崩溃/拒绝测试、native 根参考和媒体准备都不隐含在内。它们若需要，另列来源、次数与资源。

墙钟/内存/进程树/序列化 caps 必须由最终源码和正式环境在 RUN 中设置；本协议不凭旧小实验替 30 请求猜定 wall time，不允许超门自动延长。四轴物理计数、owner 次数、retained bytes、output bytes、原 native W 与 host 时间均须真实收取。缺失任何必要计量时完整费用效用相应为 unknown/interval，而不是 0。

## 6. 完整、部分与不可评分状态

每个 row-plan 必有预声明 status 与原因。输出字节缺失、读取失败、来源资格失败、数值域失败、未执行、不支持 cell、scientific timeout、paid setup 失败分别记录。成功输出的内容评分可成立而完整净效用因费用未知仍为 null；两者不能合并一个 PASS。

已知合法支持 \([-1,0]\) 而值未知时使用该全区间；只有支持已证明才可这样做。已评分有效项为 singleton 或含数值误差的有效区间；数学区间、计算 outward 证明和数据完整性三个字段分开。不存在外部 delivery ack 时只报告本地保留/读出范围。

理论包按固定权重保留所有行，不筛选成功子集。允许另外展示“成功子集均值”，但必须独立命名、同时给覆盖权重，不能替换主有限总体指标，也不把条件报告包装成无条件误差保证。

## 7. 三套矩、全局汇总及 oracle

后置阶段应分别保存：

1. 原部署 proxy 在旧数据上的固定矩与费用身份；
2. 旧 21 数据改按同一 paired atom 定义所得的 census 矩（独立目标版本）；
3. 新固定 30 的 paired census 矩或缺失区间。

先统一 payoff/量化定义，再做 old-paired→new-paired 的事后差，单独列 old-proxy→old-paired 的映射差。未支持或零质量 cell 不补 0。

对于每个共同合法固定计划，使用整个有限联合律和真实成本合同得到内容矩及条件性的值界。对于在线 cell 策略的全局内容收益，先组成实际 \(G_{i,a(c(i))}\)，再用全方差分解。若费用/合法分支随 cell 变且未实现相应联合信息递推，global_policy_full_ndu 仍为 null；不能以平均 cell utility 代替。条件 cell NDU、全局联合 NDU、平均条件 utility 是三个可分别定义但不相等的对象。

后置 max-plan 是 oracle_diagnostic。报告 robust regret 时逐项验证所有比较计划的同 owner/相同信息/存储/可行集、完整费用、合法域与同时区间。未知 native 或 host 费用未覆盖时只报告 generation regret 或明确条件范围，不伪造 full regret。全部后验枚举/求根费用计入实验成本，不反馈原线上策略，也不把 oracle 当免费部署选择。

## 8. 必须保持的实际历史

依据已保留 ROOT 实际门 [S17]，旧 Copy15 的 15 成功 native 加 1 真实收费失败、失败 W/完整 U 的 NULL、四请求全负净差、原 aggregate memory 证据边界与全部 V1/V2 修订历史不变。本文不把新理论改写成旧 actual 通过自然校准，也不宣布新的 30 capture 优势。

后续如果把新 census bank、解析界或 oracle 加入新在线 planner，必须生成新 task/objective/model-law generation、付真实费用并重新资格。原请求和 durable state 继续绑定原版本，不恢复到新表后仍标旧 epoch/计划。

## 9. 后继产物字段及本次状态

建议公开报告至少包含：index_digest、weights_digest、past_features_digest、model_generation、old_policy_generation、score_target_digest、cost_clock_digest、feasible_catalog_digest、all_output_seal、future_score_seal、每行状态/权重/区间、三套矩身份、native W/失败 unknown、物理/owner/host 计量、numerical_enclosure_verified、oracle_scope。

本次字段状态固定为：source_only=true；metadata_available=true；media_obtained_by_this_task=false；new_model_calls=0；new_native_calls=0；new_root_evaluations=0；new_training_updates=0；new_finite_census_complete=false；prospective_evaluation_executed=false；natural_population_IID_established=false；true_full_X_conditional_error_bound=null。执行后应写新的实际 receipt，不倒改本 SOURCE_ONLY 原件。
