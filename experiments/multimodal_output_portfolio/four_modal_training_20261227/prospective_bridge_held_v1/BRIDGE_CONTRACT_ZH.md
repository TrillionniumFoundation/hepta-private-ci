# 四模态 B checkpoint → 七视频前瞻评估桥 V1

## 1. 本片交付与当前状态

这是独立新协议，旧 `ndu_text_block_prospective_evaluation_v2`、withheld V1、当前 A/R/B V2R1 一字不改。新增七份 Python：一个可独立启动的**只读 checkpoint 导出器**，以及前瞻模型冻结、公开输入准入、固定前向、完整保留字节核验和硬目标求值组件。这里只做源码与 AST/compile 检查，没有导入候选，没有导出真实 checkpoint，没有调用模型、encoder、native、codec、目标或 START。

当前开发训练是 **P18_08、P31_06（原 ordinal 2、3）**。旧设计的 P25_05/P30_113 及其负结果保留；不能把新 B 描述为旧 V2 训练作业。A 已有真实成功结果；R 已由 root 报告成功；本交付不填尚未收到的 B job、结果、训练 capture 或选择结果。所有实际 B 字段是以后从成功原件读取的必要输入，不是假成功占位。

本片不是完整可立即启动的七视频科学闭包。`MISSING_GATES.json` 明列尚不存在的输入 producer、28 组新编码、完整新 generation/score 正常执行外壳与目标释放准入。现有源码已经解决可在 B 成功后立即使用的参数导出和前向/求值数学接口；没有用缺数据为理由伪造 checkpoint，也没有用通用 storage 成功代替科学准入。

## 2. 身份与暴露范围

固定全部七个 metadata 候选：P17_01、P17_02、P17_03、P17_04、P37_101、P37_102、P37_103。它们是既有 train/validation 库存中、两个明确绑定历史 cohort 的 32 个已曝光 participant 以外的剩余身份。parent 的 `root_metadata_scope_review_v1/RESULT.json` 已给出 700 official rows、3375 publisher rows、1447 项检查的限定结论；本片引用该原件，不重算或扩大它。

以下事实同时保留：

- 原 train/validation annotation CSV 曾整文件获得、读取，标签历史不能写成零。
- 这两个 participant 的全项目、全 owner 历史接触不完整；foundation encoder 预训练重叠未知。
- 目前没有这七个视频的实际窗口、公开观察 payload、观察 identity、embedding、私有 target commitment 或完整媒体 SHA；publisher MD5/URL 不替代这些原件。
- 原 V1 要求四个全新 participant 在该库存不可满足的结论保留。本片不是 V1 的事后成功。

允许的表述是“开发冻结后，在两个已登记训练 cohort 之外进行 participant 隔离的前瞻流程评估，并披露标签历史和预训练不确定性”。不能称全球从未接触的 holdout、IID 样本或两 participant 证明人群泛化。

每个 participant 的全部库存视频均保留，不能因下载失败、目标较难、收益为负或 codec 拒绝换视频。最终每行失败也属于报告。模型冻结后，新的 window producer 必须遵守同一预先固定、与质量无关的窗口规则；例如旧设计的“最早合法 action window”只有在其原始 source、annotation 访问、实际帧数/时钟检验完整绑定后才可复用。不能凭 duration×fps 造帧数，也不能在标签/质量已返回后移动窗口。

## 3. B 的真实 checkpoint 来源

冻结 B 的 `RESULT.json` 保存选择索引和 owner identity，并不包含可直接加载的全部参数。新 `pe_checkpoint.admit_B` 要求原 A 和 B 的四个 normal 原件、两份原始归档、源清单、source-after、原 child/PROCESS/receipt。B 六 phase 的原 typed journal 全部读回，再定位唯一标签：

`mm4.training.complete_fixed_two_candidates`

它保存 `shared['candidate']['actuator'/'critic']` 与独立 `direct['candidate']`。低层 `GraphView.restore_live` 在原 27 类、1M 节点及数组上限内按原字段、类型、顺序、别名和 F64 字恢复；它不会运行 forward、构造器或优化。恢复后调用已有 validate/check，会重算原 seal/hash，不能写所有 seal 调用为零。

A 专用 `admit_generation/restore_generation` 只负责 A。B 使用新完整准入，不能把 A 的通过当 B checkpoint 证明。B 全归档/typed 审阅会读到**已有 development 监督返回**；这里的零目标读取只指不打开新的原始目标 source，不表示从保留档案未见任何旧标签。

