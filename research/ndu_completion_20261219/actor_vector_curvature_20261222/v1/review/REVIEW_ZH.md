# 固定共享 log-linear actor 曲率：独立静态审阅

结论：PASS（纯静态范围），未发现确定数学错误。完整读审的原稿为
/workspace/scratch/282018167c22/actor_vector_curvature_20261222_282018167c22_v1/THEORY_ZH.md，
10668 B，SHA256 dfd29c9b976ee8931f988d3696d31f0f9b3d46d21f31893036d1870e9037cba4。
未修改原稿、导入候选、构造模型、求解数值或执行测试。

## 逐项核对

- 固定有限完整树、固定合法集合、物理核、特征、回报和G，是所有后续公式的共同前提。全历史共享theta并不导致公式遗漏：路径S包含所有访问节点，Cov(S)保留跨时与共享参数项。
- 对固定路径 ∇logP=S、∇²logP=-C；对指数倾斜律求导给 ∇CE=-Etilt[S]/gamma、Hessian=(Etilt[C]-Covtilt[S])/gamma。停止事件已经是完整路径中的实际动作，不额外添加虚构停止导数。
- 固定SPD G下，|v·s_h|≤D_h||v||G，故|v·S|≤B||v||G、Var(v·S)≤B²||v||G²。局部动作投影值域宽≤D_h||v||G，Popoviciu界给 C_h≤D_h²G/4。两边界 -B²G/gamma 和 AG/(4gamma)均成立；B²≤HA为合法保守替代。
- 单个二元编辑节点D=B=A=1时还原标量上下界。不同输入先分别界定再平均；没有把跨input混合CE代替逐input CE均值。
- L=0在该定义下迫使所有有效路径的动作特征差为0，真实目标不依赖该actor子族。可靠梯度误差界应有||ghat||≤epsilon，不会满足所写严格正向门。
- 一步Taylor下界中的epsilon使用G对偶范数，r方向与实际s的范数/内积一致。r≤(a-epsilon)/L给LB≥r(a-epsilon)/2。若裁剪、量化或近似求逆，重新代实际参数差的条件必要且已写明；没有把近似方向仍称精确最优方向。
- 第6节P*、参考实数law及q+的两端误差各减一次，符号正确。TV界只服务同一叶回报的理想CE，实际logits、softmax和exp/log数值误差仍另计。原F64已为0的节点不会被reserve-one恢复成实数正支持，边界已明确。
- 对冻结读数T，利用Σ∇²P=0中心化后，|vᵀ∇²Jv|≤(Delta/2)E[(v·S)²+vᵀCv]≤Delta/2(B²+A/4)||v||G²。给出的K有效，虽未声称最紧。非负epsilon、K下，各质量门是凹函数超水平集；与半径相交仍凸，最大化所写凹下界的说法成立。
- 共享两历史例在c=0有r1=1/4、r2=3/4，p=1/4、p'=0、p''=3/32；gamma>0时CE对p严格递增，因此为严格局部极小。例子不声称等于实际digits checkpoint或已发生的训练结果。

## 范围

本审阅只确认这一冻结actor子族的推导。encoder/body/物理核/特征或费用若随theta变动，需加入pathwise及其他全链项，并重新建立整段界；不能拿本B/A/L覆盖。数值epsilon、G、有限精度实际权重、可行树和完整费用均须在具体实验中绑定。本次没有给任何真实checkpoint填入这些数值，也未执行新实验或发布。

原稿无需因本审阅修改。可作为后续独立向量profile的依据；当前scalar实验仍保持一个c，不扩为向量优化或额外模型运行。

