# 原目标剩余 blocker 的可验收定义

## 本轮固定快照：误差证明、训练入口迁移与真实执行

本表覆盖截至研究提交 2dfc657 的已接收事实；各 CI 状态取最近一次正常 API 观察。后文较早记录保留其原时点和固定源码范围。

| 范围 | 已完成或实际观察 | 尚待完成 |
| --- | --- | --- |
| 一般递归 NDU | 051a882 的 309 行 HJB、受控扩散、g_z 与伴随推导保留；3715dd2 新增 233 行 encoder/forward/driver/decoder 误差、统一策略 regret 与离散联合核 TV 界，独立数学复核通过 | 验证实际模型的统一误差常数、一般 g 求解器、STOP/reset 边界与神经参数优化残差 |
| NDU 生产数值 | 3c0a989 完整保全 584 成员 ZIP/70 针/153 项实际 JUnit 全过；ROOT2153 核；唯一 fmt 换行按精确前像应用 | 后处理源码未重测；这些测试不提供自然生成收益 |
| 缓存工程 | 856d7e2 接收实际 run50373299389 全319成员及313内部原件，236/236测试通过，ROOT2110核；fix 实际600秒超时，fmt未开始 | 67aef93 的同固定源码 fix→fmt 新门50395766805最近queued，原失败保留 |
| 账本当前性 | 4989800 四Rust修复已应用；整包门50387340004最近queued | 实际 test/fix/fmt及必要恢复用例 |
| 私有训练链 | 固定8c4bc46的新门50386516568最近in_progress，实际checkout与工具链步骤通过 | 正在进行的build/test/fix/fmt真实终态与原件；不能提前记测试通过 |
| 持久化训练记录 | e0f8ab9 Stage1、aeea160默认接入已发布；c2e51d2完整Agentd门50398509641最近queued | aeea固定源实际工程结果；恢复与部署迁移仍有独立边界 |
| 五个旧训练入口 | 73078e9 显式容量V2保留V1八次语义；3c00c8d迁移五入口为显式ID、只读恢复拒绝新fit、历史查询不重训；ROOT202/167静态核 | 新3c00固定源码完整工程门；长期续写、轮换、旧版本迁移与全部外部caller |
| 完整模型与首12前向 | 15模型资产1525810627 B已由正常作业核验；first12 V2实际12次四模态前向成功；完整30件与ZIP由ROOT281核，CPU111.485997秒/wall117.249504秒/RSS5148684288 B | 完整64-bank、自然输入推广及生成策略收益；12次前向不等于四模态大模型已训练 |
| 视频输入与第13段 | recovery10五块实际完成并ROOT406核；phase13实际61子段/16canonical成功、126308699 B；2dfc657保全完整205869 B回执/四正常页/32独立小原件，ROOT300核 | phase13另53件小原件未独立收；ROOT未重哈希媒体本体；16整视频publisher MD5尚待assembly |
| 明确失败与未知 | 原11后继实际五块失败；新recovery11 job1a28b3267c8-774e-66af为launch_unknown，同key正常reconcile只复用身份且未重发；12原四块失败，恢复源已准备；14原unknown已future-fence，新显式后继源0e59a97已审未运行；15实际failed/2，已读e224_p1为RemoteDisconnected | 11原未知状态仍未权威解决；12/14新实际执行；15完整回执与明确恢复；16–20尚未运行。未知成本保留null |
| 真实四模态训练 | P/assembler已加入13–20与14显式后继的typed检查；四科学源保留；admission/parent已按修复后的E更新身份 | 当前严格拒绝15失败；最终闭包、正常P/E、64-bank、原件准入和实际训练/在线比较仍开放 |
| HIA当前能力 | 另固定Hepta a4a871，分工全文读14件255182 B/4812行；实际整数、CFG回边、调用和直接native路径存在；当前原始CI日志已接收 | 原生浮点/张量/GPU及全模态训练尚未闭合；native两个worker超时、formal首次import前缺jsonschema；旧a2f95完整基线未知，未声称精确版本差分 |
| 资源与审计范围 | normal host_list仍列原7配置host；desktop两次固定10秒health实际timeout；旧Colab原runtime缺失与Kaggle401记录保留；全仓索引与分工全文ledger按固定源累计 | desktop真实连接恢复、已启动未知job核实、不可取回旧云原件；全仓每行覆盖与全部生产质量仍未宣称完成 |

