# R372 Nonlocal / Reset v1 — SOURCE_ONLY

## 科学内容

本包补充 local HJB consistency 的一个真正非局部版本：regular 增量为 sqrt(delta) 量级，而有限跳跃 payoff 差 d_k 保持 O(1)、名义概率为 delta lambda_k。概率 simplex NDU 的极限内层优化同时包含 diffusion drift 对手 u 与非负 jump intensities eta。

原未截断 NDU 允许的 eta* 可能为负，因此 rare jumps 不会因 delta->0 自动恢复原公式。本文给完整紧性、liminf、包括能量边界和 eta=0 的 recovery，以及 stencil 到欧式 u 的投影证明。

另给有限 prefix closed operator：唯一 s 满足
s²(1+||z||²)+sum lambda min(s d,1)²=beta²。
按正 d 的 1/d 阈值排序和等值分组，前缀精确决定 active set，最后至多一次 sqrt interval，零 scalar-root bisection。value、z/d/lambda/beta 一阶导数均有可靠有理区间。一般 C1 非 C2，不能把一个 AD Hessian 当作整段界。

## 当前状态

只有源码全文检查、AST 和冻结身份。新风险菜单未执行；计划数不能当作实际通过数。主任务 Root 负责全文审阅、正常资源 owner 与唯一实际执行。旧 40/52 saved results、其已完成独立审计和原 v2 源不修改。

## 完整文件

- NONLOCAL_RESET_CONSISTENCY_ZH.md：N1–N12，完整 convergence-of-one-step-operator 证明、两个 active 例、有限步长率、h/cost 次序与真实 first-passage 缺口。
- JUMP_HAMILTONIAN_CLOSED_FORM_ZH.md：C1–C8，严格唯一、prefix、tie、全部一阶 credit、C1 非 C2 与 interval/HIA 接口。
- probability_interval_v2.py：原样复用已审核源码，7557 B / SHA256 97ac934fe3d3b5e9e3f1b58a27cf881d312a710dc2d9995f1931448a6faedafc。原 solver 算法、旧菜单和旧 actual 均不改；本包是独立的新菜单。
- jump_hamiltonian.py：新增 closed limit operator。允许有限多 jump 和向量 z；拒绝未删除的零强度，beta=0 单列为均值。只使用标准库 Fraction/isqrt。
- nonlocal_checks.py：本次 1D、两个 regular 分支、至多一个 finite jump 的固定 finite-delta fixture；另检查多跳 closed-operator tie、负 d、beta=0 和 irrational s。
- MENU_SPEC.json：所有 k、family、closed witnesses、负对照、精度和计划工作数。
- QUALIFY_NONLOCAL_MENU.py：唯一新实验入口，保存每个 started/returned/qualified 的状态与原始 result；失败和 source identity 分开记录。
- SOURCE_FREEZE.json：完整源和 spec 身份，须作为外部 SHA256 传入入口。

## 固定待执行工作

delta=4^(-k)、sqrt(delta)=2^(-k)，k=1,...,12，三族共 36 次新有限风险调用：

1. beta1、lambda7/16、d4、z0，limit=1/4。
2. 同一 jump、z3/4，limit=1/16、u=-9/20、eta0。
3. 删除 jump 的 z3/4 local 对照，limit=-1/4。

root_bits=80、sqrt_bits=112、maximum_iterations=512。另有 9 次 finite-prefix Hamiltonian 调用、8 次非法合同拒绝。冻结源码中预定数学检查总数为 516；实际完成后才记录通过数。

原 v2 solver 文件不变。入口仅把其 sqrt_interval 绑定到透明计数 wrapper，参数和返回值不变；这一 instrumentation 已在新入口源码中明确。计划 solver sqrt enclosure 72 次，closed-operator enclosure 6 次，closed root bisection 0。真正的 v2 bisection 总步数由返回原件记录，不预填；若异常中断，partial work unknown 标志保留。

有限步长的 original value 符号有一个必保例外：reset_zero_k01 为正，尽管其 original optimum jump probability 为负；reset_zero 的后11步与 reset_diffusion 全部12步为负。不能把 limit 的负值复制到所有 finite rows。

数学检查包括 nominal normalization、E[Y²]-mean²、完整 chi/step 与 regular mass 补偿、sqrt 平方 enclosure、jump active face、有限解析 value/drift、整段一侧率，以及 closed value/gradient/tie witnesses。风险、概率 law、计算状态和模型语义资格不混同。

## 正常一次执行接口

先核完整 SOURCE_FREEZE，使用正常 owner 的已验证 Python：

    python -I -S -B QUALIFY_NONLOCAL_MENU.py \
      --freeze-sha256 ACTUAL_FROZEN_SHA256 \
      --output /absolute/path/to/new_output_directory \
      --execute-frozen-menu

无需外部数据、模型、GPU、新依赖或安装。建议沿用已授权有限算术 owner 的 wall60秒 / CPU45秒 / 768MiB / 单文件4MiB / 总产物12MiB 门；本包不提高 gate。owner 应预存解释器与源身份、以普通文件保留 stdout/stderr，并保留完整失败回执。不能重用已有 output 路径后覆盖原件。

入口 source before/after 全读核同，RESULT create-only、fsync、全文读回；primary/integrity/final-write 错误分别保留并发有界 stdout 摘要。source-only 包不会自行运行或调度任何任务。

## HIA lowering 与实际模型的边界

该 closed primitive 适合显式 finite control flow：正 d 排序/等值分组、精确 threshold 比较、累计 lambda/lambda*d/lambda*d²、一次 sqrt enclosure、interval value/gradient。浮点 lowering 必须有可靠比较/舍入区间；不能用一个不确定比较随意固定 active set。此包不是现有 canonical HIA compiler 已通过该算子的声明。

这里的 lambda 是外生模型的 nominal jump intensity；u/eta 是风险对手。真实 controller/encoder 的 law、reset map 和费用参数的完整链式仍须接合，不省掉 lambda credit 或 d=phi(reset)-phi0 的 reset derivative。beta 是定义偏好，不作为免费提升目标的变量学到0。

真实 HCSN first-passage 可能在靠近 guard 时有 O(1) 单步事件概率，不满足统一 delta*lambda。事件时间、age/belief、完整 reset state、边界、预算和 nonlocal viscosity comparison 尚须从实际模型另证。本包证明的是 operator consistency 及其可审解析实现，不声称 full HCSN、全模态语义质量或完整训练收敛。
