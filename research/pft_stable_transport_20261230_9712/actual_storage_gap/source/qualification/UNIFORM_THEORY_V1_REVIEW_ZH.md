# root 统一舍入条件定理的独立复核

## 身份与结论

被审文档为 `uniform_storage_root_v1/THEORY_ZH.md`，7535 字节、132 行，
SHA256 `82235778c709f75b8c4032b838340bc32d3cdbd1d9a419ac22ed29ad5097c406`。
全文七节与独立推导一致，**批准作为条件数学定理**，未发现缺项或错误方向。
本复核没有读取真实 NPZ、没有进行数值实例化、没有运行模型或优化器。

## Head cutoff

由于 u<=1 且舍入单调，s_hat>=1、g_hat>=0，故 t 的理想范数是 g_hat*W。
三次反三角传播为：

1. `||t|| >= (1-delta)*g_hat*W - eta*sqrt(m)`；
2. `||RN64(b+t)-b|| >= (1-delta)*||t|| - delta*B_h - eta*sqrt(m)`；
3. 最后 RN32 再给 `(1-epsilon)` 倍前项，减 `epsilon*B_h+zeta*sqrt(m)`。

因此 A_h=(1-epsilon)(1-delta)^2、B_h 的系数
`(1-epsilon)*delta+epsilon`、加性项
`((1-epsilon)*(2-delta)*eta+zeta)*sqrt(m)` 均正确。
倒数与减一链给
`g_hat >= (1-delta)^2/u - (1-delta) - (2-delta)*eta`，
故文档 P、Q 和 `D_head >= P/u-Q` 完全匹配。

对能量 <=U 的点，D_head<=sqrt(U)<=R_+，用 P_- 下界、Q_+/R_+ 上界产生
的正 u0 确实向安全方向放宽截断。其余能量 >U 的点无需该区间的误差界。

## Body 统一界

乘 u 与加 a0 的误差递推给
`delta*A0+(2*delta+delta^2)*A1+(2+delta)*eta*sqrt(d)`，与 E_a 一致。
每项 kappa 是包含零线的 affine 最大值，非负且凸，因此闭区间最大值
可由两个端点的较大值包住，不需要假设整个目标函数凸。

两个 outer product 的输入误差为 E_a*W+V*E_k，分别再加 RN64 误差；
相加、加 parent、转 F32 的各步都按
`新误差 <= (1+unit_roundoff)*旧误差 + unit_roundoff*理想量范数 + additive`
传播，恰得到 E_P、E_T、E_R、E_B。M=AW+VK 只作误差上界；并没有把理想
目标中的交叉项删除或设成零。

## Head 统一界

令 q=1/u。两步标量误差的较紧形式是
`(2*delta+delta^2)*q-delta+(2+delta)*eta`。
以 q<=S 并去掉负项 -delta 后得到文档 E_g，方向正确。
`g_hat <= S-1+E_g` 支持 E_t；加 parent、转 F32 再给 E_r、E_H。
body/head 属于互不重叠的参数块，所以联合误差上界为
`sqrt(E_B^2+E_H^2)`，不应误用二者平方和直接作为范数误差。

## 全域结论

已知 ideal 全域 F(u)>=L 后，对能量 <=U 的存储点使用正 cutoff 和反三角
得到 `[max(0,sqrt(L)-E_+)]^2`；对能量 >U 的点用 U 即可。
二者取 min 的证明成立。候选属于同一有限、固定顺序 pipeline 域 D 才能
提供 U 上界；保护条件进一步限制为包含该候选的子集时，下界仍成立。
这是固定存储 pipeline 的全域近最优能量界，不是全体 F32 权重最优性。

## 实现必须保持的方向与检查

- eta=2^-1075、zeta=2^-150 必须由精确 Fraction 构造，不能先存 float 后
  下溢成零；保留全部 additive 项，并仅对每步有限结果应用 RN 定理。
- P_-、sqrt(L) 用严格 lower；W/V/A/B/K、R_+/Q_+ 与误差常数用 upper。
  所有结合运算使用有理数或向外区间；显示小数不是可替换的端点。
- u0 用精确有理除法或向下取整。kappa 端点必须按精确 C、D、u0 求值。
- 建议数值实现检查已实现 candidate 的 u>=u0，且未经 min(U,...) 截断的
  直接 lower<=U；若不满足，拒绝而不是让 min 隐藏错误的舍入方向或绑定。
- 固定 pipeline 的顺序、RN-even、无 FMA、原字段与选定行必须与实际
  已封存 candidate 绑定。单点 exact storage gap 不能代替统一 E_+。

以上是源码实现前的数学复核。uniform_bounds.py 的独立数值资格和真实
绑定实例化需另行记录，本文没有把未执行步骤标为通过。