## 2026-12-18 14:54 UTC 历史状态：实际拟合回执、模型环境与新证明

| 项目 | 本轮已完成 | 仍待验收 |
| --- | --- | --- |
| 真实学习计量 | 2bc2d45 controlled-fit；6c3bc48 在原 sample/cell 循环完成后逐项计数，同一调用记录 elapsed，普通失败保留原错误和完成前缀 | stage2 四项新测试尚未执行；Agentd真实消费者、credit及版本化内存口径继续接线 |
| 实际Rust数值 | 2bc2d45 actual owner point observer 与5f3b4b3独立接收器已发布 | numeric run50314502248在14:48仍queued，尚无真实六行位字/区间接收；该门不覆盖后来的stage2 |
| 模型入口 | 5f3b4b3完整保存desktop job 1a2898bd2b4-774e-596a预检：exit0，stdout24,094B、stderr0 | 新独立CPU环境已启动 job 1a289a5275b-774e-5a36，尚未完成；15完整模型资产与12真实forward待执行；此预检不是模型资格 |
| Encoder理论 | 新证明给失配概率与良路径收益偏差的锐合并界，以及信息缺口/共享参数缺口/评价误差/优化残差的分账；207行全文与独审均完成 | 自然任务对应常数未知，不由同维或cosine填零 |
| HIA | 最新Hepta a2f95f5与Runtime e6156de五合同全文审；区分编译baseline等价与有意改变输出的学习接受条件 | 主干源不代表部署升级；没有新增tensor/梯度/GPU执行 |
| 缓存 | 原workspace两crate gate已单次提交 | run50304023397在14:48同样queued，无新增工程通过结果 |

完整模型预检发现CPU-only Torch 2.14.1/torchvision0.29.2；transformers、tokenizers、safetensors、av及huggingface-hub尚缺。约64.4GB可用盘、43.8GiB可用主存是当时观察，不是资源预留。GPU存在和忙闲metadata没有被当作GPU计算资格。新的正常desktop业务使用独立目录与环境，旧Colab缺模型输入能力及Kaggle401仍分别记账。

## 2026-12-18 13:54 UTC 历史状态：新增证据与仍开放项

以下状态以实际源、执行和接收原件为准；12:54版本保存在Git提交1a644f2，旧失败与unknown继续保留。

| 项目 | 本轮已取得 | 仍开放 |
| --- | --- | --- |
| B0 根目标/信息状态 | 固定根η与随机折扣7/7精确检查；88e968f双滤波/DPP6组、134策略、16,402完整路径 | 自然状态充分性、全模态收益、共享神经参数全局最优 |
| B1 真实learner | 窄Decision/Outcome owner→fit→artifact链已实码审；正推进controlled owner-fit与CellUpdatePort绑定 | 完成真实步骤/时间/内存同口径计量、owner/frontier/mask/generation绑定和生产消费者 |
| B2 联合Rust | 890ffef保存run50287439796全部59测试通过与完整332成员原件；4个实际fix/fmt后源已应用 | 实际Rust point绑定严格区间、自然总体误差及critic完整消费者；后处理源没有额外重测 |
| B3 训练更新 | 840c44f正常Colab四媒体两参数训练：262,144路径，3接受1hold，Z=55/128达到固定参数类最优；反馈扣fee后的正改善下界67/1856 | 固定PRNG不建立条件IID；有限codec机制不等于自然语义大模型；更大历史反馈类最优25/64未达到 |
| B4 真实输入链 | main009f12源全文新审；真实四媒体tiny输入/输出与接收已完成；固定预训练模型15资产metadata和worker候选已冻结 | 正式Colab完整模型输入能力、全权重原bytes、环境lock、实际encoder与固定decoder适配 |
| B5 HIA窄核 | 6cf6c13保存22例四臂/实际ELF/5SMT/完整成本；最终tiny策略可解析组合为33/128+22/128 | external成本null、净收益false、旧管理read unknown；无通用浮点tensor/GPU覆盖 |
| B6 云原件 | 新tiny一次正常execute/collect成功，完整science ZIP274,385B、独立reader通过、release确认 | 旧reproduction与更早运行各19件科学文件仍缺，新的小文件成功不补写旧任务 |
| 缓存接线 | 6da03ec唯一触发原workspace两crate run50304023397，固定f6c3430源，13:52仍queued | 实际test/fix/fmt结果；旧V3调用全迁移、owner当前使用与跨重启语义 |

