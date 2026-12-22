# 最新 main 研究增量审计

日期：2026-12-21（America/New_York）。固定 commit：95db28a351a65fe6b274d38c3eac8ad2213c71f8。

## 核心结论

新增材料给出了更严格的正负证据：**局部目标接近最优，不能替代完整轨迹收益、风险与历史预测质量的通过。** 部分求解器、原字身份和HIA标量功能门已完成，Hepta候选的质量门仍有明确失败；“普遍替代BP”“多用户Cell自动形成更强foundation model”“真实可计价PoUW”尚未由这些材料证明。

本次为只读来源审计，训练、模型调用、Actor、DP、native重跑均为0。下述实验成绩来自既有事件，并非本次重新运行。未修改生产代码、候选、样本或原失败状态；研究报告与证据由独立发布步骤提交。

## 1. 覆盖范围

比较旧 research tree 941f00d5e58ab70c03efd035d01fecb62c368498（main 6007681c4e37a4d99ea03890a670628737e0cb5f）与新 tree 91beba4372864251da0357d227fe9228c457beb3。递归清单均未截断：14→1407项；非tree文件8→1241；**新增1233、修改0、删除0**。49个一级研究目录中48个新增。

全部新增路径完成枚举；52个README全文阅读，另深读10份方法/独立审阅/数学结论文稿。保留152个Markdown/TXT条目（134独特Git blob）及13个关键RESULT/QUALITY JSON，交叉核读结果、计数、身份与限制字段。没有逐行审计1233文件，没有重新求解全部Fraction表，也没有完整取回每个Library大包和模型。SOURCE_INDEX.json提供固定URL、Git blob、字节、SHA256与阅读层级；RESEARCH_DELTA.json保留全差分。

初次main gh抓取因GitHub网络I/O timeout而exit1，非进程超时、非取消；其原始status/stderr保存。随后通过GitHub插件读取固定commit并核Git blob身份，无科学重跑。

下文所有“源路径”均相对该commit的research/；其完整固定URL在SOURCE_INDEX。

## 2. 四头196：求解完成，7个策略全部拒绝

源：wsp_ownc_head196_comparison_20261221_0b80/README.zh.md 与 evidence/{QUALITY_COMPACT,APPLIED_RESULT,EVENT_RESULT}.json。

305个已曝光世界、134211状态；冻结E6解析核心和第一层，只改末层196个F64参数。直接解和PGD使用同一存储Gram、目标、初值和球预算。PGD是缓存末层问题，不是全网络BP。

| 候选 | learned均根差（相对E6） | learned负根 / CVaR坏根 | independent均根差 | independent负根 / CVaR坏根 |
|---|---:|---:|---:|---:|
| direct_q147 | −0.05181666 | 165 / 208 | −0.04545734 | 164 / 208 |
| direct_belief49 | +0.00682227 | 31 / 21 | +0.00941307 | 27 / 21 |
| direct_joint196 | −0.04396126 | 166 / 210 | −0.03477167 | 161 / 209 |

原专包已比较全部2135候选动作文件，joint196、PGD500、PGD2000在全部305世界动作相同。joint开发teacher loss从0.041389降至0.021229，两组64也下降；完整策略收益却变差。learned平均调用较E6多0.91379次、平均任务fee为0.173144。该关联不能直接当全部失败的因果解释；任务fee也不是机器计算的真实定价。belief49平均为正仍有负根/负状态/风险退化，因此7臂均未通过冻结门。

源：wsp_head196_actual_exact_qp_20261221_0b80/{README.zh.md,DISPLAY_SUMMARY.json}。

序列化后的实际joint196差值，存储dyadic二次型次优上界约5.149e−15；PGD2000约6.553e−19，实际存储目标还略低约5.148e−15。这个核验不是所有原始行目标、整个非线性网络或NDU的全局最优。旧综合报告和检查器的PENDING是历史状态，后来真实QP与305比较已经完成；当前准确状态是“优化器问题通过，质量全部拒绝”。

v2应用在inode用尽后失败，v3复用301完整世界、只补4世界；原失败下界与新成本分账。缺失v2终末CPU继续未知，不能补零。v3结果内采样CPU与post-fsync终末CPU口径不同，不能混作同一时间点。

## 3. 编辑有局部正例，仍没有Hepta普遍BP替代证据

源：hepta-wsp-weightcode-scan-20261221-0b80-r1/{README.md,evidence/official_result.json,analysis/WeightCode_SCAN_Method_Audit_20261221_ZH.md}。

官方SCAN程序重放成功：803975参数中改257个，新jump组合2563/2568，旧命令996/1000保持，子模型身份一致。这是已公开程序的固定重放，不是本轮重新发现编辑、不是Hepta迁移、也没有新增公平BP对照。20次forward/22396行求值是静态执行结构重建；无梯度、无LLM API重放不等于无数据、无前向或整体研究零成本。外部论文和上游结果在本审计中仅作为仓库作者已记录的来源，不冒称重新核验全部外文实验。

源：hepta-wsp-pocket-simplex-readout-20261221-0b80-r1/{README.zh.md,output/RESULT.json,saved_diagnosis_v1/README.zh.md}。

同49参数/42连续自由度、同训练32、同目标与先验的解析列块和投影梯度均接近最优，最终F32 grid逐字相同。训练13/32，已曝光480仅115/480，弱于先验193/480；Brier0.80017759弱于先验0.795143。8个class0概率为0、NLL无限。class0零行已在F64解中出现，不是量化制造。换同一目标求解器、延长本事件或放宽评价不能消除该已观察失败。

这些结果支持继续定位目标—任务一致性、可改参数族、访问分布、类别支持和允许构造信息；不证明所有编辑无效，也不支持直接承诺普遍训练加速。