导出 NPZ 恰 58 数组：原 23 块 829287 词、独立 kernel 两数组 32 词、baseline/shared/Direct 各 11 块（9 个 actuator 块与2个 critic 块）。完整原字保存后逐数组 dtype、shape、原 bytes 与 SHA 再核。原 initial mode、beta、源 identity、text owner、actuator、critic seal 全部绑定。原 23 块不是重新随机初始化；加载时依原 `mm4_restore._restore` 重建其确切布局并核旧 owner，新增三个 actuator/critic 只从该 checkpoint 词恢复。

`export_checkpoint_once.py` 的独立未来入口要求 root 新 publication、完整 actual A/B binding、当前原始 source/executor 的全部字节及原 Python/NumPy 锁。只读上限 900 秒、CPU600/660、AS2GiB、单 CPU、单输出文件/归档256MiB。它不授予下一科学运行权限，不启动子科学作业。实际 job/结果/归档现在均不存在，不能把 AST 当作导出成功。

## 4. 在测试之前固定的四臂

| 前瞻臂 | 参数来源 | 模式来源 |
|---|---|---|
| original_static | 原 owner + baseline zero actuator | 原 mask0，始终固定 |
| shared_static | B shared actuator | B 的 `same_shared_owner_best_constant_subset_index` |
| independent_direct | B 独立 Direct actuator | B 的 `independently_trained_Direct_best_constant_subset_index` |
| development_selected | B 原选中 owner/critic | B `selected_index` 原模式 |

B 的50菜单顺序逐项核对：baseline静态0–15、baseline可见policy16；shared静态17–32、shared可见policy33；Direct静态34–49。前瞻代码**不调用**开发选择函数，不对新结果 argmax，不重新生成步长或方向。四臂即使重复也原样保留，不在看过输入或输出后去重、换臂。

选中的模式若是常量 mask，七行均同 mask；若是可见五动作 policy，只复用实际保存的 controller 参数、4.0 温度、input-only budget 特征、Stop 支持、原 kernel 模板与费用。它不是人工预声明 A/B 冒充 learned policy。当前只有有限支持枚举，没有部署随机采样器；机器 F64 policy/log 与严格归一实数 law 的区别照旧报告。

模型词、这四臂、encoder/model 锁、窗口规则、公共 mask/codec、指标和费用必须先发表冻结。之后 producer/encoder 的实际 request 绑定该冻结身份。`pe_public.preparation_plan` 只创建身份声明，不执行输入生成；`admit` 要求新七行独立 upstream 验收的原文，不能直接把旧 P18/P31 encoder 成功或一个 passed 字段扩成 P17/P37 的准入。

## 5. 真实前向及静态等价边界

`pe_forward.run_row` 复用原 `modal_execution.prepare_root/direct/paid_branch/emit`。每行每臂实际重新经过 frozen input adapter、Walsh 初值、readout、四个旧 head，再运行该臂实际需要的模块。没有重新运行 foundation encoder；公开 F32 unit 词仅原样提升 F64，不重新归一化。原 23 块、kernel、ψ、codec 和费用完全不更新。

常量 mask 只执行选中的 root 模态，按 T/I/A/V 原顺序。其最终 payload 与旧 `static_subsets` 同一 mask 的数学/算术路径一致：每个模态最多调用一次，使用同一个真实 root composed 值；该模态的残差只写该模态原缺失位置，读取的 features/stencil 不被其他模态编辑改变。其他模态 carry 原输出。这样保留同参数 Direct 的强基准，不收费假装执行了未选模块。新 Frame 的 kind/history/identity 可以不同，不能宣称 frame 原字等于旧保存 B frame。

可见策略臂实际先付四个 root block 的共同前缀，再计算 controller。Stop 是这个共同结果；每个 modal action 的两个真实 sign 各跑16 q.step，末 state 再进原 readout/head 与所选模态 actuator。所有9个结果重新 compose、serialize、decode、assert-visible。离线八个条件分支都记入实际计算，不以只选一条路径的规范效用价格冒充整个评估的耗时。

## 6. 固定计数与储存

每个静态 row/arm 有 `19 + 2*popcount(mask) + 1[mask=1]` 命名调用。最后一项是复用原 T verifier 的显式调用，不改变算术。每个可见策略 row/arm 恰319调用：root6、四block8、critic/policy2、八branch各23、九compose各13、两个paid-text核验。