当前main普通观察仍009f202；7c2c37a是历史PR base。12个新全文来源见[逐件账](main009f_encoder_pipeline_audit/SOURCE_READ_LEDGER.json)，不将树盘点写成全仓逐行审计。
Kaggle qiqian正常refresh的401原件保留；另两账户仅定位HTTP_ERROR。普通Colab的tiny首跑已成功，但未因此改变完整模型输入合同。

## 来源与审计范围

基准为研究稿commit `e30a41aefd6e218f1d8da811ca8b7e79dbafbdf8` [R]、fixed-main审计与阅读账本[A][L]；另接本轮已完成的TT原件交付[T]及root实际回收的policy90结果[P]，并补记已发布的Natural36独立数组复算[N]。
本稿只整理关闭条件，没有新增科学运行。原149行稿在403期间以消息交付；当前版补记后续已发表原件，不改写旧失败或unknown。本稿未重复执行NPZ复算。
旧审计固定main `8e49e8b6d8ce994d898e19e336b2aa9c6884374c`：12,592路径盘点、239 Cargo manifest、190 workspace member；语义范围仍为55全文（35代码/20文档）、4部分阅读，独立5源去重后另增2源。[A][L]
盘点不等于逐行证明；未读文件、宏/cfg、外部插件与新分支继续按其实际覆盖记账。下文接线缺口限定已审来源，不作全仓绝对不存在的推断。

ROOT后续已审main 1c9bba2的4路径增量及研究分支764dce2固定网格cursor三件来源，见[LATEST_MAIN_AND_CONCURRENT_REVIEW_ZH.md](LATEST_MAIN_AND_CONCURRENT_REVIEW_ZH.md)。一般NDU误差界与独审已在4800151发布；生产常数待实证，cursor源码冻结不等于已执行通过。

原 07:47 资源、三锚恢复与未知请求见[历史原件](resource_recheck_20261218_0747/)。当前更新：共享前缀独立 V2 的完整原件与独立 reader 已在 afff73a/2038c6c 闭合；旧未知请求未被改写。格式修复后的 run50254848491 已实际成功调用 just fmt，原失败仍保留。该段首次发布时e873工程门仅queued；其后实际55测试54通过、旧loaded harness1失败，12新增joint/entropic均通过。新修正源的独立run50287439796现已实际59/59通过，详情以上方最新表与890ffef完整原件为准。

总体数学与 count/N 实现已继续推进：456c9b0 正倾斜证明、b451a9a 有限 Python 实际检查、14ef7d2 joint Rust、e8732f2 entropic Rust、08b8ffd 总体误差证明与固定算术原件。它们不自动关闭自然采样、生产所有权或真实策略收益。main 固定009f202的净差分3文件543新增行已核，本轮7全文/1局部来源范围见[owner设计与原账](owner_terminal_joint_design/OWNER_JOINT_TERMINAL_DESIGN_ZH.md)，不自动扩大旧计数或后续main覆盖。

## 已关闭的有限门

| 项目 | 实际证据 | 仍有的范围限制 |
|---|---|---|
| TT完整有限一致性 | run50228551485/attempt1：2304 native、2304 fresh VM；原参数/u64/host tuple及全部VM report SHA一致 | 固定1152状态×两赔率，不是全输入backend证明 |
| TT原资源门 | CPU3.794407 s、runner wall4.142101 s，原20/21 CPU、60wall、256MiB及group_absent=true | 没有扩大预算，也不是通用加速基准 |
| TT完整ZIP与原件对应 | artifact17198943305；1,386,552 B；Git160c20d81c41437493df76db1749ad5d604d0190；170成员/CRC、日志5原件全部闭合 | 旧2069条前缀的SIGXCPU失败原样保留 |
| policy90固定机制 | root回收verification6c7efe756fdb621f9fc1d8dd85352e92331e97b3：1152状态四组bit equality、maxabs0；额外4态修复门通过 | 源码映射/这些返回权重机制通过；非训练、新自然收益、全状态改进或全局最优；本稿未追加核验格式原件 |
| Natural36原件及独立指标复算 | 原11件/NPZ校验通过；1264项比较，最大绝对差9.992007221626409e-16；并行发布e9c25fed81c562b20283d3cc1295d4d5da8088f3。[N] | 无模型/RNG调用；旧任务历史状态仍unknown |

