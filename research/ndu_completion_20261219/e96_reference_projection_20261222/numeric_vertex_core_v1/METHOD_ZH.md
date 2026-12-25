# 有限数值 proposal 与原有理矩阵独立界（SOURCE ONLY）

## 1. 对实际失败的回应

原 exact dictionary 的真实 H 为 1a2a8a6c9c0-d253-1db2b，exit 1；原件保持，已由 Root 发布 ba37f2373f561dc9b048886774364f395dd35c3e。第一 seed 的第三个字典在 pivot 168 的乘法产生 33504 位被检查 Fraction，超过 32768 返回帽；累计 711 个完成 pivots、3607729 attempted / 3607728 returned。33504 包括被拒绝值，不能叫成功返回最大位数。该失败不证明原几何不可行，其他 seed 和所有独立 checker 尚未运行。

本核不升位数帽、不恢复旧字典、不重放原 key。消元只形成 binary64 proposal；独立验证不进行矩阵消元，不构造高阶有理逆。原输入、原 epsilon=1/512、eta=5、512 IDs、96 列顺序、全部 2048 行、uniform-root g 和 infinity box 完全保留。后续物理半径仍 1/16，t=2^-k、k=0..7。本包尚未 import、调用、形成候选或执行 LP。

## 2. 闭问题、严格见证及有限数值过程

闭问题为 P=max g·z，Hz<=0，Rz>=0，||z||inf<=1，其中 H1536 行，R512 行。严格准入另要求每个 R_i·z>0 且 g·z>0。严格域可能不取得最大值；本文 P 始终表示闭问题最大值。严格见证的值也是严格域 supremum 的下界。

numeric_vertex_proposal 的 uniform_root 模式保持这个主目标；按各原行和 g 的最大绝对系数选正的 2 的幂缩放，仅用于浮点提议。每行最大缩放绝对系数 <=1。split z=y-w，0<=y,w<=1 与原 infinity box 等价，没有 L1 或均值等式。数值字典选最大正 reduced cost 和有界比值门，逐轮扫描全部数值行，按固定组/原序加入最多四条新违约行；最多 32 轮、256 活跃原行、4096 pivots。数值容差只影响 proposal。浮点 false positive、退化、循环、欠精度、cap 都不能给出精确可行/最优声明。

strict_interior 是单独充分性辅助：对所有非零 H 要求 -scaled(H_i)·z>=kappa，对所有 R 及 g 要求 scaled(R_i)·z>=kappa、scaled(g)·z>=kappa，0<=kappa<=96。原零 H 行不参与这个较强 margin 目标，但独立 checker 仍扫描它。这个辅助的零值或失败不能排除原 H<=0、R>0 的方向；特别 H=e1 与 H=-e1 强制 z1=0，而 g=R=e2 的严格根方向仍存在。

本机固定 NumPy 2.3.5 运行库可复用；在原 venv 两个固定入口只读查明 SciPy/highspy 不存在，因此本核没有静默新增库。无安装、联网、Torch 或模型依赖。具体来源闭包须由下一薄入口沿原 owner/runtime 门固定。

## 3. 独立逐行证明避免共同分母增长

dyadic_vertex_check 不导入 NumPy 或 numerical proposal。它重新读取原 2049 records，以原 admission 检查顺序、IDs、epsilon/eta、符号与尺度。浮点输出仅作为不可信字值，float.fromhex 后用 Fraction.from_float 得到精确 dyadic z；整盒以原有理数检查。

对每个原精确乘积 a_j z_j，取 P=160，构造 l=floor(2^P a_j z_j)/2^P、u=ceil(2^P a_j z_j)/2^P。floor/ceil 是整数 divmod，不使用浮点比较或容差。逐坐标累加 l/u，得到原精确点积的有理包含区间。所有 1536 hard 行只在 upper<=0 时证明满足，全部 512 root 行只在 lower>0 时证明严格正，uniform g 同样 lower>0。区间跨零是未证实，绝不容差化通过；实际恰零的 hard 行可能因外包宽度而未证实。这是原行不等式的严格数学充分验证，不宣称返回每个精确点积的唯一有理数值。

不对原源行作舍入替换；仅对它们与精确 dyadic 点的乘积做向外包含。P=160 固定，不根据结果增加精度。原帽内无法完成、或不能分离符号，保留 unresolved/未证实；不能把它改成几何不可行。

## 4. 任意非负 dual 的原单位上界

