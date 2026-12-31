# 最新研究增量：从解析权重编辑到可验证的任务改善

固定版本：hepta-private-ci `020b83f3208b06d1413e1da5642c6003ea6dd35f`；比较基线：`31182cf7edf346edc69e7d24a798c2e5f8afc2a5`。已有科学运行保留原身份，不重复计为本轮新实验。

## 1. 覆盖与判断

固定提交之间有123个新增提交。GitHub compare仅返回300个文件；继续比较根树、变化子树和15个完整新增目录，取得508条新增文件路径。该固定提交对之间没有已有文件修改或删除；变化限于research与tools，其他主代码树内容身份相同。完整清单不等于逐行审阅全部508个文件。

本报告直接读取并核验13份关键原文的Git blob与SHA256。ADDED_PATHS.csv保存路径，SOURCE_IDENTITIES.csv保存原文身份，TREE_COVERAGE.public.json保存覆盖边界。团队另对11个HCSN新增目录完成固定版本审阅，来源和结论独立归档。

新增成果支持三个决定：先检验任务目标、表示和预算再搜索权重；接入已有Belief/Continuation/NDU误差接口；编辑encoder、状态或decoder后，重新验证发生变化的分布。方程准确求解与真实任务改善之间，仍需要这些合同与证据。

## 2. Belief与NDU的新增合同

[Belief理论主文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/research/ndu_portfolio_continuation_20261229/belief_ndu_encoder_theory_v1/source/BELIEF_NDU_ENCODER_AND_POLICY_V1_ZH.md)把encoder输出分成初始belief和可见任务/资源记忆，后续使用动作条件下的联合转移—观察核。相同embedding若仍对应不同未来律或不同任务目标，就不是已证明充分的状态；隐藏状态不能直接交给策略。

尚未观察到的终端支付须保留在风险评价中，不能先平均为确定值。将全信息最优critic按posterior平均，一般也不等于部分观察下可实施策略的价值。可训练二次belief critic的方向项，必须包含critic系数自身的变化。

仓库递归NDU为

\[
\mathcal B(q,v;r)=H_\Delta^{-1}[\mu-\beta\Delta(\sqrt{1+V/\Delta}-1)+\Delta r],\qquad H_\Delta(u)=(1+\rho\Delta)u+\lambda\Delta\log\cosh u.
\]

它与本轮分类logscore风险统计不同。分类统计改善不能直接转述为递归NDU、财富或交易收益改善。

固定有限深度、共同值域[-M,0]、rho>lambda>=0、beta*M<=1及费用容量等条件下，主文用质量加权值F_h=w_h*U_h传播路径律误差，避免除以罕见分支的最小正概率。令C=[1+Delta(rho-lambda)]^-1、A=C(1+beta*M)、B=M+C*beta*M²，则L_D=M*A^D+B*sum(A^k,k=0..D-1)。同一完整策略的路径律差经此常数传到根价值；终值、费用、数值误差另加。

该有限深度常数可能增长，不能推广成无限深度保证或Bayes梯度稳定性。此包是数学与接口审阅，没有新增自然模型训练或真实Pocket4闭环。

## 3. 有限校准怎样约束权重更新

[有限校准主文](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/research/ndu_portfolio_continuation_20261229/finite_calibration_v1/source/FINITE_INPUT_CALIBRATION_AND_POLICY_V1_ZH.md)冻结输入分组、潜状态含义、动作、观察核、费用、终值与NDU参数。每个固定有限结果行有独立、预定数量样本时，使用TV半径

\[
e_j=\min\left(1,\sqrt{\frac{\log((2^{d_j}-2)/\alpha_j)}{2n_j}}\right).
\]

只有一种结果时取零；多结果行无样本时取1。伪计数不能算真实信息，相关轨迹片段、自适应停样和事后筛选的成功行不能直接代入固定样本数的iid证明。

共同模型行事件可以覆盖同一固定模型内的完整策略选择，不必每重新求解策略都重复采样。修改encoder、decoder或HCSN机制使联合核改变时，旧校准不能自动复用；需要新数据、有效传输界或预先覆盖编辑族的统一保证。

若新旧完整策略具有有效价值误差界E_new与E_old，且数值、统计误差均已计入，则估计改善超过E_new+E_old是推出真实NDU改善的充分条件。同一校准界为E、数值误差另记nu时，门为2E+nu_new+nu_old。未知状态偏差、费用、滑点和执行误差不能填零；改变目标参数或终止评分也不能算同一目标下的能力提升。

包中提出适于整数实现的保守半径计算，但新设计的Rust数值用例在该发布包内尚未运行，本文未将其计成通过。

## 4. Continuation critic与组合语义

[可训练critic实际资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/research/ndu_portfolio_continuation_20261229/trainable_critic_qualification_actual_v1/README.md)已有32次候选调用：10次成功、22次预期拒绝；另有10次独立参考。60项汇总有理字段和76项分支值/方向字段与参考一致，critic-only方向用例非零。

这验证有限接口及拒绝路径。候选Work=12205与参考步骤10970属于不同计费合同，不能据此计算物理性能比。已恢复211份原科学文件，14份独立审阅附件仍有访问缺口。

[组合语义与有限CTMC](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/research/ndu_portfolio_continuation_20261229/portfolio_semantics_ctmc_v2/README.md)区分随机路由和联合输出组合；后者必须保留共同结果依赖。连续时间近似也须统一控制策略族、费用和执行规则。此包是数学源审阅，未新增模型运行。