e30a原件表中的prepared完整ZIP缺口已由[T]关闭；不应再为这一门重跑原2304工作量。
JointAtom、g_y/g_z有限参考、85类四态障碍及90参数实数修复保留各自证明域；v5总体比率仍跨1、accepted=false。[R]
policy90结果在本稿中明确归因root的实际回收；本稿作者未重新执行或将旧55文件语义范围扩大为新全仓审计。

新增已关闭的有限事项：

| 项目 | 实际证据 | 尚未覆盖 |
| --- | --- | --- |
| 固定网格共享前缀 | V2 12 端点、600 trace、36 checkpoint；独立 reader 865 NPY header、全 trace/状态核对，2038c6c | 新自然质量、online NDU、进程崩溃恢复 |
| 正单调有限 Python 求值 | b451a9a：6 组/18 成功/43 预期拒绝，完整实际原件 | 一般连续 NDU、总体法则与生产 Rust |
| 经验到总体的条件推导 | 08b8ffd：冻结 payoff、统一类、W1 界与容量内自适应反例，固定算术检查 exit 0 | 自然 IID、全域 range/support、严格 F64 包络 |
| 受限经验CE严格数值包络 | 149c6ad冻结证明与源码，314f189首次实际8成功/4内含有向参照/26拒绝，精确区间及资源原件完整 | 实际Rust point与owner/target绑定、tilted_weights误差、总体范围及自然收益 |
| 当前HIA工具合同与三操作核 | ed62b7b合同及新dyadic终值核的actual22例／五项独立SafeCore义务；原object/ELF/SMT/完整cost已核 | 仅该整数acyclic核；原管理read unknown、外部成本及浮点/tensor/GPU仍缺，非所有HIA全审 |
| 早期格式门 | 88f2a69：run50254848491 实际 just fmt 与完整成功 ZIP | e873 新 Rust crate 的编译/测试 |

## B0：固定共同目标与“全局最优”的证明域

现状：控制形式、encoder充分性、双层导数和联合改进已有条件论证；一般driver、真实可达域和全参数全局最优尚未合成一项实际验收。[R]

- 固定任务分布、外部评价profile、初始条件/噪声、信息状态、动作、预算和terminal kernel；声明联合root效用的聚合方式，不能混用平均conditional CE。

- 分开实际共同执行的多输出资源向量与随机选择动作概率；质量、共享噪声、阶段费用及终端完成须进入同一联合law。

- 明确一般递归driver或固定η的entropic子类，验证所用定理的良定性、单调性/可积性及数值适用域；模型更新前后使用同一评价目标。

- 如声明ε最优，事前固定状态/策略/参数类和ε，把状态近似、joint-law/critic、离散化/尾部、F64、求解和优化残差按正确单位接入一个可核界。

- 经验改进、共享权重驻点、有限格点或局部KKT按实际层次验收；它们不能关闭一般非凸全参数全局最优的声明。

关闭证据：可执行共同合同、假设/域、对应证明或可核误差界，以及训练与推理实现对该合同的身份绑定。

## B1：生产learner与CellUpdatePort接线

最新8c4bc46已加入专用Terminal-table V2私有候选、真实freeze和ACK恢复；源审完成，工程执行待验收。条件均值监督不等于NDU advantage，一般CellUpdatePort及耐久累计成本仍开放。

现状：[生产接线增量审阅](PRODUCTION_WIRING_SOURCE_REVIEW_ZH.md)已全文核19个源码（5旧全文复核、2旧局部补全、12新增全文），另5个局部。已有Q32动态owner证据→独立评价→参数proposal，以及从真实Decision/Outcome派生的窄terminal训练、发布、加载、预测生产链。通用CellUpdatePortV1显式实现仍仅见测试，Q24 IndependentModulatorV1缺安全首构造入口；这些缺口不能泛化成全部生产learner/modulator不存在。静态存在不冒称本轮运行成功。

- 为明确profile接通非测试learner adapter，绑定真实数据/目标、trainable mask、预算、候选参数及source frontier/generation/dataset版本。

- 在真实owner路径完成观测→拟合/更新→propose_cell_update→候选资格→载入→后续请求；保留参数前后差异并核更新仅落在准许mask。

- 如采用三因子plasticity，由owner验证独立observation receipt后安全构造/传递modulator；不能公开私有字段或把预测当独立事实来跳过该条件。

