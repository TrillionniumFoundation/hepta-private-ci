# 单次 guarded-half LP child 独立静态审阅

## 结论与范围

已完整阅读新 child `8de2f4addd3e0342848b913ef99b47405f63af24` 的 1069 行，并逐段阅读它相对旧 `5cd04179a29b7c4705a0ef88f8a9cde17f79b1ee` 的全部相关差分及原 resource、numerical-return、cleanup 上下文。另完整阅读父侧数据适配器 `f0ef5dfaac76b18472fa6b86125ea5696287e7f2` 的 216 行。未发现这两份固定源码中的新增阻断性公式、行顺序或验收错误。

这一结论只覆盖所列源码。新 coordinator、实际 child INPUT/PROCESS、最终同组累计 CPU/wall 接线仍须按最终包审查；本次没有运行 Python、import、AST、SciPy、LP、模型、VJP、codec、接收器或 H，也没有修改工作树或 Git refs。没有据静态读审宣称数值求解完成、候选科学可行或 thetaF 已存在。

旧源没有在本轮冒记为重新全文审读：本轮阅读的是完整修改关系及必要旧上下文；新源和父适配器是全文。三项前置组件及原 joint/native-adjoint 链的独立 peer 为 `89bc408b2e1dbde3e023bfff4811fc888fbbd324`，本报告不扩展该前置结论的运行范围。

## 1. 从旧全步模型到新的半步模型

新源 288–370 行先验证原 96 个位置、全部新 A 字、原 signed deficit 与旧 full-step 冗余标记，只把这些旧标记作为原件一致性记录。385–519 行重新构造当前模型：

- 原质量变化矩阵 A 保持原单位与 96 行顺序；text 行明确 A=0、kappa=Q0=1。
- 新 b=d+E 中 d=kappa−Q0 保持有符号值，没有把已有正 slack 截成零。
- continuous/fine 的 E 来自固定历史后验记录；legacy context 2 的三个 E 来自新 fixed-media 斜率与旧三个 M0 观察；其余 legacy 非 text 行的零 reserve 明确标为未估计，不称真实误差为零。
- 每个 b 另取最小向上 binary64 值 bbar。精确 b 与 represented bbar 的模型、上下界及 flags 分开保存。
- 新冗余判断是 bbar_i <= −||A_i||inf/2，见 467–469 行。它独立于旧 full-step 的 dbar_i <= −||A_i||inf 标记。

最后一点修复了本方法必须避免的单位错配：在 ||c||1<=1、t>=0 时，最坏的半步线性变化是 −||A_i||inf/2，因此上述新判断才允许把该位置替成 0>=0。A=0 且 bbar>0 的行不会被删；全部 96 个物理位置保留。旧标记即使与新的筛选不同，也不会支配新求解器行。

这只是新代理模型。经验 E 不是未来所有方向或端点的统一余项上界；即使 t=0、所有代理 guards 通过，也不能直接推出真实媒体的 96 个 kappa 门通过。

## 2. 行顺序、gamma 和正行尺度

523–619 行的数学问题是：

    min t
    (A/2)c + t·1 >= b
    Cc >= d_cell
    ||c||1 <= 1
    0 <= t <= t0

其中 b 可分别取精确 b 或向上 bbar。数值问题以 bbar 为准，令 t=gamma*tau，gamma 是不小于 buffered_bar_t0 的 dyadic ceil；零上界映射到 gamma=1。变量顺序为 u_plus[48],u_minus[48],tau，c=u_plus−u_minus。

前 195 行严格保持以下顺序：

1. 96 个质量位置，未筛除行是 [A/(2gamma),−A/(2gamma),1] >= bbar/gamma；
2. 96 个非负 part 行；
3. 一行 part simplex；
4. 一行 tau>=0；
5. 一行 tau<=buffered_bar_t0/gamma。

随后按 72 个物理 actor 的既定顺序追加全部单元行 [C,−C,0]>=d_cell。guard 不受 t 的松弛，也没有错误乘入 gamma 或半步系数。guard 总数 720–1152，总行数 915–1347、列数 97，代码逐处核对。

每行以包含 RHS 的 max-absolute peak 选正 dyadic divisor。系数作 binary64 转换，RHS 作向上转换，保存每行精确系数误差、RHS 向上误差和非零变零计数。因此新代码不再把 guard 缩放称为完全精确。数值舍入后锚点可行性并非本报告承诺；求解器的不可行/超时状态须按原失败或无候选出口保留。实际原模型的验收在 cleanup 后独立进行。

送入 SciPy 的是保存 G,h 的逐字负值：A_ub=−G,b_ub=−h。全矩阵含 tau/guard 均扫描 small_matrix_value，不能由 Python warnings 数量推断 HiGHS 内部未删小项。

