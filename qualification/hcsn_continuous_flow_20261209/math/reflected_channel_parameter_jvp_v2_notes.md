# 反射上壁 reset 双通道：六物理参数读出 JVP 已补齐

2026-12-09（America/New_York）。本轮在历史已有的同生成元解析模型上补了一个
明确的接口缺口，没有改变生成元或重新发明原闭式解。历史源码只提供 b/y
导数，README 明确没有 D/r/c/a/d 训练梯度；gauge 后续的 alpha 导数也没有
覆盖这些物理参数。

## 1. 完成的实际内容

新模块 reflected_channel_parameter_jvp_v2.py 为原零漂移、上壁反射模型提供
下列完整一阶链：

- 六物理参数 D、r、c、L、a、d；
- 独立下边界 b；
- 固定 physical y 或固定 ALE x 的输入坐标；
- U、C=U-U(b)、折现首达 h、折现重复事件数 N；
- 匹配 reset 成本 K、renewal 分母及相应辅助量；
- 不应期 age 读出及含 active/age 质量、坐标、参数方向的 mass-readout JVP。

这里沿用固定边界/匹配成本族
\[
K(b,p)=e^{-rd}U_b(a)-U_b(b).
\]
物理参数改变时 K 也改变。这不是固定外部 K 下的策略导数；若外部 K 固定，
须再接 K_b db+K_p dp=0 的隐式边界路径。

全部实现采用解析链式与 forward dual，不用有限差分计算生产 JVP。
v2 对容易相消的 U 几何偏导、成本与 age 偏导使用稳定解析 primitive；
这不等于对每一条底层舍入指令作字面 AD。

## 2. 坐标与 age 语义完整保留

ALE 的物理位置是 y=(1-x)b+xL。因此它的形状导数包含
\[
dy=(1-x)db+x\,dL+(L-b)dx.
\]
固定物理 y 与固定 x 的梯度不能互换。物理端点 y=b/L 上独立扰动 b/L
可能离开 API 的合法域；这些检查是边界 trace 或允许方向导数。真正域内
形状变化采用 ALE。没有删除端点样本。

age 的 remaining-time u 与 elapsed-age xi 也区分：
\[
u\text{ 独立};\qquad\text{或}\quad u=d-\xi.
\]
入 age 的事件已计数、成本已支付，因此
\[
G_U=e^{-ru}U(a),\quad
G_C=e^{-ru}U(a)-U(b),\quad
G_h=e^{-ru}h(a),\quad
G_N=e^{-ru}N(a).
\]
特别是 G_C 一般不等于 e^{-ru}C(a)，G_N 不再额外加 1。
在 release，G_F(0)=F(a)。其 a 导数包含移动 reset 点的 F_y(a)；
在 elapsed-age 的 release xi=d，d 导数还必须移动端点 xi。

如果外部实现采用归一化 age fraction eta=xi/d，则可向本接口传入
dxi=eta*dd+d*deta，或 du=(1-eta)*dd-d*deta。质量切向仍由实际 population
演化提供，不能用坐标链替代它。

## 3. 第一次失败与修补均保留

v1 首次执行用时 5.72 秒，8991 个预定比较中 8964 通过，27 个相对导数门
失败。最大 normalized 导数误差只有约 4.06e-14，但这没有被用来覆盖失败：
一些真实小导数的相对误差达 1.667。

四类问题分别是：贴近下壁时 U_y 由 O(1) 项相消；物理中点的精确 binary64
小偏离被普通算术抹掉；较大 k(L-b) 下的形状导数尾被相消成零；age_C 的
微小几何导数也在分解中相消。

v2 保留原全部样本及门，采用补偿线性坐标、中心 sinh 表示和如下稳定偏导：
\[
U_b=\frac{e^{-v}(1+e^{-2w})}{rQ^2},\quad
U_L=\frac{e^{-w}(1+e^{-2v})}{rQ^2},\quad
U_y=\frac{(1-e^{-v})(1-e^{-w})}{rQ}.
\]
其中 v=k(y-b)、w=k(L-y)、Q=1+e^{-k(L-b)}，U_y 的小差使用 expm1。
D/r 仍用已去除小 r 人工相消的中心分解。

