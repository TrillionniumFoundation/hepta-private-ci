# q147 固定过滤教师坐标盒：独立数学与内核静审

只读 source_review_v1 中三份冻结快照，没有导入目标模块、打开实际参数/H/动作数组、遍历实际支撑或调用求解器。此审阅不是完整一次控制器/资源/原producer准入的批准。

结论：在所声明的线性代理、固定教师及 own-law 支撑范围内，未发现数学阻断。

1. MUTABLE 的实际顺序是各 Continuation 行48个W字加该行bias，共3×49；PROTECTED恰为第四行48字及第四bias。affine_state按49块映射，独立核查函数按原48行/192+bias地址重建，二者布局一致。
2. first-index赢家对较早合法竞争动作必须严格大于，对较晚竞争动作只需大于等于。比较行A=v_a−v_t、b=b_t−b_a−margin的符号正确。固定2^-40仅对较早动作是充分强化，可能排除原严格可行的小间隔点；文稿已明说不能据浮点infeasible、超时、或强化族失败证明原网络不可能。
3. 基线Continuation以实际参数字和H字作精确实数dot，而保护终点取原producer保存字；这是明确混合代理。它没有把已舍入的父Q加上精确delta当成完整网络。最后仍必须用独立原producer逐支撑核teacher与保护Q。
4. 对0≤u≤1，逐坐标theta0+d*u在两个可表示端点之间；RN-even单调，保存word仍在相同闭区间。serialize用Fraction形成绝对参数后一次转float，u=0/1及d=0采用原字分支；verify_box再次以保存字核坐标段、实际平方半径、49保护字。数学保证正确；代码不以它替代实际检查。mutable ±0特殊情形d=0保持父字也合理。
5. w_j=d_j²/||d||²是固定保留方向目标，不是收益或NDU。对Au≤b和盒约束，任何y≥0都给上界yᵀb+Σmax(0,w−Aᵀy)；retention_dual_upper_bound符号正确。由被缩放/浮点矩阵求得的乘子若要解释为原约束乘子，必须先按行scale换回；当前三份源码本身没有执行该换算或声称已给实际gap。
6. positive_support从根0沿固定教师合法动作的精确p>0边遍历，三分支完整行先核非负、前向DAG及精确sum=1；零边不加入支持。重复child不重复扩展，仍保留边计数。terminal0/4/5不扩展。121是失败门而不是截断后宣称完整；actual schema/完整input pins还必须由外层负责。
7. 保存后的实际producer在完整教师正支撑上的动作一致，加上相同图、即时费用、终端支付核，足以按路径归纳得到完整history分布与PMF一致。同state由不同fee历史合流不破坏这个结论，因为复用的是完整策略与路径费用，而不是丢掉fee重新构造单一回报。保证不覆盖own零边但真实law正边，也不覆盖新world或independent law。

需在最终封套继续保留：原147参考与预算从绑定原字重建；全部比较包括无变量的常数行；浮点返回不能clip到盒再冒充原求解；严格区间/序列化精确检查与实际BLAS门分别保存；同一177总体CVaR改善不等于每world都改善，教师原17个world风险退化不会因压缩自动消失。

| 已审快照 | bytes | SHA256 |
|---|---:|---|
| MATHEMATICS_AND_SCOPE_ZH.md |10028|84b504bed494d96477c00dcf03f1652af15e56a0e912ffb3c3eaf9f6688e74da|
| teacher_geometry.py |7475|05a9c7bb20836e55fb58a02e25cc33073701ced5801c6a83f5370442008fe4b6|
| teacher_support.py |3106|15d2d500b4b0c5c1b14f992530786c5e49c93030175a645f0068f12c24249156|

0新增模型/DP/PMF/支撑计算/LP/训练；后续source变化必须另绑，不能以此短审替代完整封套审阅。
