# v4：原三偏置零拟合编辑的严格结果

## 结论

五个固定程序均通过全部有限状态的路径前缀资格，调用数得到控制；但封存的 gamma=1/64 在新测试的两套 law 均失败 mean 门，已恢复完整原 gzip。全部八臂和失败证据保留，无生产采用。最小 gamma 的微小正测试点差仅为探索结果，未被 selection 选中，不事后换选。

## learned：全八臂测试

| 臂 | mean | CVaR95 | calls | J |
|---|---:|---:|---:|---:|
| e6 | 0.195226157 | 1.189270110 | 2.803659951 | -0.130127970 |
| zero_bias3 | 0.195226157 | 1.189270110 | 2.803659951 | -0.130127970 |
| bias_g0 | 0.195284751 | 1.188768827 | 2.799753701 | -0.129904993 |
| bias_g1 | 0.191483965 | 1.188768827 | 2.784128701 | -0.133549528 |
| bias_g2 | 0.187470002 | 1.187240050 | 2.677462920 | -0.136114639 |
| bias_g3 | 0.186503493 | 1.167258670 | 2.266701985 | -0.127978195 |
| bias_g4 | 0.155308907 | 1.042396775 | 1.267620682 | -0.117966493 |
| semantic_selected | 0.187470002 | 1.187240050 | 2.677462920 | -0.136114639 |

## independent：全八臂测试

| 臂 | mean | CVaR95 | calls | J |
|---|---:|---:|---:|---:|
| e6 | 0.056624785 | 1.192490315 | 2.802742710 | -0.269525220 |
| zero_bias3 | 0.056624785 | 1.192490315 | 2.802742710 | -0.269525220 |
| bias_g0 | 0.056683379 | 1.191916245 | 2.798836460 | -0.269284047 |
| bias_g1 | 0.048792296 | 1.191916245 | 2.783211460 | -0.277018880 |
| bias_g2 | 0.043280094 | 1.190700105 | 2.676731281 | -0.281162245 |
| bias_g3 | 0.037740756 | 1.172792164 | 2.267385658 | -0.278131141 |
| bias_g4 | 0.007263865 | 1.044341415 | 1.267258790 | -0.266494076 |
| semantic_selected | 0.043280094 | 1.190700105 | 2.676731281 | -0.281162245 |

## 方法、预注册和来源

五个 gamma 固定为 {1/1024,1/256,1/64,1/16,1/4}，只修改原 b2[:3]；其他 4321 个网络词、全部 tables 和非偏置字段保持。0 新参数拟合、0 梯度、0 teacher 目标拟合，无训练 split。选择和测试仍使用行为反馈，不能称为完全不使用数据。本轮主比较 semantic_selected−E6，没有同目标 Adam 对照。J=mean−pooled CVaR95(loss)/4−inclusive calls/100。

预注册 commit 为 6d5a8bf82d759059b71fd3bceec0faa4602bfeb6。PROTOCOL.json 为 7674B，SHA 778dc8081a20c12d83cf0696da5e224e07b1a96f09a89a443bf3528452506cb7；远端逐字回读后才执行。17 份科学源码、原半径、五程序、新16 selection/64 test 和统计均未变。完整模型及 nominal 只在 seal 后进入；新 test seed 在 seal 与 full 物化核验后才生成。

Colab 三账号 AUTH_KEYRING_LOCKED、Kaggle 三账号 HTTP_ERROR/ready=false，无 cloud science execute。同一冻结入口和 packet 采用显式有界本地 fallback。实际 Python3.12.16、NumPy2.3.5、OpenBLAS0.3.30 单线程、zlib1.4，各阶段严格匹配。数据是声明的有限研究 world 与独立 nominal CTMC，不是新市场行情或 Pocket4 生产收益。

## 原参数与有限图证明

真实写回 fl(b−gamma)，实际扰动以 Fraction(saved)−Fraction(before) 核验原 R 球；不以计划 delta 代替实际值。最大理想范数平方 3/16，封存 gamma1/64 实际范数平方 3/4096。零编辑保留完整原 gzip。