对任意精确 lambda>=0、nu>=0，v=g-H^T lambda+R^T nu。可行 z 满足 g·z<=v·z<=||v||1。因此数值 primary 的 multipliers 先映回原单位：若 g、行分别乘 2^-eg、2^-ei，则 mu_original=mu_scaled*2^(eg-ei)。将该浮点结果取非负部并记录精确 binary64 字值；它不必是最优 dual。若这一步非有限，明确记录后使用零 multipliers，其上界仍有效，不能掩盖数值转换事件。

独立核不相信映射或 solver 状态：仅要求保存 multiplier 精确非负、索引有序且来自全部原行。对 v 各坐标做同样整数包含，取每坐标 max(abs(lower),abs(upper)) 后相加，得 U>=||v||1>=P。非零 sparse dual 最多 256 项，其余显式为零。得到严格可行 z 后，L=点积下界满足 0<L<=g·z<=P<=U；U-L 是保守 optimality gap 上界，非零 gap 不称 exact optimum。只有 L=U 才由夹逼得到闭问题精确最优。U=0 结合零方向可行证明闭问题 P=0；数值 solver 的“最优”标签不能替代这些关系。

## 5. 主目标提议与安全 dyadic 修复

先独立核 primary、interior 两点，原始所有负项索引/极值保留。primary 已严格合格就用它；否则只有 interior 已严格合格才允许修复。若 primary 的 uniform 下界未超过 interior 的上界，直接保留 interior，不声称提升其目标。

将 hard 的 -upper、root/uniform 的 lower 视为逐行非负/正裕量。沿 z(alpha)=(1-alpha)zI+alpha zP，逐行的同一线性组合是有效单侧界；负的 primary 裕量给 alpha<=a/(a-b)。取全部行和 1 的最小限制，再取严格低于该限制的最大 2^-20 网格点（限制为零时 alpha=0）。这不是新的物理半径或 t 网格。

该点由原两个字值精确 dyadic 组合，仍在 infinity box。独立核再次完整扫描其 2048 原行；只有完整满足才使用。若新外包仍不分离，按预声明保留已核 interior，不调精度/目标。最多三次完整候选扫描。这里只给有限可行见证和上界，不宣称辅助 margin 最优等于 root 最优、也不宣称连续严格域最大值取得。

## 6. 明确有限位数界

原 admission 每个原系数分子/分母<=16384 bits。binary64 multiplier 的分子<=1024 bits、分母<=1075 bits；盒内 binary64 坐标分母<=1075 bits。2^-20 混合使坐标分子/分母<=1095 bits。单个原系数乘这些 dyadic 的返回 Fraction 因而至多 17479 bits；其分子左移160后至多17639 bits。

乘积区间共用2^160网格。96项行和、最多256项 dual 坐标和、96坐标绝对和的幅度只增加有限的7/8/7位；保守地所有已登记返回 Fraction 和直接检查整数均<18000 bits，低于原32768帽。修复的同网格差与比值也<18000 bits。正的行2幂缩放分子/分母至多32768位。这些界不把 Fraction 内部临时整数、GCD、Python分配、机器FLOPs说成逐项已登记；真实wall/RAM门仍须由原外围执行。

每次独立核最多3*(2049*96)=590112个候选乘积，加96个g起始项及256*96个dual项，共<=614784个包含乘积。每个点积项1乘+两个add（各2 sub）共5个原登记标量操作；加修复、dual和汇总，保守<4000000个登记标量操作。仍由原 Work 的 700000000 帽兜底，原始 parser500000和32768位帽不变。新整数shift/divmod另计，绝不与旧费用合并成“精确硬件算力”。

## 7. 后继实际合同与未闭合部分

本包只给三个可调用纯核心；有限资格及下一薄入口独立提交，未授权执行。下一实际使用原三 gzip 和同一 admission；保存每个数值输出后全文读取，再交不导入数值求解器的核。源/数据/runtime 首末身份、真实deadline/双EOF和完整输出沿已有 owner，不新建通用层。

当前仍没有任何实际已准入新方向。若得到 dyadic witness，后继每个 k 必须从同原96 bias 形成 exact target=original+(t/16)z，一次 RN-even、至多一次 inward nextafter；重新核实际存储位移的全部2048行和 full96 g·s/4。硬一阶裕量等于零不能保证任何正有限步；全八槽拒绝合法。原五实际端点门保持不变，其通过也不是 fixed-epsilon 的实际robust通过，后者须用真实保存矩/完整hard向量另核。未知参考→机器/整数q+余项、全动态NDU、共享参数一般化、外部集迁移均未由本核解决。