每个公开行读取/packet准入/四次F32提升17调用、4个observed decode。七行共119。四臂共28个 fresh root；若选中臂静态，则28 bundles/112 payload，若可见策略则84 bundles/336 payload。只允许最后一臂是policy，最大命名生成数 `7*(19+27+27+319)=2744`；静态情形最多700。policy 情形真实896 q.step、56 actor、56 kernel、28 fresh native LINEARIZE；0更新/DP/LP/VJP/FD/compile。每个 policy 行使用独立fresh4L worker，预期23个完整 native callback，不能反序列化旧 factor。

硬评分每bundle为原 exact_reward 加其4 decode、4 visible，共9命名调用；policy每行另4C0和2CE，最后固定24 context/participant CE调用。最多822个评分/CE命名调用，尚不含未来独立目标释放器的 I/O 命名统计。`declared_matrix` 从**开发冻结模式**计算矩阵，在测试之前确定，不看测试质量调整。

`pe_prediction.generate` 为每个公开行、每个 row/arm 使用独立原 PhaseRetention，保留全部 request/return/分片/ACK/异常和原 codec 内部返回。legacy storage `kind='training'` 只取其通用辅助格式，语义训练调用仍为0；不能误报为原 N2 full/direct seal。独立 `verify_all_predictions` 逐完整 typed 图和每个原输出 capture 验全部 bytes/decoded/visible 返回及观察 identity，0codec重放。整棵 row 图先完整 validate；随后只投影 identity/metadata/emitted，不把含全部 stencil tape 的大图送入原32768节点小投影入口。原1M全图门与32768小投影门均不扩大。

这些组件的 phase 上限建议120秒、public raw128MiB、row/arm raw768MiB；35 phase 的总和是明确有限上限，不是已测速度。完整未来 normal 总时限、总磁盘/原始数据/归档门与外层 failed-prefix 必须在后续完整执行器定稿时批准；本片没有给未实现的 normal 随意填“通过”。原 A 或 T 的时长不能替新 N7 耗用证据。

## 7. 全部输出封存之后的目标与指标

未来新评估必须是 generation → 独立正常读回 → operator target release → score 的明确边界。第一次新的科学 target source 接触之前，七行四臂全部112或336 payload已封口并全字节读回，且原正常终态、source-after、完整归档均通过。缺一行不能先评分其余行后挑样。新 target 源按7 descriptor＋28 payload固定一次释放；operator transport 及未知/失败访问历史另列，不能将 accepted distinct originals 数当整个项目访问总数。

本片**没有**读取目标或提供绕过该正常/归档门的私有读取器。`hard_scores` 只接受已经合法释放的四模态 target tuple；取得这个tuple的 source准入和normal consumer仍是待补齐的执行门，不因纯函数可调用而自动授权。

评分复用原真实整数/byte hard codec：各模态有理质量、`G=sum(q)/8+min(q)/2`、完整payload SHA/visible一致性、每条实际费用、静态净收益、固定policy的recursive NDU、full physical-path external CE和不同后验分别保留。不在测试上重算DP/LP、拟合head/critic、更新任何参数或再选择模式。

原 `mm4_fees` 逐行按实际 visible_count 重算旧 setup/copy、原PRICE F64与9/18乘积词、extra-root保存词、新规范modal/critic费。ψ由同一原 state规则生成；critic/root费仍在原位置扣一次，terminal/current分别位于C0内/外。它是相同效用问题，不是实际硬件时间已标定的声明。

context采用participant等权：P17四行各1/8，P37三行各1/6；两participant内部另报均匀视频CE。该加权是预定研究目标，不意味着七个独立人群样本。机器 `_ce` 使用实际保存的 log/F64 算术；有理 hard quality、规范权重与严格实数/IEEE全图证书分开。无 test-best-static oracle，无自动采用，无群体显著性结论。

## 8. 尚需补齐，且不能用旧原件顶替

1. B 若未完整成功，checkpoint导出拒绝；若B最终选择incumbent，也必须照原结果冻结。
2. 七个视频各一个真实窗口producer，完整源/normal/media时钟/观察mask/commitment，及同一encoder锁的28个实际F32输出。旧 seven-row metadata 不包含这些内容。
3. 新 generation normal 与完整 source/env/输出归档外壳；独立 N7 只读正常准入；它们只能使用本片新矩阵，不能借旧N2 seal声明七行成功。
4. 在全输出准入后，新的7＋28 operator运输和一次目标源读取/评分normal。新private descriptor ABI需由真正producer逐字绑定，不能猜旧相对路径或把历史标签曝光抹掉。

这四项在 `MISSING_GATES.json` 可逐项消费。可立即推进的是 B 成功后的只读导出及其新 publication；输入准备继续按身份规则进行源级实现，不看新目标、媒体或embedding筛样。