每个 physical state 都执行真实保存模型的原 Actor，核 terminal 词/合法 mask 不变、三 continuation score 非增，并核“candidate 若继续，则等于 baseline 的同一动作”。同 law 共同随机性耦合下，合格候选轨迹是 baseline 前缀，包含 terminal 的调用数逐路径不增。它只保证核验的有限图；提前停止会失去信息收益，不推出 mean/CVaR 改善。浮点近 tie 负例表明共同实际 bias 平移仍可翻转输出 argmax，不能直接套实数证明。

## Selection：全部固定程序

| 臂 | mean | CVaR95 | calls | J | 失败门 |
|---|---:|---:|---:|---:|---|
| e6 | 0.169785078 | 1.192761898 | 3.748649891 | -0.165891896 | baseline |
| bias_g0 | 0.169785078 | 1.192761898 | 3.748649891 | -0.165891896 | 无 |
| bias_g1 | 0.169785078 | 1.192761898 | 3.748649891 | -0.165891896 | 无 |
| bias_g2 | 0.170424767 | 1.189067415 | 3.684680977 | -0.163688897 | 无 |
| bias_g3 | 0.164137542 | 1.133566377 | 3.109575256 | -0.150349804 | mean |
| bias_g4 | 0.142661754 | 1.068986764 | 2.012500000 | -0.144709937 | mean |

g0…g4对应五个递增gamma。g0/g1选择期PMF等于E6而无严格J改善；g3/g4虽然J较高却mean失败，正确排除。封存g2，未根据测试改变。

## 预注册主比较与统计

4000次whole-world配对bootstrap共用权重，每次先混合PMF再重算CVaR。以下是条件于冻结模型/选择的pointwise近似95%区间，不是同时多菜单优越性保证；完整mean/calls Hoeffding界另存JSON。

| law | semantic_selected−E6指标 | 配对差 | pointwise 95% |
|---|---|---:|---|
| learned | J | -0.005986670 | [-0.017595267, +0.002020315] |
| learned | calls | -0.126197032 | [-0.255465067, -0.029061347] |
| learned | mean | -0.007756155 | [-0.020729363, +0.000725496] |
| learned | pooled_CVaR95 | -0.002030060 | [-0.007725787, +0.000000000] |
| independent | J | -0.011637024 | [-0.032554291, +0.001966722] |
| independent | calls | -0.126011429 | [-0.259497419, -0.027062606] |
| independent | mean | -0.013344691 | [-0.035193175, +0.000694296] |
| independent | pooled_CVaR95 | -0.001790210 | [-0.006877070, +0.000000000] |

Independent主J差−.011637024，区间跨0，不证明总体劣化或提升；有限测试mean门明确失败，不能以不显著为理由豁免。calls和risk改善并未补偿mean损失。

## 原始收益与费用分解（只读描述，不参与选择）

| law / 臂 | 末端正确概率 | 期望末端reward | fees | completion |
|---|---:|---:|---:|---:|
| learned / e6 | 0.619472670 | 0.238945339 | 0.043719182 | 1.000000000 |
| learned / bias_g0 | 0.619472670 | 0.238945339 | 0.043660588 | 1.000000000 |
| learned / semantic_selected | 0.614210414 | 0.228420829 | 0.040950826 | 1.000000000 |
| independent / e6 | 0.550229326 | 0.100458652 | 0.043833867 | 1.000000000 |
| independent / bias_g0 | 0.550229326 | 0.100458652 | 0.043775273 | 1.000000000 |
| independent / semantic_selected | 0.542134452 | 0.084268905 | 0.040988810 | 1.000000000 |

此分解由已保存的mean+fees恢复末端reward，以(reward+completion)/2恢复正确概率，没有新Actor/拟合/采样。selected节费但正确概率下降，说明不是单纯无收益的多调用。g0的末端reward/正确概率在两个law均精确等于E6，微小mean改善完全来自节费；64个world中63个outcome未变，不能声称稳定泛化。全部completion为1，未用STOP不提交退化冒充能力。

## 真实失败与回滚

封存gamma1/64在两个law均通过prefix、score、risk、calls门，失败mean门。不可变full候选为162015B，SHA9968af3e356dc08bd096db64222c2ff0ccda7ad5f90a434b20c30b6ce11dad6d，仍保留。staged/semantic_selected.private.json.gz已恢复原完整172222B gzip，SHAda7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d。inverse使用核验后的before bytes，不靠减delta；结果仍报告被拒绝候选，没有以回滚后的E6掩盖失败。