## 3. 单元条件、tie 与零间隙

385–519 行从完整正有限 F32 raw actor 词重建实际整数 cell，复用已审 exact_cell_model。K 为给定新基底下的 formal raw-policy tangent；这里没有重证 K 的神经来源。

对每条原始 raw 线性形式 g：

- 严格侧原间隙 g0>0，预测 full-step 下界设为 g0/2；
- 弱侧原间隙 g0>=0，预测下界设为 0；
- child 编译的是 Cc >= threshold−g0。

令预测路径间隙为 g(lambda)=g0+lambda*Cc。若 full-step guard 通过，则任意 0<=lambda<=1 都是 g0 与 g(1) 的凸组合；严格侧保持正，弱侧保持非负。于是原三个 lambda 的 formal 符号条件成立。这里的实数正值不替代实际 F32 整数门中的 >=1；端点仍须重新检查原 raw 词、floor、remainder、winner tie 顺序及 counts。

747–824 行 cleanup 后重新检查每条原单位精确 guard。旧 gap=0 且 Cc<0 时，任何正的径向缩小仍有 lambda*Cc<0，不能靠缩小得到合法方向。源码保存这些失败 ordinal，并明确 radial_cell_repair_attempts=0；没有把它们移除、放宽或变成成功。

同一 public class 的 raw F32 词与完整 5×48 K 字须逐字一致。这是父提供类标签后的内部复用检查，不独立证明 class partition 正确；实际 partition/actor 生成仍由父完整准入链负责。

## 4. cleanup 与精确上界

711–743 行沿用原清理方法：截取 96 个非负 part，用精确 Fraction 总和除以 max(1,total)，逐项向下转换，检查 represented part 总和<=1；随后 c_j=fl(u_plus_j−u_minus_j)，再直接计算所有 48 个 represented 词的精确 L1，要求 <=1，不使用容差。

这不会保留原数值质量或 guard 可行性，故 747–824 行重新算：

- 原 A*c 的 96 项；
- 精确 b 和 bbar 下的半步 t_required=max(0,max_i(b_i−(A*c)_i/2))；
- 全部原 C*c−d_cell；
- 三个 lambda 的 affine sign 记录；
- 旧 full-step/unbuffered 两个 flags，作为单独审计。

新的 candidate 上界见证只在全 guards 通过且相应 t_required<=相应零点 t0 时加入新模型的 upper 列表。guard 失败的候选不被用作 guarded 模型上界。c=0,t=t0 是保留的合法 reference：各质量行满足，所有 guard RHS<=0，L1 为零。

candidate_available 表示可导出的有限数值候选；它不等于 guard_pass、实际质量通过或 thetaF。源码保留 proxy flags 不否决后续三个真实端点的原规则。状态名中的 model witnesses 也包含合法 reference/弱对偶界，不能读成失败候选已成为上界见证。

## 5. dual 单位与 guard 取零的合法性

825–925 行只取前 96 个质量 marginal，按 max(0,−y_i)/s_i 还原；被新 buffer_zero 替换的位置权重为零。然后做精确归一化，保证 w>=0、sum(w)<=1。gamma 不应额外乘入：数值目标是 tau=t/gamma，质量 RHS 又除以 gamma，回到原 t 单位时二者抵消。上界 tau 行或 guard 的 marginal 不被冒认成最优原问题对偶。

对任意原可行 c,t，有：

    t >= w·b − (1/2)(A^T w)·c
      >= w·b − (1/2)||A^T w||inf

这里 sum(w)<=1、t>=0、||c||1<=1。因而
max(0,w·b−||A^T w||inf/2)
是新问题的下界。把所有 guard dual 设为零只是采用较弱的合法对偶选择；忽略这些 marginal 不使不等式失效。对于旧 full-step/unbuffered 审计模型，另使用没有 1/2 的公式。

此证明不要求 marginals 是原未舍入模型的最优对偶，也不依赖求解器声称 optimal。代码对精确 b/bbar、旧/新模型分别构造上下界与 gap，并禁止用失败 guard 候选作新模型 upper。gap=0 的含义仅是这套给定 A/K/方向子空间模型的精确最优性。

## 6. 二进制与 JSON 输出预算

最大完整矩阵：

    (195+1152)*97 = 130659 words
    130659*8 = 1045272 bytes

它比 1048576 B 单文件帽少 3304 B。RHS 最大 1347*8=10776 B；small-entry bitmask 为 ceil(130659/8)=16333 B；导出的 48 个系数为 384 B。三件分开保存，没有把 RHS 附在接近满帽的矩阵尾部。原逐输出 cap 与累计 4 MiB cap 都仍执行。

