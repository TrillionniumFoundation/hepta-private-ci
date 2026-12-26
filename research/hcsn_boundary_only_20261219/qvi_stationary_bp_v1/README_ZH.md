# 平稳 QVI 网络 BP：完整数值误差界

本目录将已经取得的标量边界及斜率区间，扩展为完整平稳网络的 Jacobian、JVP 和 VJP 误差界。对象为

\[
b^*=B(\eta+Wb^*),\qquad \|W\|_\infty<1,\qquad
G=\frac{\partial b^*}{\partial\eta}=(I-D^*W)^{-1}D^*.
\]

物理参数固定，输入对应其精确 binary64 值。该网络在正间隙与立即重启区间的连接处仍为 C¹；一般不为 C²。
推导及适用域见 [THEORY_ZH.md](THEORY_ZH.md)。本目录没有调用 BP 训练器，也没有宣称动态伴随、任意损失梯度或物理参数梯度的完整误差已经闭合。

## 数值路径

[stationary_bp.py](stationary_bp.py) 先用固定的 `enclosed_network` 向外残差验证候选边界，再把真实中心的不确定性传递到单调导数端点。端点保持精确 Decimal，不先转换为 float。固定的标量 v3 同时约束 B 与 B′。

任意有限浮点候选矩阵 \(\bar G\) 都可接受后验验证。以其精确 binary64 元素向外计算

\[
R=\bar G-\widehat D(I+W\bar G),\qquad
\|\bar G-G\|_\infty\le
\frac{\|R\|_\infty+e_D(1+\kappa\|\bar G\|_\infty)}{1-\kappa}.
\]

这里的中心乘加、行和、对角浮点代表、线性残差及最后除法均包含舍入误差。线性求解器的成功标志不代替这个后验界。
最终 JVP 和 VJP 的矩阵乘法舍入另行包围；JVP 使用 infinity 范数，VJP 使用 one 范数，因为 \(\|E^T\|_1=\|E\|_\infty\)。可信基础是所固定的 Python Decimal 定向运算与 sqrt/exp 契约，未声称机器级形式化证明。

[fraction_review.py](fraction_review.py) 用精确 Fraction 重算所有保存矩阵和向量残差、中心传播、范数及最终误差公式。全部 cell 可证明处于立即重启区间时，还用精确有理逆矩阵作为独立 Jacobian 和向量积对照。

## 已完成的旧数据开发

本轮严格使用已保存的 18 个旧网络请求，另外加入预先声明的 near-seam 与 immediate-cycle 结构案例及 5 个负控。未生成新随机资格样本。

| 项目 | 结果 |
|---|---:|
| 预声明案例 | 25/25 完成并符合预期 |
| 正例 | 20/20 接受 |
| 负控 | 5/5 返回未证明 |
| Fraction 精确算术检查 | 926/926 通过 |
| 最大候选边界误差上界 | 2.293×10⁻¹¹ |
| 最大 Jacobian infinity 误差上界 | 9.257×10⁻¹¹ |
| 最大 JVP infinity 误差上界 | 1.389×10⁻¹⁰ |
| 最大 VJP one 误差上界 | 1.698×10⁻¹⁰ |
| 计算全部尝试的求解器耗时之和 | 3.969710 秒 |
| Fraction 检查耗时之和 | 0.035801 秒 |
| 科学计算与逐案例保存 | 4.032000 秒 |
| 完整子进程 | 4.490578 秒 |

这批默认 Jacobian/JVP/VJP 预算均为 10⁻⁷；表中的更小值是实际返回的严格上界，不是改变后的门限。负控分别为错误边界、非严格收缩、错误 Jacobian、无法达到的 Jacobian 预算以及无法达到的 VJP 预算。拒绝只表示该次请求未证明，不能推断所有解或更高精度方法均不存在。

实际计数包括 170 次成功导数端点调用及 4,689 次相关求根迭代；边界验证另有 129 次标量端点调用和 3,231 次迭代。候选线性求解调用 26 次，最终矩阵向量积 58 次；这里包含负控的全部精度尝试。权重优化、参数训练和候选固定点迭代均为 0，不能把标量求根及验证成本说成 0。

全部原件保存于 [stationary_bp_development_originals_v1.tar.gz](evidence/stationary_bp_development_originals_v1.tar.gz)，包括旧数据完整来源、9 份执行源快照、每个输入、完整区间/失败尝试、Fraction 检查、stdout/stderr 和总进程回执。紧凑结果及文件身份分别见 [DEVELOPMENT_SUMMARY.json](evidence/DEVELOPMENT_SUMMARY.json) 与 [IDENTITY.json](evidence/IDENTITY.json)。

## 下一项已准备的独立资格

[QUALIFICATION_PROTOCOL.json](QUALIFICATION_PROTOCOL.json) 预先固定 seed、1/2/4/8 个 cell、0/0.4/0.8/0.95 的行范数目标，以及正间隙、near-seam、立即重启三个区间，共 48 个正例及相同 5 个负控。所有预算与开发版一致。

[QUALIFICATION_READY.json](QUALIFICATION_READY.json) 提供 9 份源文件的身份和 CLI。必须先将这些源发布为不可变 Git commit；随后资格 runner 将每份源与 `git show` 的真实对象逐字节比对，通过后才产生样本。它从保留的源快照执行，输出目录不可覆盖，保留所有预声明失败与成本。此 README 写成时资格案例生成次数和资格执行次数均为 0；开发通过不替代独立资格。