## 实际成本与调用账本

| 阶段 | CPU秒 | wall秒 | 峰值RSS KiB |
|---|---:|---:|---:|
| programs | 1.940460287 | 1.961930263 | 31820 |
| select | 7.856902882 | 9.750125721 | 46880 |
| materialize | 2.886326203 | 2.998630486 | 36348 |
| evaluate | 29.522713326 | 29.878452383 | 92828 |

四阶段合计CPU42.206402698秒、阶段wall44.589138853秒；包含源解包/import/打包，不含原E6训练、准备、资格、独立审计和dispatch。各阶段实际绑定CPU45/46、wall60、AS1GiB、file4MiB、NOFILE64、单CPU和nice15，均在限内。这是本轮工作量，不能与不同数据/臂数的v3直接作训练节省比例。

Selection：8859 physical/9394 augmented、53442原predict（含288 uncached）、53154实际prefix检查。Full物化36原predict。Test：30622 physical/32270 augmented、184884原predict（含1152 uncached）、183732实际prefix检查。八臂×64为512个logical模型-world，六个unique模型×64为384个actual，128次仅复用完整checkpoint相同者；编码资格另列192次，不将representation缓存命中冒称完整encoder重算。

## 独立只读复核

root另写audit_existing_v4_results.py复算，结果在head147_contract_review/V4_RESULT_AUDIT.json。复核全部96个精确聚合指标、8个逻辑模型的保存词/4321词保护/实际范数、selection规则、64×8×2逐world调用不等式、全gzip恢复和四阶段packet/resource链。48个bootstrap对照指标用不同的VaR+excess公式重算，最大差约4.44e−16。0新Actor、0新world、0fit，CPU约.9684秒。该复核不是第二轮模型效果试验。

## 已闭合的工程证据与剩余问题

已完成三偏置语义定位、零参数拟合候选生成、真实原模型写回、4321词保护、实际舍入范数、原Actor全state资格、有限图调用界、seal/nominal隔离、新test和真实失败回滚。证明调用不增并不证明均值不降，本轮正确拒绝了损失均值的候选。仍需解决满足完整mean/risk/calls预算的稳定效果；最小gamma的探索点差不能充当已封存selected的胜利，不能据此重选或重试本轮test。

这是原E6研究接口，未修改Pocket4当前训练或生产Owner。三偏置仅影响continuation竞争，未修复belief、状态编码或first-passage/reset的其他问题。它不能证明任意模型权重可被GPT直接理解或替代全部传统训练，也不是实时市场预测提升的证据。

## 交付映射

- BIAS3_V4_RESULT.public.json：完整8臂、5条程序收据、所有selection/test门、全部统计、零拟合/调用账本和只读收益费用分解。
- BIAS3_V4_EXECUTION_ORIGIN.json：正式readiness与Git预注册证据hash、实际本地来源。
- BIAS3_V4_DESIGN.zh.md、BIAS3_V4_FUNCTIONAL_QUALIFICATION.json及initial记录：设计与功能资格；当前资格CPU1.949876186秒，初次2.225123757秒仅因收据摘要字段强化后重新绑定源而保留，均0新world/fit/test。
- bias3_v4/：冻结17份源码；prepare_bias3_v4.py、build_bias3_v4_next.py、execute_bias3_v4_local_stage.py：封存/依赖链/资源外层。
- bias3_v4_local_run/evaluate/work-bias3-v4-evaluate/experiment/：完整最终实验，含原模型、程序、不可变full候选、恢复后的staged、逐world PMF/资格、RESULT/STATISTICS及所有seal/物化/回滚收据。
- bias3_v4_local_run/{programs,select,materialize,evaluate}/results/：原阶段双zip/receipt；同目录保留LOCAL_STAGE_COMPLETE.json、stdout、stderr。
- head147_contract_review/V4_RESULT_AUDIT.json与audit_existing_v4_results.py：独立复核。

没有更改冻结源码、删失败臂、重选gamma或新开科学运行。后续分析只读取既有工件。