- 集成验收覆盖陈旧版本、错误dataset/evidence、参数/预算越界、no-change及失败回滚；冷启动/恢复后实际载入同一候选，费用不漏记或重记。

关闭证据：普通构建与调用入口、真实集成测试、训练/选择原件、权重身份和owner载入/恢复/回滚回执；独立fit脚本或接口定义不足以单独关闭此门。

## B2：joint NDU critic与递归备份

现状：旧 WorldModelSampleV1 的配对输入仍被旧预测归约为 mean outcome 和 next-state 边际。新 14ef7d2 JointWorldModelV1 已保留不可变联合原子、完整来源与整数 count/N；e8732f2 的固定风险 entropic backup 从该模型内部查询，并要求冻结 continuation 覆盖全部预测后继。旧接口保留。e873首跑的12个新增joint/entropic测试通过、旧loaded harness失败原件保留。bc45090修复该harness并加入owner联合终端源；独立Actions run50287439796现已真实59/59通过，其中4个owner测试逐件匹配JUnit与stderr。实际fix/fmt后4个文件已应用，但测试源仍明确为bc45090。Mac两次仍保留未进入测试的历史。

新增 [总体误差证明](population_joint_entropic/POPULATION_JOINT_ENTROPIC_ZH.md)说明：连续总体的 raw empirical TV=1；数据选择出的 target 即使完整、不可变并有 digest，也不能套单固定函数 IID 界。可用路线是先冻结完整 payoff 后独立校准，或事前统一函数类/共同几何 W1 事件。[受限严格数值包络](empirical_entropic_interval/ACTUAL_RESULT_ZH.md)已完成证明、独审和首次实际检查；它绑定所给精确count/Q32/F64输入；52a8584又完整绑定六组真实owner日志与实际point并完成严格接收。这一有限来源门已闭合，生产普遍数值误差字段仍None，tilted weights及自然总体继续开放。实际 owner 取样、总体支持/范围、完整 continuation、critic 残差和真正的部署消费者依旧开放，不能由源 API 替代。见[生产审阅](PRODUCTION_WIRING_SOURCE_REVIEW_ZH.md)。

- 保留旧V1用途，增加同一state/action下的joint predictor/backup，明确outcome、next-state、创新、时钟/持有时长、reset和费用的联合配对、权重、terminal、精度、来源和模型/critic版本；实际scheme不需要某字段时给出条件化简依据。

- 从真实经验或已声明模型构造训练目标，提供可消费的continuation与不确定性；caller-supplied target或source digest本身不等于已学习的joint critic。

- 在真实producer→dataset→learner→backup链验证同边际不同配对产生不同值；核终止、缺失支持、失配版本、拒绝路径及Q32/F64舍入。

- 一般driver实现g_y/g_z链和伴随；联合更新encoder/generator/decoder时保留dq、dp、dr、dG及所需hypergradient，不能沿旧law的Q自动验收新模型。

- 给声明可达域的heldout校准/残差或可用误差界；冻结外部评价，实际critic、反事实查询及评分分别计入训练/推理费用。

关闭证据：联合接口、实际critic checkpoint、原配对数据/预测/target、独立备份与导数核对、终端/版本/误差合同及真正的控制消费者。

## B3：自然任务中的在线控制与收益

现状：Natural36是8图、36预设计划的特征重构；1/7/25各自完成[0,1]，共享初噪声而不共享中间cursor。已有FieldSession/rollout，缺自然请求、因果特征及完整费用接线。[F]

原 764dce2 固定 25 步 cursor 的首请求仍保留 unknown 历史。正式未来启动 fence 后，独立 V2 已实际完成 12 端点、600 trace、36 checkpoint，完整 ZIP 在 afff73a；2038c6c 又从原 bytes 独立复核所有端点/trace/checkpoint。该同进程分段恢复门已关闭，无需重跑；在线控制器、因果特征、完整费用和自然 NDU 收益仍按下列条件验收。

- 复用同一固定网格和已付费FieldSession，接合法FINISH/CONTINUE；遵守B=1与统计量形状约束，适配后重新绑定tensor身份。

- 冻结Observation→features并核callback/closure信息来源；只能使用当时可获得且计费的信息，不能免费使用未来field、target或离线bank。