## 4. 上界有明确作用域

源：hepta-wsp-pocket-{joint-w1-w3-upper-bounds,any-four-upper-bounds,budget-necessity}-20261221-0b80-r1/README.zh.md。

在声明的理想实数图及parent中心名义预算下，PRICE32必要正确数上界：固定原四行W1+W3为1/32，任意≤4行为7/32，全768行放松为18/32。未排除点不等于实际可达，更不保证同一共享权重同时实现；实际unmerged F32未来统一误差及原norm_report准入舍入与名义球差别仍未闭合。不能把具体族的排除扩大成整个模型不可修复。

固定241的X85别名审计（105400状态、92582独特X85）未见同X85类的动作/底线冲突；不能据此证明hidden48或未来表示充分。同epoch重放保留固定241原动作/价值，故该组LP失败不能继续全部归于producer差别。

## 5. HIA已证明局部功能，并未证明学习收益

| 既有事件 | native / VM总调用 | 已支持范围 |
|---|---:|---|
| F64 word与extent | 750 / 750 | 固定标量程序的功能和工件身份 |
| 实际196参数admission | 784 / 784 | 固定参数word及extent workload |
| 终端风险selector | 2516 / 2516 | 固定风险参数下终端阈值 |
| uniform affine支持修复 | 124 / 124 | 单网格分子u32→u64确定性变换 |

源：wsp_hia_{f64_primitives,actual196_admission,terminal_risk_selector}_20261221_0b80，以及hepta-wsp-uniform-affine-native-qualification-20261221-0b80-r1。所列QUALIFICATION/SAVED_AUDIT结果已交叉核读。

证明绑定确切Core/object/ELF及显式模型、求解器、caller/loader假设；同工件双臂未获得速度收益或质量提升。它们不是整个语言、Runtime或完整神经算子的正确性证明。实际196原完整axis binding与派生header原件仍未恢复。全搜索成本与真实价格有未知项，不能当零。

uniform affine给类别正概率下界，可使旧class0无限NLL有限；理想语义对所有输入保持排序与argmax，所以不能把115/480提高。这是推导，不是新512输入读出实测；后者仍未执行。PRICE排序不变也不自动保持依赖熵/矩的ACT。HIA可承担确定性算子、数值准入和可追踪执行，学习目标、专家路由和跨Cell收益需另证。

## 6. 轨迹、来源、风险和隔离

原局部WAIT门修复4状态但无根暴露；扩大177后出现12负根。root-aware LP开发集4正根，后来64世界2负根/0正根，两个BP对照0动作变化。完整Q表有均值收益，却仍有CVaR退化。整回合混合与同场景支付线性组合不同：在某根候选CVaR已变差时，以任意正概率混入完整候选不能过该根非退化门。合成DAG/终端规划检查通过，真实305风险策略仍未完成；原云UNKNOWN未由合成实验关闭。

源：wsp_root_exposure、wsp_root_aware_fresh64、wsp_interval_jointq_241、wsp_interval_jointq_confirm64、wsp_risk_control_planning、wsp_fixed_c_terminal_305_controller各20261221_0b80目录。

305、旧241/64和Pocket480均已曝光，不能调参后再叫fresh；hash排重不是统计独立性，Python open allowlist不是OS隔离。原AST重放word变化而动作不变，支持固定law下特定评价复用，不能宣称全部算术epoch等价。

Pocket552完成1104尾部但CPU边界与264/552内部NOOP门失败，有限动作保持不能覆盖失败。独立初始化探针看到cuda.is_initialized=false时配置查询后出现GPU设备FD，仅支持这一次调用序列；不能确定原事件具体失败子条件或授予一般CPU隔离资格。Pocket服务和订单记录是历史快照，本审计未读取最新账户状态。

源：hepta-wsp-fresh64-independent-review-20261221-0b80-r1、hepta-wsp-pocket552-parent-current-tail-20261221-0b80-r1、hepta-wsp-pocket-torch-initialization-probe-20261221-0b80-r1。

## 7. 原目标的实际剩余距离与可推进方向

新增目录未给出多用户真实Agent轨迹→允许信息摄取→持续学习→跨Cell组织→foundation model的完整成功链条。4324参数研究图、321M Pocket工件、市场执行分别有不同身份；任务fee和真实计算价格不同。数据/Cell数量增长提供机会，但未证明质量随规模单调上升。

实际2135份learned C regret（305×7）已经保存，含每状态occupancy/gap/contribution、terminal/continuation汇总与精确恒等式。进一步方法推进应优先从这些原件定位失败，无需重新Actor、拟合或采样。当前持久路径可用性和具体字段映射另以只读可用性附录列明，不把源码声明代替实际文件存在。

| 阻塞项 | 准确状态 |
|---|---|
| 196存储QP求解/序列化球 | 已有真实输入精确核验 |
| 196完整策略资格 | 7臂全拒；不是待跑或成功闭合 |
| Pocket小读出优化 | 两臂近最优，历史质量失败 |
| 局部编辑可行性 | SCAN公开单例成功，Hepta普遍迁移未证 |
| HIA局部功能 | 固定程序通过，整体学习/速度未证 |
| 新数据确认 | 原集合已曝光，独立确认仍缺 |
| NDU/PoUW | 真实价格、完整成本、风险与实际贡献资格缺失 |
| Cell→Circuit→foundation | 此增量没有端到端规模实证 |
| 失败/未知保持 | 552 FAILED、head196原v1/v2失败、旧云UNKNOWN保留 |

SOURCE_INDEX与DIRECTORY_COVERAGE给出48目录的完整文件/README覆盖。求解完成、形式边界通过、封存成功和有用性必须分别判断；“所有blocker全部闭合”与本次固定结果不相符。