## 5. 可辨识性、数值正确和任务保持

[七坐标可辨识性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/feature_identifiability_20261230_r2/README_ZH.md)在固定单位、声明邻域及非零尾系数等条件下，由完整精确Call/F/G观察族得到显式重构与局部解析逆。原60位外向包含和13项核验有实际结果；仅有F/G的反例保留了不可识别性。

这是有语义参数编辑的坐标依据，仍不同于有限含噪观测下的稳定恢复。远尾诊断使用极大物理资产值，冻结binary64实现还出现Call=1、F=G=0的饱和。精确函数可辨识性不能直接推广为普通精度Checkpoint的任意语义电路可恢复。

[正式任务编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/task_edit_20261230_r2/RESULTS_ZH.md)使用固定24维HCSN与同维EWMA，各做四次解析二次读出求解，八候选全部在校准阶段拒绝。弱保护使静态准确率提高21.875个百分点，却造成严重动态退步；强保护保住旧值，但达不到预定改善。很小的stationarity不能消除任务目标间的冲突。

原Colab CPU运行共351874次真实核心调用。已有unknown-Bayes观察器在六个留出场景满足同一有限面板预算，是使用额外belief与过程假设的正对照；它不是本轮读出编辑成果，也不能在看过留出后替换主候选。面板区间较宽，有限门槛不等于总体非劣性保证。

[固定修复集合的可达性分析](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/hcsn/task_margin_edit_20261230_r3/REACHABILITY_RESULTS_ZH.md)仅读取原TRAIN，没有重跑核心。两个LP均成功求到超预算解：实际F32字段满足354条边际约束，动态256行旧预测不变，静态训练从70.3125%升至87.5%。但RMS加权L1变化约1612.08与253.07，预算为4，均拒绝。

独立Fraction检查给出原始较弱边际问题的严格下界1465.4870778424与230.1000180808，均大于4。因此在这两个命名约束集合、原表示与原度量下，任意预算内实数读出均不可行。它不排除其他修复集合、少量动态变化、不同表示或额外belief。变换坐标并继续按同一原始度量计费，也不能消除该预算障碍。

## 6. 参数场读出方法可复用的部分

| 方法 | 提供的工具 | 适用条件 |
|---|---|---|
| [硬目标读出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/parameter_field/HARD_TARGET_READOUT_ZH.md) | 分数投影与保护子空间正交补中的最小Frobenius改动 | 固定特征与保护空间；多个局部编辑可能相互干扰 |
| [Teacher度量](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/parameter_field/TEACHER_METRIC_READOUT_ZH.md) | QR和列缩放实现单查询度量最小编辑 | 仅同一parent/特征可省目标交叉项，合并时ridge只加一次 |
| [多token完成](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/parameter_field/COMPLETION_READOUT_ZH.md) | 固定目标前缀状态的严格边际逐步保证贪心完成 | 非共享decoder、固定backbone/tokenizer和贪心语义；逐行最小编辑未必联合最小 |
| [线性不可行性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/020b83f3208b06d1413e1da5642c6003ea6dd35f/tools/parameter_field/LINEAR_FEASIBILITY_ZH.md) | 精确检查有限二进有理约束的非负乘子 | 不搜索乘子；检查失败不证明可行，不涉及整个神经网络不可修复性 |

这些工具主要基于经典投影、最小范数、QR和凸可行性。工程价值在于将目标、真实存储、数值拒绝与可复算证据连接起来。Teacher方法保留V1下溢反例和V2修复，在125个固定尺度点得到33接受、92明确拒绝，没有推广为所有尺度都正确。

当前Pocket4是共享scalar scorer，不能直接套独立类别头公式；须先证明真实前向与坐标、支持集、存储顺序一致。共享bias在选项softmax中相消，不能靠逐类别bias修改获得表面成功。

## 7. 团队补充审阅与接线决定

团队对同一固定提交的11个HCSN目录审阅，另核对28份直接原文和Gaussian两目录13份原文。局部target-only inverse已实际在Colab完成5目标各3步，但仅限声明小域，预计算A和域证明依赖解析导数，不能称无导数或通用权重编辑。phase_orbit实际两片结果已通过，phase_response_edit本目录仍无实际编辑RESULT；前置通过不能替代编辑执行。

Gaussian两种HIA原语已有有限数值资格。软件binary64版的原成对标量实测更慢，fixed版没有同环境成对性能结果。其余exp/log/sqrt、自由边界、状态演化和读出仍在host，不能因此宣布完整网络原生化。完整细分见配套十一目录综述；本报告未重跑这些旧实验。

Agent工作流应显式绑定观测历史、encoder/normalizer、参数坐标、First-Passage/Reset时钟与事件、Call/Put支付、belief更新、Continuation策略、真实费用与固定终值。当前原生投影、161×10求解和F32/F64编辑器可分别承担目标、候选解和写入。

固定表示先做可达性与预算检查，再比较同支持、同数据的强基线和置乱控制。改变表示须更新发生变化的联合统计，改变策略/decoder须重验模型误差和执行成本。失败候选保留原件与原门，选择器允许回退parent。

## 8. 证据边界

本增量审计新增模型前向、拟合、LP及核心运行均为零。它核验固定Git源、已有结果及其对本轮流程的含义。仓库持续前进，后续提交不自动计入020b83f切片。归档保存13份直接原文、508路径清单和树身份；团队HCSN细分审阅另行归档，不把不同模型的通过项合并成完整端到端成功。