独立的执行前审阅还指出 s_u U_L(a)-U_L(b) 在低 r 会再次相消。
最终 v2 使用其等价的 expm1 加非负差值表示。这个修改发生在首次 v2
执行前，已记入 v2 协议与诊断说明。

## 4. 固定资格结果

九组预先固定参数覆盖 r=1e-8、k(L-b) 约 80.5、reset gap 1e-7、
活动坐标 1e-10、中点、两端以及 age release/firing 端点。
108 active case 与 72 age case 均保留。

独立 oracle 从精确 binary64 输入进入 80 位原 hyperbolic 方程，使用
mpmath.diff 验证全部梯度；没有调用候选的 primitive 或 Torch。

| 检查 | v2 实际结果 |
|---|---:|
| 预定比较 | 8991 / 8991 通过 |
| 参数/边界/坐标 × 通道导数比较 | 5760 |
| 最大 normalized 值误差 | 6.43604e-16 |
| 最大 normalized 导数误差 | 4.05736e-14 |
| 受相对门检查的最大导数相对误差 | 7.55671e-14 |
| 成本值/导数最大 normalized 误差 | 5.63424e-15 |
| release 与已支付事件记账检查 | 6.97345e-16 |
| physical/ALE 坐标链最大 normalized 误差 | 3.33022e-13 |
| 完整 supplied-mass readout JVP 最大 normalized 误差 | 6.57440e-16 |
| 漏掉 elapsed d→u 路径的负控最大绝对差 | 4.20551 |
| 本 Linux 参考执行时间 | 6.09325 秒 |

原绝对/相对门都未改变。相对门针对非零参考且绝对值至少 1e-26 的量；
更小量保留记录，但不声称统一相对精度。这是明确有限测试域的资格，
不是全参数域的 interval proof 或训练加速证据。

## 5. 本轮闭合的范围及尚未接入部分

这次闭合的是**该反射模型解析读出、成本编译、age 语义和 supplied-state
读出的一阶六物理参数链**。新 mass_readout_jvp 消费外部提供的 dm/dn，
没有计算反射 population 轨迹和 age 分布对所有物理参数的导数。

本轮另一份 moving-corridor physical tangent 使用双吸收壁、下壁再生和
上壁逃逸。它不能直接当作这个反射模型的轨迹切向。因此未宣称两者已
接成同一完整可训练网络，也未宣称任意时变边界的未来价值已有闭式解。

一些零导数是模型结构：匹配成本族的 active U 对 a/d 不变，active C
对 reward offset c 不变。完整 JVP 不意味着所有参数能由仅 active C/N
读出辨识。age_C 在 u>0 有 c 路径；辨识与任务效果仍需实际训练验证。

## 6. 交付与复现

最终模块：reflected_channel_parameter_jvp_v2.py。
独立资格入口：qualify_reflected_channel_parameter_jvp_v2.py。
输入、原 v1 冻结记录、历史依赖及所有 SHA 见交付 manifest。

脚本坚持 create-only 输出；在一个新目录中放入 manifest 的输入文件并保留
相对路径，包含原 v1 结果，但不预放 v2 结果，运行：

    python qualify_reflected_channel_parameter_jvp_v2.py

新结果写为 reflected_channel_parameter_jvp_v2_results.json。模块本体只需
NumPy；资格另需 mpmath，历史值对照依赖 SciPy。

完整 v2 结果：4,001,641 bytes。
SHA256：
6230252219cf7b1afe5af0a2f73504350c12892530f9b18461a73640772c1171。

原 v1 完整失败结果 SHA256：
174ee3e9523d777e39d07bce5ca7bafdf6cfb9d5b04cc026bcc15d4971b91039。
执行后重新核对全部新源、原冻结源及历史 analytic_channels.py 的 SHA 均匹配。
