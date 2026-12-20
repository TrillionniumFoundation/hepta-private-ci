# 固定 profile 的节点 reward-rate 桥：实现与唯一验收

## 状态和不变原件

本目录按 ndu_running_reward_adjoint_design_v1 实现新接口。目前未执行、import、AST/compile、Torch、H或训练；ROOT是唯一launcher。

原recursive_ndu_adjoint.py保持8999B / SHA25d681e27beee037425d150c673ba8d55958024747765be8e7d212cdb7737b71。原neural_ndu_bridge.py保持8779B / SHAd4afc85ea18350bbc712fe5e8224efa8369e6b99da2a29a084f77c4a9262e9e6。新目录中的复制件也逐字相同，原文件与复制件均进入执行前后身份检查。

FIXED_MENU.original.json保留原设计菜单11659B / SHA7537b0a6e5eac59a8aae6abecb8664ce188b2ce0c2a9abcaad11ca4f51953ce7及历史状态，不改写为已执行记录。主实现running_reward_bridge.py另有独立身份。

## 接口与公式

evaluate_with_reward_rates(spec, terminal_values, edge_weights, node_reward_rates)返回独立RewardBoundValue，严格只有value、terminal_gradient、edge_weight_gradient、reward_rate_gradient、max_implicit_residual五个字段。没有profile_gradient。

terminal顺序沿spec.terminals；edge沿branches再children；rate沿spec.branches，包括不可达节点的有限占位。rate是节点当前条件下确定的效用/时间，阶段效用rho=profile.dt*rate。profile和拓扑固定，不学习h、alpha、beta、cubic。

可达节点直接计算
z=h*r+mean-alpha*variance，a=1+h*beta，b=h*cubic，
并解a*U+b*U³=z。实际z须有限且在[0,a+b]；越域ValueError，不clip。不能加到旧输出，也不能先平移child后调用旧[0,1]检查。

所有导数在新的U处用D=a+3*b*U²计算：
dU/dr=h/D；
dU/dx_i=p_i*(1-2*alpha*(x_i-mean))/D；
dU/dw_i=A_i/(Z*D)，
A_i=(x_i-mean)-alpha*((x_i-mean)²-variance)。

反向拓扑对每次child使用累加adjoint，重复边也累加；节点rate cotangent为lambda*h/D。仅root可达图求值和检查RHS；所有输入scalar、全部profile及各分支正且有限raw mass先检查。不可达梯度严格为0。

contract_shared_parameters_with_reward_rates接收terminal、raw-weight和reward-rate三组Jacobian；列须是同一个theta顺序。没有节点私有theta替换，也不漏掉reward与encoder/flow/policy共享的参数链。

## 数值域

继承原Profile.validate：alpha∈[0,1/2]，beta/cubic/dt各在[0,1e6]。所以a≥1、b≤1e12，3*b不会溢出。正cubic根用high=min(1,z/a)，必要时一个nextafter后核上括号，最多96次二分。真实根满足high/U≤(a+b)/a≤1+1e12<2^40，因此96次理想收缩覆盖尺度差并达到相对<2^-56。不能移除profile门后沿用此论证。

这仍是binary64 reference，不是严格实数区间证书。浮点域拒绝、underflow/overflow或无法分辨正根不证明真实数学问题不可行；residual也不是严格实数误差界。h=0时rate梯度0；z=0/F(1)给端点，梯度只沿可行方向解释。

实现核h*r、RHS、inverse、局部梯度、adjoint累加和三Jacobian乘积/fsum/最终值有限性；raw-weight除法复用原frexp/ldexp helper。中间乘积溢出可以保守拒绝一个最终本会相消的数学有限梯度，不能把拒绝称为最终梯度无穷。


## 固定验收菜单与独立预期

只运行原8个合法图、5个拒绝图和2个同theta probe，共15次新接口请求。它们由14个unittest对象承载：8个接受用例、5个拒绝用例、1个包含两次probe的比较对象。没有随机调用、训练、额外profile、网格搜索或旧测试重放。

合法例覆盖零/正/负rate、一个解析cubic根、重复DAG child与不可达rate、h=0、RHS两个端点。拒绝例实际构造NaN和正Infinity，而非只比较字符串；另核低/高RHS及rate行数错误。仅在原DAG上的theta=±1/65536各调用一次，使用原解析有理forward公式检查value，并把中心差分同时与纸面5/144及三Jacobian收缩比较。

value与全部cotangent的原绝对容差为2e-12；共享参数中心差分为2e-8。边界不做越域差分。一个合法例没有通过时不能删去它或以其他例替代。两个probe即使其一普通失败也继续尝试另一固定点；资源终止则保留实际前缀。

CASE_RECORDS保留实际结果、解析误差及异常；REQUEST_TRACE记录每个真实入口请求。解析cubic例的F(U)与D(U)由已返回root重建；DAG child值只由固定root方程反推，并明确不是内部trace或额外graph求值。预期有理数来自原冻结推导，不由新实现生成。

## 运行与发布合同

源码与原件pin先核，再import候选。一个ROOT命令承担全部15次请求，原工作预算合计10CPU秒、20wall秒、128MiB、单件1MiB、全输出2MiB，单核nice15。源码导入和全部15次请求都计入工作计时。SIGXCPU/SIGALRM通过KeyboardInterrupt子类中断unittest；不把超时当作可继续消耗菜单的普通失败。

hard CPU上限12秒、工作结束后4秒sealing专门用于封存已有结果和重新读原件；这段不调用图、不训练、不新增probe。若工作超过10/20即使后来封存完成也只能报INCOMPLETE_OR_FAILED。输出正常形状为7件；失败可能只有此前已写出的前缀，不能补造正常产物。actual_one必须不存在，唯一执行不覆盖或自动重试。

正常验收要求：14个test对象全部正常、无skip；实际15请求=10返回+5准确ValueError；8合法通过、2probe返回、1次三Jacobian收缩；所有前后输入原字不变；无Torch；工作未超原预算。退出0和COMPLETE必须同时成立，ROOT还须独立验收完整字节，静态交付自身不含成功结果。

## 已审范围与未闭合事项

独立peer全文审阅新293行模块、设计理论、原core及固定菜单；旧桥只读GraphSpec相关1–96行。报告Git d61cb38012ed4bb913463cd3abe05f975772c73c明确未审测试/runner、未执行。其关于无界cubic的条件式担忧在读取原1e6 profile门后撤回，完整纠正保留，模块没有因此修改。

节点rate在当前条件下确定；若reward取决于随机edge/mark，则风险还含-2*alpha*h*Cov(X,R)-alpha*h²*Var(R)，不能以本接口的E[R]替代。profile/拓扑学习、高阶梯度、Torch训练、真实encoder/flow/decoder接线、F32/序列化目标梯度、原质量约束及全局最优均未由本小菜单验收。

预算状态耗费与偏好中的效用成本可以同时存在；需要避免的是同一utility成本在阶段rate和已扣净成本的terminal payoff中重复入账。调用者仍须证明同theta列序、原观察信息与真实reward来源；shape检查不能证明这些建模语义。
