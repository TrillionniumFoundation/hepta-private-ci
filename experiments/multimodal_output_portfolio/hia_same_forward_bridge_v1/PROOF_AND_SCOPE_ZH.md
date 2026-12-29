# 同一 forward 的 moment-NDU 混合原生桥：语义、证明与边界

状态为 **SOURCE_ONLY**。本包没有运行 H、候选 import、编译器、根求解、局部 VJP、模型或本文的八节点菜单。实际资格仅来自 `authority/` 原封存的父件：三叶 96 次、division 118 次。它们不自动证明本桥或完整模型。

## 1. 对象与真实输入边界

一个节点保留完整、固定顺序的 `(p_i,Y_i)`、`k,Delta,rho,lambda,beta,M`，且对应一个真实公共历史、已发生 action/cost 与真实 clock receipt、完整参数快照 receipt、law 来源与所有 child forward ID。receipt 保存原 bytes，不只有摘要或 fixture 名称；全部数值保存 binary64 u64 words。`known_conditional_law` 与 `frozen_prediction_detached` 是明确不同的调用角色。

`NodeOwner.forward` 自己从这些值准备 moments 并执行有界混合根求解，得到私有 `_ForwardTape`。它不会接受调用者给出的根或“这个 fixture 已 forward”的名字。只有正常完成最终 checkpoint 和持久完成事件后才注册并发布 tape。`backward` 要求同 owner、相同对象、未消费、预期 content ID 相同，并重核输入、公开上下文、参数、source/session、保存 moments/root 的完整 word 身份。JSON 导出不能再当作 tape 导入。Python 私有属性是同进程可信代码的接口纪律，不是抵抗任意反射/内存修改的安全边界。

`owned_node` 的 continuation 必须逐 word 等于本 owner 之前实际发布的子节点值，子节点 record 重核且参数快照 bytes 与父节点完全相同。`external_terminal` 的 ID 必须绑定本次终端 receipt 的完整 bytes 与实际 Y word。子节点同名、相同数值而身份不同，或参数快照不同，都不能替代原节点。

这些检查证明本次内容与执行接合，不能证明外部 receipt 的真实性、law 的统计校准、行动合法性、公共可测性或物理费用。应用仍须由实际数据/任务 owner 准入；不能把 hidden source/mark 放进公开选择键，不能免费改 clock/preferences 标签。固定资格菜单的 receipts 明写 synthetic，不能包装成真实模型训练证据。

## 2. 固定实数模型

数学假设为完整概率 law `p_i>=0, sum p_i=1`，`Y_i in [-M,0]`，`Delta,M>0`，`0<=lambda<rho`，`beta>=0`、`beta M<=1`、`k<=0`。接口保留父 helper 的有限域 `Delta,M in [1e-8,1e6]`、`rho<=1e6` 和原 mass 浮点观察容差 `1e-12`，不重归一化。观察容差不等同精确概率公理。

令

\[
 m=\sum_i p_iY_i,\quad v=\sum_i p_i(Y_i-m)^2,\quad
 S=\sqrt{1+v/\Delta},\quad R=\beta\Delta(S-1)=\frac{\beta v}{S+1}.
\]

这是完整联合 law 的中心二阶矩。没有把原相关事件独立化、删除零概率 atom、去掉协方差来源或只读对角摘要。

\[
 a=1+\Delta\rho,\quad b=\Delta\lambda,\quad
 H(V)=aV+b\log\cosh V=m-R+k,
 \quad h'=a+b\tanh V\ge a-b=1+\Delta(\rho-\lambda)>0.
\]

故实数根唯一；因为 rhs 非正，根非正。任意很负的 k 不保证根仍在 `[-M,0]`，实现必须在实际根返回后核该门，不能把它假定为自动成立。

## 3. 完整局部导数

固定公共 partition/support，令进入该节点的 cotangent 为 `c`，`q=c/h'`。定义

\[
 W_i=p_i\left(1-\frac{\beta(Y_i-m)}S\right),\qquad
 B_i=Y_i-\frac{\beta(Y_i-m)^2}{2S},\qquad \bar B=\sum_i p_i B_i.
\]

因为 `Y_i-m<=M`、`S>=1`、`beta M<=1`，所以 `W_i>=0`。这只是上述精确 law 下的数学结论；浮点实现仍核实际有限性与负权重，不隐藏拒绝。