- 现FINISH以当前已付费field作至u=1的Euler大步并反标准化；实际媒体decoder、评分及费用另接，不能解释成免费执行剩余细网格。

- 运行前固定独立任务/split、训练与选择预算、主指标、最低有效增益δ、置信/多比较规则、初噪声耦合和失败处理；旧heldout上设计的χ不构成fresh泛化。

- 在同模型、可行域及费用下比较固定预算、随机合法、风险中性与NDU；目标已可访问时保留identity-copy。caption等缺模态任务先通过资产与条件适配门。

- 保留全部seed、负结果和失败；报告encoder、features/policy、CFG、finish、decoder、scorer、离线bank及训练的真实成本，分列质量、一致性、失败率和root目标。

收益门须满足预声明效应与不确定性条件；只接线、一次正样本、四态机制通过或区间变窄，只关闭各自局部门。

## B4：真实四模态encoder→Hepta forward→decoder

现状：EmbeddingGemma2固定revision的API/config/模型卡已取得；元数据不能证明完整权重、四模态实际数值执行或固定生成器的条件兼容。[R]

- 逐资产核固定revision、完整bytes/LFS SHA、依赖、tokenizer/pooling、音频采样、视频帧时序、图像/文字预处理、允许dtype和长度，实际运行四类输入并记录资源。

- 接通context、初始latent/噪声和后续Hepta Cell/neuron更新，保存可追溯forward；同维embedding或feature拼接不构成生成闭环。

- 固定decoder的条件适配须有独立任务证据与适用域；同为768维、相同cosine或八图岭回归不能证明生成条件law相同。

- 每种输出实际生成文字、音频波形、图像像素、视频帧/时间信息；固定必需模态mask、完成条件和terminal decoder/费用，未完成latent不能计作已交付媒体。

- 事前覆盖支持矩阵中的各输入/输出与多输入、多输出组合，测试缺模态、长度/格式和失败处理；未覆盖组合明确未支持。

关闭证据：真实资产/权重、预处理/适配/encoder/Hepta forward/decoder调用与checkpoint、可查看或播放的媒体、同版本终端质量和完整费用；特征垂直切片仍按切片范围报告。

## B5：HIA张量、梯度与GPU能力

当前[HIA合同审计](hia_current_contract_20261218/HIA_NDU_CAPABILITY_AUDIT_ZH.md)已完整读取并核hash；当前tool直出profile为Linux x86-64，50项整数/布尔/字节操作，不包含F32/F64、tensor或GPU。Core文档v8跨目标表述冲突已记录，不能据单段关闭跨目标门。

本项针对神经模型HIA原生/目标设备部署的声明；明确标注的HIA控制核＋外部张量后端可先推进研究，不据此把外部执行改名为HIA原生。[R]

- 对实际模型路径列所需tensor布局、dtype/cast、reduction、attention、状态/缓存、梯度/伴随和目标设备覆盖矩阵。

- 给出对应lowering、ABI、内存/异步状态及数值合同；在真实GPU/NPU运行固定前向与所需反向，保存编译产物、设备/依赖、输入权重和资源回执。

- 与固定可信参考比较实际输出/loss/梯度，采用事前输入域与误差规则；影响控制目标的误差接入B0/B2，不将整数VM一致性外推至神经张量。

- 所有外部Python/PyTorch/host fallback明确列出；仅当声明范围的整条路径具备相应证据，才关闭该范围的原生部署门。

关闭证据：覆盖表、原生产物/实际设备回执、数值与资源报告、checkpoint载入/恢复；无需重跑已闭合2304整数控制核。

## B6：旧Colab19原件与NPZ历史状态

原execute的5,418 B现已按原SHA完整恢复，execute/manifest/terminal三锚齐全；fresh inspect的8,934 B与21项原manifest一致。原CAS完整限定遍历只见2个日志，19数据尚未恢复，outputs/release也未取得。三锚恢复只关闭身份来源缺口，不能代替ZIP/member/训练/heldout验收。

正式fence旧collector未来启动后，正常collection-only v3明确failed/exit2，返回COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS；日志完整，空间预检通过。当前正常provider路径不再可取旧数据。独立复现可提供新的方法验收证据，但不得替代旧原件身份或改变其历史账本。

- Colab19件按原manifest恢复原bytes、size/SHA/Git身份、job/attempt与日志来源，核总量和完整映射；新同名文件或后续重跑不能补写为旧原件。

