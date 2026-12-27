# private-ci main 增量审查

比较58f88e255e0531691a97c257dce6d74c1e0d5484至6d52a895bec13a449d6c7e9248b688779bf1ffdc。31个线性提交；单次compare截300文件，已拆六连续段，文件数83/132/41/171/26/172，共625唯一路径。615在research/，其余10为tools/hcsn资料，未直接改变resident/生产Runtime源码。清单覆盖全比较，内容审查仅针对相关研究和关键行为实现。

本目录保存31份固定来源、六段compare和独立数学审查。来源入口为SOURCE_LOCATORS_COMPLETE_V2.json，身份清单为SOURCE_IDENTITIES_COMPLETE_V2.json。此次0新模型、拟合、梯度、DP、PMF、native或云科学执行。以下数字均读取原保存报告，不是重算。

## 会改变后继实验的结果

### 1. Hepta Neuron 196参数比较已经完整失败

own-C对照现已完成305个已曝光世界、134,211状态。固定core/W1，同目标、Gram/RHS、正则、起点和共同球比较直接Q147/Belief49/Joint196与PGD20/100/500/2000。已完整静读fit_heads.py/evaluate_heads.py：直接臂是共享KKT乘子的球约束解；PGD是末层缓存统计量训练，并非全网反传。

| 候选 | own对E6均值 | own负根/风险坏根 | independent均值 | independent负根/风险坏根 |
| --- | ---: | ---: | ---: | ---: |
| direct_q147 | -0.05181666148 | 165/208 | -0.04545733621 | 164/208 |
| direct_belief49 | +0.006822274809 | 31/21 | +0.009413071278 | 27/21 |
| joint196、PGD500、PGD2000 | -0.04396126096 | 166/210 | -0.03477167246 | 161/209 |

原动作比较确认后三者134,211状态动作逐字相同，参数并非相同。七臂均拒绝，production_NDU_qualified=false。精确保存QP上界约joint196 5.15e-15、PGD2000 6.55e-19。相同目标继续迭代不足以解释该质量失败。Belief均值为正仍不能消去负根和风险失败；联合编辑多约0.914次调用只是相关证据，尚不能归因全部损失于continuation。[S1]

### 2. 原196权重不能产生正margin STOP

完整静读joint_deploy.py：Q=(0,q1,q2,q3,1−2p,2p−1)。任意现有权重都有max(Q4,Q5)=|2p−1|≥STOP，deadline6继续动作又被mask。p=1/2仅制造零间隔tie，可能改变真实条件概率语义。

真实二元支付风险效用给提交相对STOP优势±A(2p−1)−rho。解析gamma=rho/A可保留belief而新增弃权能力，但改变原读出合同；Continuation必须使用相同风险Bellman基线与尺度。X[3]已有charges，缺口是Owner浮点、规范Fraction和规划重建语义绑定，并非没有费用字段。Q147特征修复不改变该STOP不变量。[S2]

### 3. 原生资格与科学质量必须分开

终点阈值核1258输入、2516 native+2516 VM全匹配。已读selector.hia和build_inputs.py：下阈值ceil_F64、上阈值floor_F64，精确支付效用生成期望，HIA只作字比较和非法码；不是逐步F64效用算术。证明限于声明单函数无环标量机器码子集，未完成Continuation/NDU。[S3]

实际196字/范围核784 native+784 VM通过，但旧派生header完整身份仍缺，不使七候选合格。固定C终点合成40/40通过；实际305控制器在该head仍只有源码审阅，v2跨世界Fraction无界分母问题明确未获执行批准。[S4]

### 4. Pocket4零行已定位，换同目标优化器没恢复历史质量

7×7单纯形两臂最终grid逐字相同：train32从先验9/32到13/32；已曝光480从193/480降为115/480，Brier从0.795143变坏到0.800178。class0整行7参数在F64和F32均为0，理想q0恒0，480中8条该类无限NLL；不是量化制造，也不能泛化为缺类必然归零。[S5]

统一仿射S=(1−7/M)T+(1/M)11ᵀ，M=2^23，使理想支持为正，但保留全部类别排序和tie，不能改善理想准确率，8条仍错分。62例HIA核已过，新F64读出评分未跑。PRICE排序不变不保证ACT统计输入不变。[S6]

接线报告确认ACT读raw PRICE，V3在ACT logits后应用；纯V3不反馈ACT，raw W1/W3会。ACT/ESCALATE不是Call/Put，负Brier效用不是交易净收益。必要预算下界不授权放宽resident合同，552失败继续保留。[S7]

### 5. 解析边界扩展有效，Reset与双金融通道未闭合

channels.rs将距离域扩为0≤x≤0.6；>0.005用旧baseline，近边界用Green积分、expm1及16点Gauss-Legendre。保存资格11/11、108值例、19组十维Jacobian。equity边界值/一阶导数为0，F/G边界值1且距离导数非0。有限样本资格不是全域浮点证明。

输出为boundary/equity/hit/discounted-hit/debt，没有新增独立vanilla Put合同或reset动力学。R19补齐依赖后实际回放仍gate=false、exit1，156记录12失败；可复现性修复不等于原质量失败关闭。本次未重跑该约95秒CPU事件。[S8]

### 6. 生产者身份影响结论迁移

确认64两父57,622 Actor已完成：原@与旧checked有1,847,256个F64 word差而动作相同。仅在同一完整状态/图/支付/费用及动作条件下复用旧value/PMF。新的196对照统一原@，不再泛称旧305缓存同算序。[S9]

## 当前Q147与后续范围

当前99组/129状态/61世界、五特征×双Q均值及L/U协议不变。十均值全零的共同uniform split证明联合障碍。单列L>0/U<0只涉及129子集和无界新增系数，不是全18,545行、预算、机器前向、完整policy或NDU通过。最小半径定理独立审查另有被审SHA、假设和零K/d计算记录。

原sunfo唯一continuation因FIXED_RUNTIME_NOT_FOUND在assignment前失败，未新建intent/未科学execute；没有真实metadata可collect，不补造profile或旧pins。原任务正规核销及下一版本metadata由根任务协调。当前freezer/科学入口保持待真实metadata状态。

Git统一由根任务发布。本审查将目标失配、表达限制、零支持、风险联动和生产者身份分开；没有声称总体端到端目标全部闭合。

## 固定来源

[S1]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_ownc_head196_comparison_20261221_0b80/README.zh.md
[S2]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_head196_risk_structure_20261221_0b80/HEAD196_RISK_CONTROL_MATHEMATICS_ZH.md
[S3]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_hia_terminal_risk_selector_20261221_0b80/README.zh.md
[S4]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_hia_actual196_admission_20261221_0b80/README.zh.md
[S5]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/hepta-wsp-pocket-simplex-readout-20261221-0b80-r1/saved_diagnosis_v1/README.zh.md
[S6]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/hepta-wsp-uniform-affine-native-qualification-20261221-0b80-r1/README.zh.md
[S7]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/hepta-wsp-pocket-contract-routing-20261221-0b80-r1/README.zh.md
[S8]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/tools/hcsn/boundary_channels_20261221/README.md
[S9]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_original_ast_confirm64_20261221_0b80/README.zh.md

补充：[固定C实际305仍为源码准备](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_fixed_c_terminal_305_controller_20261221_0b80/README.md)；[R19失败回放](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/tools/hcsn/REPLAY_RESULTS_20261221.json)；[精确QP审计](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/6d52a895bec13a449d6c7e9248b688779bf1ffdc/research/wsp_head196_actual_exact_qp_20261221_0b80/README.zh.md)。