\[
 \bar Y_i=qW_i,\quad \bar p_i=qB_i\ \text{(simplex tangent)},\quad
 \bar\ell_i=(q p_i)(B_i-\bar B),\quad \bar k=q.
\]

其中 `ell_i` 在这一行指 law logits，不是 logcosh witness。概率坐标导数只对 `sum dp_i=0` 的切向变化有意义；logit 公式已做相应 softmax 投影。

零质量 atom 保留在完整 law 中；概率边界处只解释可行方向，不能虚构负概率扰动。含零概率时 logit 公式是 softmax 边界延拓/极限，不声称存在产生精确零概率的有限 logits。

\[
 \bar\Delta=q\left[-\rho V-\lambda\log\cosh V-
                  \frac{\beta(S-1)^2}{2S}\right],
\]
\[
 \bar\rho=(-q\Delta)V,\qquad
 \bar\lambda=(-q\Delta)\log\cosh V,\qquad
 \bar\beta=(-q\Delta)(S-1).
\]

Delta 项使用 `d[Delta(S-1)]/dDelta=(S-1)^2/(2S)`（固定 v）。law 项来自 `dv=sum_i dp_i(Y_i-m)^2` 在单位质量切空间上的恒等式；continuation 项保留 mean 的依赖。不可把 p 当固定后再称得到了真实共同 theta 的总梯度。

`k=Delta*r` 时上游还须加 `r*bar_k` 到 Delta 和 `Delta*bar_k` 到 r；`k=-cost` 的同一费用只扣一次、只沿其实际表达式求导一次。跨 child/shared theta 的贡献相加，不在本桥任意取平均。控制/停时/隐 posterior 的 law 或移动边界导数没有因这一局部公式自动消失。

## 4. 实际 mixed-native 算序

冻结父 `scalar_control.py::implicit_root` 的 bracket、65 次上限、残差阈值与 Newton/bisection 控制顺序被逐项保留。新 `root_loop.py` 的每轮先算 host logcosh witness，再调用实际 residual 叶并保留完整返回；残差通过时立即返回，不再为这个成功 value 调 tanh、slope 或 division。残差未过且轮次小于64时，才准备 host tanh、调用 slope、调用直接 division，之后按原 host subtraction/bracket 规则选下一点。

因此 `residual -> convergence/limit -> slope -> division` 是本桥新执行逻辑，而不是从原局部 `moment_partials.node_vjp` 推断来的资格。后者本身先计算 slope 再验 residual；它只作为未来对照，不能给本桥调用顺序背书。原 residual 与 slope 没有融合。

成功根的 backward 不重解根。它重核私有 tape，实际调用一次 slope 和一次 `seed/h'` 的直接 DIVSD 叶，再用 scale7 完成原乘法括号顺序：logit 用 `(q*p_i)*(B_i-Bbar)` 两级，不改写为一次 `q*(p_i*(...))`；rho/lambda/beta 保留 `(-q*Delta)*...`。padding 七槽也全检查，返回只取实际 channels。

host 仍承担完整 moments、sqrt、logcosh、tanh、初始 bracket 两个除法、减法/二分、导数 numerator、seed 汇总与验证。现有 Python/libm 是明确的 witness/参考路径，**不是 HIA 超越函数实现**。三个旧叶与 division 的 u64 ABI、finite/refusal/canary/MXCSR 资格只覆盖它们实际菜单；本包不提升 official/issued profile，不声称完整 native solver 或形式化 FP64 refinement。

## 5. 舍入与数值资格的准确含义

进入 host arithmetic 前设置 RNE、无 FTZ/DAZ；离开时还原完整 caller MXCSR。每次 HIA 调用前后记录完整 MXCSR，无日志/浮点运算夹在两次读与 native entry 间。已有 ELF 自己恢复该 word。原生输入/输出是完整 u64，不截成 u32。输入为只读映射，输出在独立映射；每页全部 bytes 用可逆 fill/64B blocks 保留，正常拒绝要求整输出页不变，成功只允许指定输出区变化。

