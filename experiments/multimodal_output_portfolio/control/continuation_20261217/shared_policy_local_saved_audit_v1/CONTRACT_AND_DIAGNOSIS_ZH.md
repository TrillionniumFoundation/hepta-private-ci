# 本地训练负结果：独立保存数据复核与尺度诊断
状态：audit_saved.py 已准备，尚未执行/AST/import；ROOT 是唯一执行者。原训练和五个输出不改。
来源：RESULT caa151cd66208aca502ee5518a07d5f5beb36372664d48b0a0571289fc3cc8a0；
CANDIDATES 434793c67d42ed832ecfb5d127e4b6d0ed69fd4ac83be42db0b5844f0b812417；
TRACE 65738c8092aa2ee89eba7a30160f7c67e676a307cfed519b22aab8e099b3a2b3。
固定原 ZIP 670503B/SHA74b542c371f1ad3b367ecf6a993ad31f0dea77da588ce4361e94298ad9cef88d。
本稿已直接读五 JSON、完整 TRACE 分块和 ZIP schema；下面“保存记录显示”不是未运行 audit 的结果。

## 1. Reader 的封闭范围
九固定文件共 1677573B：五原件、ZIP、冻结 d4d4 科学源、239 行 local entry、local contract。
科学源只作字节来源；不 import/exec/compile/AST，不调用 policy、adjoint、optimizer、exp/log 或模型。
独立从原 73 叶 payload quality、原 mapping 的 32 κ 与 saved counts 重建完整 physical law 和精确质量均值。
核两个 97-point TRACE 的 raw margin/support gates、逐行 dual recurrence、最高可行 iterate/否则 final 的选择、
selected F64 词到 115 F32 词及 SHA、保存 probability F32 词到精确 Fraction Hamilton counts、candidate/final 字段绑定。
核八个保存梯度差值的减法/阈值和 menu；不重新算解析梯度或有限差分目标。
核原 227/192/6144/144 等保存计数与完整 trace 的一致性；不把 reader 计数混作训练调用。
未重算：θ→probability 前向、Adam θ 更新（未保存逐步全梯度）、任何递归目标、真实 Torch 或 codec。
输出是一次 create-only REPORT JSON≤1MiB；原九件前后重读。CPU软10/硬11秒、AS256MiB、alarm20秒。
输入/源码/输出路径与身份由 INPUT/PROCESS 固定；正常终态属于 ROOT 外部收件，不由五 JSON 自证。
Reader 新实际检查数/结果均 null；源码失败只报 reader failure，不能改写原训练历史。

## 2. 当前保存记录的负结果
mean 和 implicit 两组均有 97 个 iterate，全部 numerical infeasible；按原规则选 iteration96 最终诊断。
保存最大 λ：mean=0.0006266950568329932，implicit=0.0006267718160266611。
两组 cap128 均未触及，global gradient cap1 也未触发。
因此在相同确定算术且不触资源失败的条件下，仅调高128不会改变这条轨迹，不能把本次失败归为“cap打满”。
连续 final 都违反四行：(context1,video)、(2,video)、(3,image)、(5,image)。
两组 reference Hamilton 都违反前三行，精确 margins 为：
- mean：(1,video) -7919/40910192640；(2,video) -253583/136367308800；(3,image) -2911/8522956800。
- implicit：(1,video) -1471/12032409600；(2,video) -734153/409101926400；(3,image) -2911/8522956800。
这些都是保存值；reader 将从原叶质量重新计算而不是仅信 sign 字段。
已有 D16 incumbent 可行，不证明连续 q=1/16+(11/16)p 在共享115参数域中有可行点，也不证明没有可行点。

## 3. Episode 混合的精确可行区间
令同一请求/模态原 κ 下 incumbent margin 为 s≥0，candidate margin 为 m。
回合开始以概率 t 选整条 candidate policy，余下选整条 incumbent，原 physical 核和根先验不变，则
  mixture_margin = (1-t)s+t m，0≤t≤1。
m≥0 行全区间可行；m<0 行充要为 t≤s/(s-m)。
所有请求共用一个 t 时：
  t_max=min(1,min_{m<0} s/(s-m))。                              (1)
某行 s=0,m<0 即强制 t=0。当前两种整数候选的上述三负行，在 incumbent 恰好 s=0，故共同 t_max=0。
这是固定这两个候选与该 incumbent 的结论，不是全策略可行域为空。
若协议允许按已可观察 root 使用不同 t_c，须逐请求取最小界；这里只说明三个受阻 root 必须 t_c=0，
不能据共同 t=0 否定其他 root 的所有选择，也不能把另造 root-specific policy 当作本次训练已成功。
式(1)只涉及普通 physical quality。非线性递归 NDU 不能据此线性混合；hidden/revealed J 信息、随机源失败和成本须另外声明。

## 4. 有限 dual cap 的一般障碍，与本次归因分开
取最大化 U(x)=x，x∈[0,1]，C(x)=ε(1/2-x)≥0，ε>0。原可行最优为 x=1/2。
L(x,λ)=λε/2+(1-λε)x。若 λ∈[0,Λ] 且 Λ<1/ε，则每个允许 λ 的唯一 argmax 都是不可行 x=1。
因此有限 cap 没有普遍硬约束保证；即使存在严格可行点也如此。但这个反例不证明本次 cap 阻断。
本次残差约 10^-6，原 dual 每次只改4C，96步后 λ 仍约10^-4，反映原始单位下的乘子调整尺度；
这是新预条件器的动机，不是已经证明的失败唯一原因或新训练必成功。

## 5. ROOT 已批准的下一独立方法（此 reader 不训练）
每行固定完整73叶的精确 range s_cm=max_i Q_i-min_i Q_i。
s>0 时先用 Fraction 算 a_i=(Q_i-κ)/s，再转 float；Cnorm=Σ physical_mass_i a_i。
在精确归一 law 下 Cnorm=Craw/s，故正 s 不改原 κ 或可行集。
新 Lnorm=(1/8)Σ_c[U_c+Σ_m λnorm_cm Cnorm_cm]；quality sensitivity 用 λnorm*a_i。
常数行不除零：保留 exact quality / exact support 和零 quality 参数梯度。
dual 用 clip(λnorm-4Cnorm,0,128)，θ 仍原115参数、Adam/cap/box、同初值、96×2。
这等价于 raw multiplier λraw=λnorm/s，raw cap=128/s、raw residual step=4/s²；它是新预条件器，不是原轨迹重演。
raw quality/margins、原1e-10选择及 exact-support gate 保持；normalized rows仅放cohort顶层供update，不反复加到TRACE roots。
新目标/单位在ADMISSION和RESULT明确；source/main/请求将以新RUN_ID独立冻结，不改d4d4及旧失败原件。
浮点 Cnorm 与 Craw/s 可有舍入差；不得把数学符号等价当作浮点exact认证。硬接受仍靠原门，96步仍可能全部失败。
