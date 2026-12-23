# 原 affine NDU：形成控制候选与有限资格计划

当前 SOURCE ONLY：只读五份固定上游源后实现，仅做 AST/字节清单检查。没有导入候选、构造模型、执行差分或训练。首次资格须经根代理审阅、固定源码发布与真实回读后另行授权。

## 目标、状态与时钟

本候选是原仿射 driver 的有限折扣期望，不使用旧桥的 entropic CE。仍为三 HCSN cell、六观测特征、两标量输出的研究 kernel；不是自然文本/图像解码器。

外层每动作一任务单位，共同结算 T=2；每动作调用一个固定 HCSN 内部步。内部 `body.dt` 原样保留并另报，不宣称等于外层单位或实测秒数。活跃区间常数物理效用费用率 `.05*1.5`（joint）或 `.05*1`（singleton），形成费用率 `.04*nu²/2`。这是从旧动作费用选定的有限费率合同，不是硬件测量或 HCSN 内部控制器的 cost 变量。

记 A=(1-exp(-delta))/delta，delta=0 时取1。joint 回报为 `-A(cost_joint+.04*nu0²/2)+exp(-2delta)*Psi`；sequential 再扣 `exp(-delta)*A(cost1+.04*nu1²/2)`。默认 delta=.12，物理和形成费用分开记录。

旧107参数原名/原形状保留，新增 `formation.weight[3,8]`，总131标量；新默认 `.08*sin(.17+arange(24))` 是预声明确定性起点，不按结果选择。`nu=.4*tanh(W[row]@[six_features,u,1])`，根 joint/先0/先1 用行0/1/2；第二步用行missing+1和实际after-feature、u1。

e=exp(-.35)，k=(1-e)/.35，活跃时 u'=e*u+k*nu。第二段输入在旧反馈上加 `[.05,-.03,.02,.01,-.015]*u1`。状态带clock/u/已释放输出/completed/committed/body state。joint在t1提交后h-gate冻结u、输出和body到T2，零后续形成、费用和生成；sequential在t2提交。这是共同T结算，不是立即提前结算；未增加任意STOP菜单或宣称其最优。

Psi=sigmoid(u)*q0+(1-sigmoid(u))*q1-.2*(y0-y1)^2，qi=1-(yi-target_i)^2，target沿用[.2,-.15]。qi未截断，不引用未证明的[0,1]界。同时保留固定0.5外部质量及扣相同费用的外部回报，内部提升不推出外部改善。

formation_enabled=False不计算形成drive，nu和形成参数梯度为零；u仍按已声明的无输入衰减。特别在u0=0、delta=0且其余参数/反馈/费用一致时，数学上恢复旧beta=0面。对不同F64求和组织只作预定容差比较，不声称逐字节等同。新u0导数是旧桥不存在的额外坐标，不要求为零。

## 完整反向与可证明范围

V=sum(p*R)，根logits cotangent为p*(R-V)，路径权重为p，无CE倾斜。nu是给定动作的确定性控制，无额外动作score。当前actor仍只读取根6维f，不直接接收u0；131参数定义受限策略类和形成控制资格，不声称对全部偏好状态的充分策略类或全局最优。终端Psi_u=sigmoid(u)*(1-sigmoid(u))*(q0-q1)。

先形成bar(nu1)=k*bar(u2)-p*exp(-delta)*A*.04*nu1，再同时传入after-feature、u1和形成行。bar(u1)还含e*bar(u2)及u_embed@bar(next_input)。nu0同样包含费用与后续状态路径；joint提交后不再多乘一次e。两个顺序分支的初态cotangent相加后，root只反传一次；保留原输出反馈、读出、encoder/body全部参数、输入和u0链。

固定支持、局部可微条件下，链式VJP给出此有限仿射期望的导数，固定策略递推等于所列折扣和式，提交后的状态/费用吸收，指定退化面等价。上游VJP是离散模型及收敛点的数学隐式导数，不是有限Picard/浮点舍入分支导数。未证明连续SDE/BSDE全局解、网络全局最优或自然多模态改善。

## 资格计划（脚本尚未实现、尚未执行）

固定ClosedLoop(input_size=5,bins=16,delay_bins=4)，默认131参数。三例(input,u0)：([.2,-.1,.05,.3,-.2],.25)、([-.3,.15,.25,-.1,.05],-.35)、([0,0,0,0,0],0)，无RNG。每例131参数+5输入+u0共137坐标，以h=1e-5和3e-6中心差分，共822比较。另对每cell的boundary、正active支撑内归一化方向、正refractory归一化方向共9个初态方向作同双步长54比较；每次finally恢复。扰动若违反上游域则真实失败，不换case或放宽旧域。

差分统一abs3e-6+rel3e-4*max(abs(analytic),abs(fd))；预先固定，保留逐项误差、方向、端点和solver残差。这是数值资格门而非正确性证明，若根审修改须在首次运行前保留版本差异。三输入再对独立旧实例beta=0与新关闭形成/u0=0/delta=0作概率、输出、回报、旧107参数和输入/初态VJP对照，门abs2e-10+rel2e-8；形成参数梯度逐项等于0，新u0另报。

独立从保存路线重建折扣费用/转移/DPP，核三T2、joint吸收、顺序mask、五形成控制行和输入、非负费用与控制界。所有内外差值保留，不设Full胜Frozen门。预计876差分、1752扰动law前向，加主例3和旧/新退化面各3，共1761完整law前向；这是资格工作量而非单路线latency，构造及内部求解另计。建议单进程600秒，首失败/超时保留且不自动重跑，0 optimizer update。

执行前后固定五上游/新源完整身份及解释器、NumPy/SciPy/mpmath来源；新输出目录保存完整逐项JSONL、trace/梯度/恢复证据、RESULT/MANIFEST、真实外部OS退出和双流。内部passed不得替代真实exit。本轮仅交源码与计划，资格脚本和执行封套另批审阅。