原 rational product 菜单上界从 32931 改为声明的 1000000 cap，实际完整固定结构上界为 482412：

    4608 + 130659 + 4608 + 4992 + 245*1152 + 48*1152 + 9

对应零点 quality、raw submitted primal、cleaned quality、弱对偶、guard 编译、cleaned guard、9 个经验 reserve 乘积。源码逐类别核对。check cap 从 500000 增到 1000000，publication 另有 10000 次检查帽；这些是明确的新菜单计数，不是测得的运行次数。

JSON 的实际字节长度取决于有理数位宽和本次 guards。二进制维度证明不保证所有 JSON 一定装入各自 1 MiB 或累计 4 MiB。代码保留有界写入与失败前缀；本次不以静态审阅冒充实际体积或运行时间通过。

## 7. 计时、父子预算和失败出口

子进程仍只有一次 highs-ds，4 秒/10000 iteration；工作 12 CPU/20 wall，含出版 15 CPU/25 wall，CPU soft/hard 15/16，AS 1 GiB，FSIZE 1 MiB，单 CPU、nice 15、所有数值库线程变量为 1。没有增加第二次求解或偷偷延长 CPU/wall。

235–285 行逐字准入来源/模型/解释器，核实实际 cgroup 为父请求给出的同一路径；207–232 行读实际 cgroup resource 值并设置自身 RLIMIT。936–1005 行完成前全量读回输入，保存本 child CPU/wall 与 cgroup cpu.stat。子进程的 process_time 只计自身，记录的 parent_counts_child... 布尔本身不能证明父累计门实现。最终 parent 必须用同组累计 CPU/原总 wall 进行真实检查，等待完整终态并保留日志/所有实际文件，不能只采用 child 的 status 字段。

正常有限候选、数值无候选、工作失败和出版不完整分开；failure 以非零退出保留已完成前缀。publication 使用独立 need 计数，仍在原累计 CPU/wall/FSIZE/总字节约束内。计时或字节耗尽时允许只得到不完整前缀，不合成缺失结果。manifest 自身不列在其 files 中，最终父接收仍须按真实物理文件与 manifest payload 的各自语义计数。

## 8. 父侧 adapter 的具体接线支持与剩余边界

适配器 f0ef5d 全 216 行已读：

- 20–53 行读取并完整 pin 两份原诊断及旧 manifest，将 old D 身份与原 manifest 的 DIRECTION 条目连接；D 的实际完整读取/三个 slope dot 由另一已分配的父步骤完成，本函数不冒认重算。
- 56–113 行把 72 个新 K 节点与当前锚实际 raw F32、合法动作、Hamilton counts 对齐；从完整 96 行历史与 context2 九个 M0 实际字段构造明确 compact projection，而非伪造一个旧报告 schema。
- 116–176 行通过 exact_cell_model 独立重建所有原单位 changes/半步 t_required/guard residual/zero-gap failure，与 child 值逐字段一致比较；并独立核 bbar required 与 flag。它明确不重算 weak dual、神经 K 或 Gram。
- 179–214 行每个端点检查完整 8×9 raw F32 cell，所有三个端点共 216 个；法律菜单不合或 cell 失败独立保存，不改原 actual filter/质量门。

在最终 coordinator 尚未收到时，本次不认定其已经实际调用这四个入口、不认定所有 counters 已合入总预算，也不认定 INPUT 与新 root/source/kernel pins 已闭合。最终交付需要核对这些调用点、schema、完整 child files/终态准入和同 cgroup 总预算。这是完整包后续接收范围，不是要求修改当前两个已审源码。

## 原件、可复核关系与执行边界

新 child：60907 B / SHA256 236090f56d2d1070632977fb2cb60a5b84a54c698dc2ca567dc6454a94f39de3。
旧 child：43064 B / SHA256 639573f2eb9421815589eab0ad3084968b52b244e22f9081846b8922ba415a43。
父适配器：13008 B / SHA256 cb7679b4285bbed2eaa527d24eb687d43776c6bf7b65980a4d2b40799929cfda。

作者 CHILD_DELTA.json 为 0fe7674f33767632c2e1d61109c09d38244c6e78，48 个 exact line replacements。独立统一差分为 19 hunks、416 additions、129 deletions；差异来自分段方式，完整前后像相同。两种描述均已用纯字符串从固定旧文本正向重建新文本、反向重建旧文本并逐字比较；没有解析或运行 Python。

第一次输出完整统一差分超过显示上下文，随后已按 1–155、156–305、306–450、451–595、596–736 五段重新完整阅读；没有把截断输出计作完成阅读。工具调用被入站消息取消于 dispatch 前时无执行效果；原件与已冻结作者代码从未改动。唯一已执行工作为普通文本/JSON/身份元数据，所有科学与工程门仍由 ROOT 独占。
