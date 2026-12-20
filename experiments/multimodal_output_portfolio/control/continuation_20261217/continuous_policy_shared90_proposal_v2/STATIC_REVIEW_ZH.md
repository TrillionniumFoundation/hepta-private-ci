# v2静态审阅

本件不执行候选源码、AST、compile、import、solver或模型。原v1实跑为已知exit1资源限额前缀，所有3件原字节读取并记录于V1_PREFIX_PINS.json；没有以未知状态重启原作业。

源码新增范围仅为batch kernel、固定6对scalar reference及必要计数/命名。元数据纯文本比较e50d1d核以下原函数与v1完全相同：catalogue、admit、domain_exact、radial_domain_repair、numeric_head、hexagon_numeric、gradient_check、optimize、nearest_integer_even、rne32、exact_lift、project115、endpoint_menu、limits；前5562字节local reference也逐字相等。此比较不执行代码，也不自动证明新增kernel正确。

静态逐项核对：
- 73叶J的两个列位置与原physical_law同一root/child/action/chance；STOP的root导数1、child导数0。
- J为8×73×45；influence为8×4×73；矩阵乘法逐context产生8×4×45。D的softmax中心化按action轴，shared state contraction按9节点轴，五动作18系数排列与原优化器一致。
- 56group按原6×9+1×18完整partition补零；global group、slot、root局部group独立索引。根仍8contexts各自的8个child，不混成额外跨输入utility层。
- batch inverse仍max96，保持rhs/a和必要nextafter high、逐lane等值/邻点停止及最小残差端点选择。中心方差不变，未换Newton/近似解。
- direct normalized-weight derivative的安全正分母界在每batch检查；独立原scalar frexp算法保留在6固定对照。
- 固定微扰为seed_j+(((7j+3)%11)−5)/4096，两个点×原3profile，无按结果新增或删除case；原8方向记录、两次80iter与全部27最终F32head不动。
- 新reference逐项比较64局部值、90梯度、54约束及4860Jacobian项；所有误差记录真实运行后才生成。容差仅用于数值实现一致性，不是quality余量。
- 同原25CPU/40wall、单核nice15、512MiB、1MiB/file、4MiB总输出；新增12reference cohorts计入原900/57600上限，不是预算外预热。
- source主终态进一步核scalar/batch完整计数；local_float_calls的legacy名称在receipt明确按逻辑R-node值计数，batch Python调用和midpoint实际工作另列。
- 原real、F32参数、实际Torch及probability execution law仍分开；没有已证新lower，全部旧strict bound保留。

SOURCE_EXACT_DELTA.patch为v1正常文件字节到新文件的完整文本差异。只有ROOT全文审后的一次新命名空间执行、完整10产物与正常终态才能证明本菜单完整；静态文档不能证明已加速或已通过。
