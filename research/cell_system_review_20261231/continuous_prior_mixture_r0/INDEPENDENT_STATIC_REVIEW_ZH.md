# 连续四分量先验 R0 独立静态审阅

## 结论和本次范围

已全文读取三份 Python 源码、冻结协议和理论稿，并从原 RESULT/EXECUTION 读取身份、计数、拒绝项、初始协方差及次数分析。未发现阻断所述有限精确参考结论的问题。本审阅没有导入或执行候选，没有重新枚举路径、生成样本、运行 quadrature、HIA、训练或 adoption。

原执行 exit 0、外层 2.0874887309983023 秒与本次静态审阅分别记录。原结果的 11 项汇总检查通过，只说明冻结的精确参考范围；不能据此授予新连续 prior 的原生资格或收益资格。

## 固定来源

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| bernstein_prior.py | 4404 | d528934cba65c3bd7513ffacec53f8ae18b5d3a46e5661dde31a798900f91037 |
| path_integral_oracle.py | 2278 | 7bde600bedc7dcdc6cabf6d7a1420f437b56757091a0b52921a233cf7d57711f |
| verify_mixture.py | 9444 | c28e3a83acd322839727590f434fa5f5e76e3254d87da1894e9251f93f44ad9f |
| PROTOCOL_R0.json | 2377 | 4d87282d485c5db5a3a2b612a188c5f0e5fb7476637a9ceacf474e2f5e24f4e5 |
| THEORY_AND_NATIVE_PRIOR_PLAN_ZH.md | 8855 | d369deb5ec972117b0e57c4e48e3146808eafb4ba180d5de3148a1438f60bc62 |
| RESULT_R0.json | 1496953 | 3d331ff8d3acc6bfa927c22f662c042ff67a67be60b986c2f667b953a2ca96ac |

count-history 依赖由原程序在导入前按 1338d5ae3bcecb627e523b0a3ebf9748077f97141bf9a6f94467c4dcdc398cc4 固定。EXECUTION_R0.json 的 SHA 为 7c84b1b72586429feb337ff1bd97b50c5d93490244175b19be3cc5cc15ecb40e。

## 数学与源码对应

相对原独立均匀概率测度，四个基密度分别是两个一维归一化一次密度的乘积。源码 p 轴使用 4(1−p)、4p−2，h 轴使用 2−4h、4h；因此每个分量积分为 1。等权重恢复原 uniform，严格正权重给出 4 min(w) 至 4 max(w) 的全域界。

component_statistics 对完整 (sign, switches, correct, multiplicity) 统计加权，保留初始符号的 1/2 因子；第一观察的 transition 次数为 0。独立 oracle 明确枚举隐藏路径并用带符号幂展开积分，不调用该统计函数或 count 的积分函数。p、h、ph 以及它们与 sign 的交叉矩对应一致。

forecast 公式在非空历史下为 1/2 + E[p·sign] − E[sign]/2 + E[h·sign] − 2E[p h·sign]，等于对下一次 latent hazard 再发射的预测；cursor 0 不加 hazard 项。原程序用下一历史证据比独立核对两种观察的 forecast。

有限混合的 logit score 等于分量 posterior 的前后差。原路径积分的证据和 softmax 导数另行组成对照；零和、L∞≤1、L1≤2 与模型自身条件均值零的范围准确。这里的四维 posterior 是辅助混合分量的 posterior，不能替代每个分量内的参数—隐状态关联。

初始 covariance 公式为 (w00·w11−w01·w10)/36。原三个实例的 0、−1/1800、1/240 与源码及理论相符。非零 covariance 足以否定把该实例的 joint prior 表示成两轴独立权重乘积。

## 迁移、重复计数与积分次数

在固定发射和转移规律下，完整 posterior 乘密度比 g_new/g_old 再归一化，并把证据乘同一归一化因子，是正确的 prior-only migration；cursor 和历史不重置。密度比是各新旧混合权重比的凸组合，故有所述全域界。原执行的 25 点、225 比较只验证冻结网格；全域结论来自证明。

理论已准确区分两种重复拟合：把 component posterior 装成新 mixture weights，使 component marginal 正比于 w_k I_k(H)^2，证据增加 Var_w(I_k)/Z；完整参数密度一般不是原 π(θ)L_θ(H)^2。不能把该 in-sample 增量当作独立任务收益。原有限执行没有运行完整 owner migration，文档保留了这个边界。

对于 T64 的 forecast、p/h/ph 及相关 sign 矩，(1,1) prior 次数使统一最高次数为 (66,65)，34×33 提供 (67,65) 的充分覆盖。原 33×33 的统一次数证明不够，但这不是每条历史必需 34 节点的下界。只学 hazard 的 (0,1) 子族最高次数为 (65,65)，33×33 在理想实数多项式合同下仍足够。两种结论均不自动覆盖任意二阶矩，也不继承旧 F64 节点、舍入、下溢或 HIA 资格。

## 已保存计数和未关闭接口

静态核对循环及保存计数：127 条历史 × 4 分量 × 8 统计量 = 4064；隐藏路径含空历史两初始符号共 5462；63 个前缀 × 3 prior × 2 下一观察 = 378 score，四坐标共 1512，条件均值 189；归一化为 28 个分量和 21 个混合观察分布。全部与原协议和结果一致，未把这些数称为本次重新执行。

score 和 evaluate_components 是依赖可信内部构造的纯参考 helper，不验证任意外部字典、模型版本或相邻观察的来源。当前测试用同一冻结权重和确切前后历史调用它们。未来原生接口需要显式模型/坐标/历史身份、完整 joint、反馈与一次消费；本审阅不把纯结构计算当成 owner admission。

原零权重拒绝对应有限 softmax logits 的严格正假设；不应把该限制误说成所有连续混合族在零权重时都失去绝对连续性。这里的有界参考未宣称覆盖那一更广参数域。原活动源码、门槛和结果保持不变。