- 原NPZ任务当前目录不存在，只说明当前读取失败，历史执行/业务结果仍unknown；以原job身份查status/stdout/stderr/产物，没有证据就保留unknown。

- 新的Natural36独立数组复算已完成并发布，原11件与NPZ检查均通过；该验收来自新身份的只读复算，不是对旧unknown任务的补写。[N]

- 新复算的1264项比较最大绝对差为9.992007221626409e-16，未调用模型或RNG；该指标复算门已关闭，不需再次做同一复算。自然控制收益和新训练结论仍按B3验收。[N]

原件恢复、当前指标可重复性和历史任务状态分别记账：Natural36新原件/指标复算门已关闭；旧Colab19及原unknown job的历史证据按原状态保留。旧job未知不阻断新复算验收。

新业务 request ndu-generator-step-projection-20261218-reproduction-v1 是独立reproduction。唯一原execute后曾RECONCILIATION_REQUIRED；之后普通inspect-v5已看到REMOTE_TERMINAL/compute_succeeded，449B原stdout自报scientific_complete。collect-v2实际失败COLAB_FIXED_CLOUD_RUNTIME_NO_LONGER_EXISTS；原CAS只有两个日志，19新科学文件仍未回收，接收端未完成数值验收。原inspect-v4等unknown与future-launch fence历史保留。649e466包含当前安装调用链、原runner身份与CAS，不能从源码推定runtime消失的责任方或时间。原件身份、执行终态、自报与实际科学接受分别记账。

## 推进与最终关闭规则

优先形成B0共同合同并推进B1/B2/B3完整垂直链；B4资产/适配、B5算子和B6恢复可并行准备，实际运行遵循已准入资源所有权。
计算优先正常heptaruntime的Colab/Kaggle，记录实际ready/分配/job和限制，按已授权可用后端继续；历史认证/HTTP阻断不是科学失败，也不由文档或源码自动消失。[R]
每项关闭同时需要固定源/输入/模型/目标、事前验收、实际完整原件、独立核对与剩余适用域；源审、计划、文件存在和实际通过分账。
policy90 对应早期格式门已按 88f2a69 原件登记真实成功；新 Rust 工程门和自然科学门独立。此前 GitHub 写入 403 是历史运输阻断，后续发布已恢复，不能继续据此称全部原件未推送。
全局训练/推理和生产目标仍取决于B0–B4联合闭环；HIA原生声明再加B5，剩余历史原件恢复按B6。累计时长、总百分比或单个局部门都不能替代这些证据。

## 固定来源

[R]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e30a41aefd6e218f1d8da811ca8b7e79dbafbdf8/experiments/multimodal_output_portfolio/control/continuation_20261217/NDU_MULTIMODAL_RESEARCH_DECISIONS_ZH.md
[A]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e30a41aefd6e218f1d8da811ca8b7e79dbafbdf8/experiments/multimodal_output_portfolio/control/continuation_20261217/workspace_module_inventory_8e49/WORKSPACE_MODULE_AND_TRAINING_AUDIT_ZH.md
[L]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e30a41aefd6e218f1d8da811ca8b7e79dbafbdf8/experiments/multimodal_output_portfolio/control/continuation_20261217/workspace_module_inventory_8e49/source_reading_ledger.json
[F]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/e30a41aefd6e218f1d8da811ca8b7e79dbafbdf8/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features/NATURAL36_WORDING_AND_CONTROLLER_GAP_ZH.md
[T]: https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/50228551485
[P]: https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/6c7efe756fdb621f9fc1d8dd85352e92331e97b3
[N]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e9c25fed81c562b20283d3cc1295d4d5da8088f3

固定源blob：研究稿9dabaa6a09919ee04137aff8252fe66156d6504b；模块审计cb5228f1be2eda7cf6c09c4a232b6b6a72804e19；账本6b7fcd3f0d6f7e26285beaa49066e49817b34a7e；自然接口9ece25bde147e20dec8684241997fd76715c35cd。
[T]完整DELIVERY=0827b8a0a02efa2d9ce25212c19f9ac309fc7331，独审7a3fb1cb37313bd7452317682af7ef4959b5e5cd。
[P]policy90源码静审6854f2edccbfdabd97aabb98cd9136f5f198f4df；实际verification6c7efe756fdb621f9fc1d8dd85352e92331e97b3由root回收并报告，本稿不冒称再次运行或独立重算。