逐叶结果与 host 按同一括号算出的 F64 words 精确对照，原始期望 words 与实际 receipt 都先保留。根对照是同一父原函数、同一 a/b/rhs、同一 RNE 环境的 value/residual words 和迭代数相同。另一份局部 VJP 的 logcosh 实现不同，故只用预声明的 `2^-38*(1+max(abs(a),abs(b)))` 观察容差；这不是误差包络证明。导数是给定实数模型在观测 binary64 参数/近似根处的局部表达式，不是离散 round-to-nearest 程序的导数证书。

## 6. 同 forward 图、训练接口与七参数边界

固定菜单先 forward 八节点，其中 N03 的两个 Y 真正来自 N01/N02 的同 owner tapes。backward 反拓扑，各 child 的 seed 是预声明输出 seed 与实际父 continuation partial 的固定顺序之和；singleton 保留原 signed zero，多项使用 host fsum。每个 tape 仅消费一次。八个独立参数路径的 contributions 全部保留，不凭相同 field 名就冒称是同一个 theta。

可选 `torch_port.py` 返回 `NodeTensor(value,forward_id)`。它从真实 CPU float64 tensor 拷贝一次，保存原 tensor 的 PyTorch version counter，并让同一次 forward 的私有 tape 进入一次 first-order backward；父 caller 可用返回 ID 构造 owned-child context。它没有在本菜单 import/运行，不能称 PyTorch qualification。

对于原七参数 profile，dt 对接 Delta，discount 对接 rho，utility_curvature 对接 lambda，risk_weight 对接 beta；budget、deadline_probability、service_cost 以及其他前述参数还可同时影响原有的 p、Y、k、clock、合法 action 与 threshold。完整上游必须保留实际表达式与 total chain rule。此桥没有重新实现 optimizer/threshold，也没有把七参数都伪装成五个独立 driver。

`frozen_prediction_detached` 的 law tangent/logit 数值仅留诊断，公开 operative 字段为 None；`Y` 及驱动的导数仍可传播。未知世界 law 应走真实 proper-score/数据准入方案，不能用“增大期望效用”的 law partial 来奖励虚报成功概率。共同参数可实现性、argmax/tie/selection boundary、动态费用和 public filtration 仍是上游责任。

## 7. 同账户、首错与输出资格

生产构造器接收原 caller 的 `charge/checkpoint/reject` 端口，不创建 per-node counter。每个操作在有界扫描/复制/原生调用前预收声明结构单位，成功 charge 立即镜像；真实端口仍是权威。precharge、callback、返回后的比较/日志/检查失败都会将本 owner 与共享端口置拒绝状态。所有步骤先保留 pending，原生返回完整 receipt 在后验 checkpoint 前已放进 attempt；失败不 publish 本行。清理错误与 primary 分开，不能覆盖首错。

本实际端口限单线程、独占同步调用；当前资格不覆盖多个 owner 并发使用同一 NativeLeaves、并行 autograd 或跨线程 MXCSR。私有 tape、retained buffer 和 loader 句柄在整个调用期间必须存活。

有限资格使用一个明确新建的 `QualificationWork`（200M/同一个绝对 deadline），不是旧 Rust EpisodeCounter 的冒名实例。要进真实 Rust/训练 owner，仍须由实际端口 adapter 接上该原账户；本包不凭 Python mock 宣称跨语言账户已资格。

SIGKILL/segfault/外层 H 截断不能承诺最终 JSON；承诺范围仅是已 fsync 的 intent/完整 prefix。原 key 不重放、不自动 retry，不因失败删菜单、扩预算或替换 ELF。程序失败仍回收已完成 nodes、native rows、reference intents/returns、27 contract 的已完成前缀。

## 8. 最小后继与目前未关闭的边界

Root 审后可一次执行本包冻结的新八节点菜单；它不重放旧96/118或旧局部147节点75FD菜单，不调用模型、Torch、compiler/assembler/emitter。若成功，可声称这些固定实际节点的 mixed-native forward/backward 接合通过。

之后仍须分别准入：真实 public/data/parameter receipt 来源、Python 训练 adapter 的实际同 forward 调用、Rust 原账户 adapter、七参数上游完整 chain rule 与合法控制边界，以及真正 native sqrt/logcosh/tanh/完整 root loop。不能由本桥有限结果提前宣称全模型训练、策略改进、heldout 收益或 issued catalog refinement。
