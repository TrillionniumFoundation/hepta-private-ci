# Hepta Weight-Space Programming：本轮主要结论

本轮从2026-12-25纽约时间08:36:47的首次实际Pocket4读取接续推进，已经超过20小时。工作包括真实checkpoint检查、解析推导、官方方法复现、匹配直接编辑/Adam对照、HIA机器码执行、恢复验证与新世界留出。完整原始过程、失败、成本和适用条件见[主研究报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/Hepta_WSP_Research_20261225_ZH.md)。

## 1. 核心结论

**Hepta的解析结构可以支撑有用的权重空间编程；本轮尚未取得可采用到生产HeptaTrader的质量改善。** 已打通数学约束、真实候选参数、完整Actor动作与独立收益分布之间的对应关系。直接求解在同一封存F64编译二次拟合目标上优于有限步Adam，并已实现相应HIA数值核。新三偏置候选在TRAIN与本次留出的经验分布中降低了风险和调用成本，但平均收益下降，预定总体联合质量门未通过，保持原生产模型。

三个对象分别是Pocket4约3.219亿参数的Laya实际候选、Hepta Neuron的4,332参数E6控制模型、新增159参数读出实验。它们不是同一个checkpoint。E6研究中的Call/Put、belief、reset不能仅凭名称映射成Laya的ACT分类器，ACT/ESCALATE也不是已验证的买卖指令。

## 2. 实际checkpoint与Pocket4

| 对象 | 实测身份 |
| --- | --- |
| Laya基座 | 643,835,514 B；170个tensor；321,908,995参数及3个温度buffer标量 |
| 完整基座SHA256 | 9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204 |
| 当前adapter | 9,988 B；6个F32张量；2,379个因子参数 |
| 完整adapter SHA256 | 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0 |

本轮完整顺序数值扫描的321,908,998个标量全部有限，NaN/Inf均0。候选训练窗口截止11月4日、验证截止11月5日。2026-12-26纽约04:39的最后现场读取仍为RUNNING=0、ADMITTED=0、COMPLETED=114、FAILED=2；当前行情段QUOTE=0、37次连接失败，prediction worker=0。候选登记指纹与前次相同，这次没有重新扫描643MB基座。三个状态文件和服务观察分别绑定原始时间与版本，不称为跨文件原子快照。[最终现场记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/pocket4_status/fresh_read_v7/REPORT.zh.md)

已定位execution在E5 restart catch-up检查处以exit6拒绝启动；缺少绑定原订单的合格执行/取消终态。单独一条同数值order_id的PreSubmitted不能替代完整账户、请求与订单身份。模型编辑不会补出缺失行情和订单终态；本轮未改broker授权、服务、生产checkpoint或交易状态。

## 3. 为什么增加训练轮数不能解决全部问题

ACT原64维可写切片在保持32条PRICE输入上的ACT理想响应后，仅剩4个独立ACT响应方向；不限制修改幅度也无法共同实现全部40条目标，已有精确非负乘子的矛盾并经独立原坐标核对。保护对象是PRICE输入上的ACT分支响应，不是价格预测损失。

扩至完整256维后，72行隐藏矩阵精确满行秩，40个ACT响应可独立控制；但可表达不等于原预算内可达。固定原反对称B，即使撤去PRICE保护，修复原错误raw分类的逐行必要相对层预算仍约45.9%，冻结温度下ideal-v2目标约27.7%至32.9%，均远高于原0.5%。这是原F32字转有理数后的理想层预算必要界，不是已执行候选，不自动覆盖所有机器算序。[完整256维预算推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/act_full256_unprotected_bound/RESULTS.zh.md)

