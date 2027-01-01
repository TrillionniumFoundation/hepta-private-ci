# 实际48维特征与2×48字段源审

固定研究提交：6b10376f5497738146388dbca5a7d4df130cf185。映射见[ACTUAL_48_FEATURE_CIRCUIT_MAP.json](ACTUAL_48_FEATURE_CIRCUIT_MAP.json)。本审只读取固定源码：9份全文及Git blob保留；8份Python源码重新计算SHA256，与原SOURCE_FREEZE逐项相等，freeze自身为e96353eb…91a。未导入模块、读取checkpoint数组、运行filter/readout/model/native或修改参数。

## 1. 前24维到底是什么

四个原语按fast、slow顺序取**终端零输入query之后**的第0层、神经元0与1之差：

| 索引 | HCSN原语 | EWMA对照原语 |
| --- | --- | --- |
| 0 | fast.boundary[0,0]−fast.boundary[0,1] | fast db衰减的正向低通 |
| 1 | fast.ready[0,0]−fast.ready[0,1] | fast da衰减的负向低通 |
| 2 | slow.boundary[0,0]−slow.boundary[0,1] | slow db衰减的正向低通 |
| 3 | slow.ready[0,0]−slow.ready[0,1] | slow da衰减的负向低通 |

其后20维严格为组合顺序：000、001、002、003、011、012、013、022、023、033、111、112、113、122、123、133、222、223、233、333，对应u_i u_j u_k。这是四个数的奇次多项式展开，不是24个独立状态。没有偶次项、显式常数项或old-state×joint乘积。完整memory、cursor、physical_time和receipt不是这24维的直接输入，不能由此单独断言实际状态alias已发生。[task model](sources/tools/hcsn/task_edit_20261230_r2/model.py)

## 2. 后24维已经包含联合后验

12个假设按p=(.6,.75,.9)外层、hazard=(0,.02,.1,.3)内层排序。每个j的两维为：

q[2j]=mass_j·sigmoid(log_odds_j)，
q[2j+1]=mass_j·sigmoid(−log_odds_j)。

mass来自现有12个log_weights的指数归一化。故联合量是冻结HMM bank下的P(H=j,Z_T=±|y_1:T)；两项之和恢复假设后验质量，差给带质量的隐符号均值。**不能把它写成“缺失regime posterior”。** 三专家gate的另一套log_weights仅用于baseline，不能与12假设后验混淆。[bank](sources/tools/hcsn/clock_organ_20261230/model.py)、[joint消费者](sources/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/contract.py)

它不是已验证的真实环境后验，也不是另有hypothesis重抽样率的regime-switch模型。原精确参考使用相同binary64常数的Fraction值，不把.6/.02等换成理想十进制分数。终端query只推进两个Core及EWMA，不再推进Bayes；这是原评价时间合同，不是本审新发现的off-by-one故障。

## 3. 真正消费的参数对象与位置

实际run调用contract.load_fields/score消费六个角色的**2×48、little-endian F32**数组；task model中的2×24冻结helper不在这条加载路径上。Stem自身28×(width+7)的readout也不是这个外部字段。[run](sources/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/run.py)

每数组96字、384B。列k的两字位于解压后C-order payload偏移4k和192+4k；这不是NPZ容器偏移。原运算是两行分别F64点积后相减，不能无资格替换为预减权重的一次点积。score>0预测+1，否则−1；它不是校准概率。映射逐坐标列出96个实际字位置，六角色绑定原archive/key/array SHA。

原字段两行中心对称；primary的posterior列又按正负成对相反，有效正列系数非负。因此其理想形式为old24多项式项加Σa_j(q_j+−q_j−)，a_j≥0。不能凭这个结构保证真实label质量。354条旧约束和两输出RMS/L1预算4仍按原资格保留；本审未重新验证或放宽。[admission](sources/tools/hcsn/posterior_nonnegative_validation_20261231_bd7197/admission.py)

## 4. Call/Put与Continuation语义的准确边界

affine_coefficients确实计算call、put、hit，且steady=(3call+9put+4eq·hit)/16，再进入boundary/ready递推。它们没有作为独立列传给最终字段；最终两行不是已经建立金融行权、费用、收益合同的Call/Put两动作。源路径也没有证明它们是带成本的Continuation Q、Bellman值或全局NDU控制。[Stem](sources/tools/hcsn/leased_stem_20261230/model.py)

固定原语只取第一层boundary/ready。其数值路径经过input projection、RMS、第一层drive/time和affine flow；第一层gate/out、后续层、memory及Stem readout仍执行并影响baseline/验证，但没有回馈这四个第一层差值。这里不推断权重稀疏性，不授权删掉原合同中的其他计算。

family、seed、true p/h、switch schedule、truth和label不传给predict。known_process_bayes在predict返回后作为oracle诊断加入评分，不能拿它当48维输入。reset_belief消融是把读出q替为均匀24项，不是重跑或修改Bayes模型。各项erasure的真实实现和原verifier检查义务已分别列入JSON。

这份映射使Agent能定位“哪个输入分量被哪两个F32字消费”，同时保留源身份、概率模型及输出语义边界。没有通过权重范数猜测功能，也没有新增候选、重选family或声称修复任何质量门。