冻结温度T=2688.9150390625表示只用训练数据选择、随后在推理使用。原40条ACT中20条raw正确；固定5/6阈值下全部升级处理，不能用推荐成本下降宣称权重学会了分类。`[p]`导出应为`[p,1-p]`的接口修复已提交[HeptaTrader](https://github.com/TrillionniumFoundation/heptatrader/commit/d12a9602d64ca9297283a71e0a8a4d88faeddc6f)，未自动安装到Pocket4。

## 4. E6／159研究合同中六个模块的定位

| 模块 | 已确认的事实 | 具体编辑方向与边界 |
| --- | --- | --- |
| 状态表示 | E6输入含完整posterior和bank；旧trunk未消费累计费用；条件满秩不证明85→48全局可逆 | 将费用、剩余期限、风险shift/scale纳入明确状态，用干预定位首个有害分叉 |
| First-Passage / Reset | endpoint、首次到达、传感器REPAIR、物理reset、GRU gate属于不同合同 | 绑定生存概率、reset后续行价值和实际调用边；尚无实际物理reset数值错误的证据 |
| Call / Put | 相关研究wrapper的固定二元终端合同反对称，尾部风险需要共同扣减 | 统一终端与continuation的η和风险偏移；zero159的decoder已不同于原E6，不能直接称为金融期权动态 |
| Belief | 即时标量概率不足以决定未来信息价值，但完整belief已在输入 | 保护完整belief，定位读出与价值约束，避免误诊为整个系统只保留标量 |
| Continuation Q | 旧合同存在不可编辑的固定动作比较；统一η后单READ偏置可实现固定八行目标 | 先查可实现性与预算，再最小扰动/最大间隔编辑；八行成功不代表泛化 |
| NDU控制 | 固定来源、信息和预算可界定整个允许策略类；固定secondary问题相对其自身根SUBMIT_0的最优额外增益为0 | 这不排除相对E6的改善；用原目标和预算筛候选，新增观测、状态或动力学需独立评价 |

逐项来源与实际Laya接口缺口见[六模块接口表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/research_contract/SIX_MODULE_INTERFACE_BOUNDARY.zh.md)。

## 5. 真实三偏置候选

固定完整E6 Actor，仅共同改变前三个输出bias，第四个belief输出保持原字。硬argmax策略沿参数族分段恒定，可以枚举动作改变事件并精确比较各区间。128个TRAIN世界共887个区间，在预定R=1下885个可行，选择第160区间。

完整Actor完成父/子各1,386次前向，共2,772次，输出与参考逐字一致，动作与事件表逐项一致。另以保存的实际Actor动作独立重算128个根分布，每个联合(loss,calls) PMF和混合指标严格相等；1,386条动作中160条改变。

本轮固定评价为J=E[Y]−0.25 CVaR95(L)−0.01 E[C]。这是明确的有限控制合同，不自动等于完整递归NDU理论或真实交易效用。

| TRAIN指标 | 原E6 | 三偏置候选 |
| --- | ---: | ---: |
| Mean | 0.236330906641 | 0.221420147969 |
| CVaR95损失 | 1.218612446888 | 1.197649288072 |
| Calls | 6.444548677523 | 5.308807899473 |
| J | −0.132767691856 | −0.131080253044 |

J增益约0.00168744，来自风险和调用减少抵消mean下降；共享bias族仅实现原抽象状态策略TRAIN增益的约2.67%。抽象状态策略不能未经可实现性分析就当成可写网络权重。[可实现性与最小修改推导](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/SHARED_HEAD_REALIZABILITY.zh.md)

事后TRAIN诊断发现一个微小分量不退化区间，J增益约0.00007465。它是次要诊断，没有替换已冻结候选，也没有利用留出结果重新选择。[次要诊断原结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/e6_shared_bias_train_pareto_diagnostic_v1/RESULTS.zh.md)

## 6. 新留出实际完成，质量未确认

候选冻结后，一次新熵生成1,024对IID/OOD世界，共2,048世界、8,192个完整条件PMF和25,384次完整Actor前向。科学CPU33.3417秒、wall131.9134秒；101项源/输入前后相同，0训练、0旧TRAIN/TEST观察读取、0checkpoint写入。统计结论为INCONCLUSIVE。[全部结果及独立算术核验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/e6_fresh_holdout_prepare_v1/actual_public_v1/RESULTS.zh.md)

下表为候选减原E6；mean/J越大越好，风险/calls越小越好。小数是保存的精确数值区间的便读投影，不是总体置信区间。

| 样本 | 评价核 | Δmean | ΔCVaR95 | Δcalls | ΔJ |
| --- | --- | ---: | ---: | ---: | ---: |
| IID | learned | −0.01877085 | −0.02494990 | −1.25157624 | −0.00001761 |
| IID | independent | −0.01878598 | −0.02475269 | −1.25164855 | −0.00008132 |
| OOD | learned | −0.00336406 | −0.10704979 | −0.61757166 | +0.02957410 |
| OOD | independent | −0.00474600 | −0.10838449 | −0.61763522 | +0.02852648 |
| 合并 | learned | −0.01106745 | −0.04576876 | −0.93457395 | +0.00972048 |
| 合并 | independent | −0.01176599 | −0.04496603 | −0.93464189 | +0.00882194 |

预定3,030个单侧坐标同时控制族错误概率0.05，独立单位是IID/OOD配对块；合并风险来自完整混合分布的CVaR。两主要合并组的J改善下界约−0.48395930、−0.48321499，calls改善下界约+0.42662233、+0.42669701。联合出口未通过；负J下界表示未获确认，不证明总体J下降。六组mean点估计全部下降，IID J也下降，均保留。

另一份实现从保存的矩出发，以精确分数和平方不等式核对全部3,030坐标、24个最终下界、6个风险瓶颈、24个经验差值及12个J恒等式，全部一致。该核验没有冒称独立重放全部世界PMF或重新生成熵。

## 7. 同支持直接编辑与Adam

159参数比较使用同一封存F64编译二次目标、三块53维参数和共同球约束。Direct做3次谱分解、96次乘子二分；Adam做4,096次一阶更新。目标写作δᵀGδ−2bᵀδ+c时，球约束解满足δ=(G+λI)⁻¹b，λ由预算确定；运行不需要encoder backward。该目标的数值优势不直接等于真实teacher逐行MSE或NDU优势。

| 指标 | Direct | Adam |
| --- | ---: | ---: |
| 二次拟合目标 | 0.007066439603 | 0.007718880851 |
| 优化器CPU/秒 | 0.004515 | 0.112185 |
| 完整fit入口CPU/秒 | 1.890704 | 1.856837 |
| 模型质量采用 | 未通过 | 未通过 |

Direct目标低约8.45%，优化器内核较快，完整fit入口没有更快。两种五尺度菜单均未过选择门并回退zero159，zero159又不是原E6。新TEST的30个联合门、6个primary全部失败，保留所有端点、尺度与成本。这项比较不能充当三偏置候选的新BP对照。[匹配实验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/new_lsq159_matched_study/README.zh.md)

另已实际复现九来源图像诊断修复：局部解析强度菜单平均BA增益3.517586个百分点、held-out门9/9；同32权重Adam为3.600680个百分点、8/9；QP菜单3.347935个百分点、9/9。错误输出行和扩大到320权重的消融变差，说明定位、支持与步长均重要。公开基准已曝光，历史NPZ容器身份缺失仍明确保留。[九来源数值复现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/main/research/wsp_continuation_20261225_3b67/diagnosis_numerical/README.zh.md)

## 8. 最新方法与本轮实际复现

| 方法 | 本轮工作 | 适用范围 |
| --- | --- | --- |
| LoopedWSP | Colab官方权重：8/8迷宫最短、Hanoi 3/3最优；单循环0/8 | 确定步骤可编入权重再循环；未重跑全部基准或重新发现作者程序 |
| WeightCode | 固定官方SCAN程序修改257权重；目标0→2563/2568、原能力996/1000保持 | 已知程序重放，不是本轮GPT从零搜索；保留前向查询成本 |
| WeightLoop | 官方表重算及固定反馈机制例，MSE约0.004641→0.001959 | 无autograd仍使用有限差分；该例初始output readout为零，六组output/multilayer结果相同，未验证有效hidden-layer修复 |
| Knowledge Editing | 官方源码审计，TP0/TP0+独立小任务同支持对照 | 最终Writer/AND-reader实际使用Adam/backward；缺失论文输入未冒充复现 |
| Diagnosis to Repair | 公开记录复算、九来源真实数值和消融 | 解析法保护门表现较好，平均增益没有全面优于匹配Adam |
| WSP4VLA / ALTER | 原表、逐样本保护与闭式变换审计 | 平均保持会掩盖个体损失；ALTER前置LoRA仍需训练，未新跑机器人 |

这些论文按各自来源归属，不把作者结果算作本轮新实验。GPT适合依据模块合同、激活、干预和失败轨迹提出可执行编辑；原始权重数值不足以唯一识别语义，置换及因子重参数化可保持同一函数。

论文入口：[LoopedWSP](https://arxiv.org/abs/2612.41432)、[WeightCode](https://arxiv.org/abs/2611.25476v2)、[WeightLoop](https://arxiv.org/abs/2611.07319v2)、[Knowledge Editing](https://arxiv.org/abs/2612.36214)、[Diagnosis](https://arxiv.org/abs/2612.14947)、[WSP4VLA](https://arxiv.org/abs/2612.41035)、[ALTER](https://arxiv.org/abs/2612.16706)。

## 9. HIA与Runtime执行能力

HIA已实际执行以整数指令实现的F32/F64舍入原语、预算距离、159维fixed-λ LDL求解、停止阈值、参数补丁与逆补丁。原生LDL与宿主使用同一封存二次型和λ，输出略有舍入差异；原生结果通过精确球预算与数值回执，针对该二次型的次优差上界约1.894×10⁻¹⁵。真实F32 adapter负对照已经通过修改→Torch head质量拒绝→inverse→完整9,988字节及72条输出恢复；正式Runtime质量与事务路径另有实际owned调用记录。

本轮三偏置owned的旧context过期首败发生在0 invoke、0lease，原失败完整封存。随后使用官方新建context，在原预算下完成2次确定性build、2次Core及2次borrowed-native准入，另有2次真实候选owned调用。前向返回精确32字节候选，逆向恢复全部32字节原参数；pending为空、活动租约0，所有源/环境/输入前后一致。科学入口wall4.4347秒，coordinator CPU2.1301秒、已结束子进程CPU1.1561秒。

独立final gate随后核验179个完整运行文件、3,486,905字节，双目录快照和44项输入复核全部通过。两个原作业分别取得成功、完整且持久化的终态。此项为隔离返回字节谱系的往返，不是同一live allocation上的交易模型替换；单个已资格拒绝例准入与两次真实参数调用分开计数，0新模型、质量评价、PMF或生产checkpoint写入。[原生恢复源码与结果](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/main/research/wsp_continuation_20261225_3b67/native_bias3_owned_roundtrip_context_recovery_v3)

观察/身份、候选规划、验证、原生执行、质量比较和活动版本管理已经形成可回放事务的组成部分。通用规划与控制仍有宿主部分，目前不是全HIA自举的任意模型电路解释器。[REA](https://github.com/morluto/rea)提供软件逆向工程流程参考，并非已完成的神经权重编辑算法。

## 10. 仍需改变的研究对象

1. 将mean、风险和调用预算直接写进TRAIN选择；只优化加权J不会自动保证各分量改善。
2. 对共享读出先求可实现性和最小修改预算；已经被精确排除的参数族无需继续增加BP轮数。
3. 对确实缺失的费用、期限或当前事件信息，先改变有语义的接口并做独立消融，避免期待权重补出不存在的输入。
4. 新候选需冻结后使用新数据；当前留出已经曝光，不可再次当成未见数据。
5. 生产收益评价依赖合法行情、原订单终态与有效forward窗口。

本轮已取得机制、可行性、数值优化和执行正确性的明确结果。生产收益改善、全Runtime新版本门、通用电路解释能力分别保留为真实未闭合项。
