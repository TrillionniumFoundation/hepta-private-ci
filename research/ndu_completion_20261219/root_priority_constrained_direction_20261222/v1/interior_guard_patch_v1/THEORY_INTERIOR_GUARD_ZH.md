# 内点混合修复有限精度 guard：证明与固定字值协议

本补丁针对原 half_reference_guard 方向在 seed 9301 的 F64 保存后未满足额外像素 margin 的事实。
原失败和原 LP 结果不改；新候选由预先固定的 beta=2^-20 与八个 t=2^-k，k=0,...,7 产生。
只核验已保存梯度的线性模型和 F64 字值，没有新模型、NPZ、USPS 或端点评价。

## 1. 假设、定义与具体对象

令 r=1/16，g0 为保存的根 CE 参考梯度，g1 为 mean quality 参考梯度，g2 为负 mean pixel error 参考梯度。
d_LP 是已验证的 half_reference_guard LP 最优方向，d_ref 是原 RESULT 的 diagnostics.reference.direction。
后者已经是 r*h/||h||inf；既不改成裸 h，也不在混合后重新归一化。
所有输入按精确有理数解释；原 bias b 是其 F64 字值所表示的精确二进制有理数。
对 i=1,2，有 mi=(gi·d_ref)/2>0、gi·d_LP>=mi，两方向均在闭盒 ||d||inf<=r。
这些条件在运行时重新精确核对；原保存梯度、方向、margin 和 bias 的字节来源一并绑定。

设 beta=2^-20，并定义
\[
d_\beta=(1-\beta)d_{\rm LP}+\beta d_{\rm ref}.
\]
这是约束方向的内点混合，不承诺盒内所有坐标都严格离开边界。

## 2. 质量与像素 guard 的严格余量

记 LP guard 余量 ai=gi·d_LP-mi>=0。由线性性，
\[
g_i\cdot d_\beta-m_i=(1-\beta)a_i+\beta m_i\ge\beta m_i>0. \tag{G1}
\]
即使原 LP 在第 i 个约束上恰好取等号，新方向仍为该约束提供 beta*mi 的确定余量。
盒是凸的，故 ||d_beta||inf<=r。对任何预定 t>0，
\[
g_i\cdot (td_\beta)-tm_i=t[(1-\beta)a_i+\beta m_i]. \tag{G2}
\]
因此缩步时比较的 guard 是 t*mi，不能把全步的固定 mi 强加给所有较小 t。

## 3. 一次舍入与半径内向修正

每个 k 都从相同原 b 开始，先在有理数域精确形成 x_j=b_j+t*d_beta,j。
将 x_j 一次舍入为最近 binary64 字值 y0_j，平局取尾位为偶数者；不先将方向转换为 float 再做乘加。
程序通过相邻两个字值的精确中点及二进制尾位，独立核验这个舍入定义。
若精确 |y0_j-b_j|>t*r，则执行一次 nextafter(y0_j,b_j)，否则保留 y0_j。

在舍入值与相邻字值都有限且 nearest-even 核验成立时，一次内向修正已经足够：
若 y0_j 超过盒上端，真实 x_j 在盒内，y0_j 是 x_j 的上邻字值；其下邻是一个不超过 x_j 的字值。
又因为 b_j 本身可表示且 b_j<=x_j，所以该下邻不小于 b_j，从而在允许区间内。
超出盒下端的情形对称。若目标本来位于 b_j 的另一侧，不可能最近舍入越过可表示的 b_j 到盒外。
程序仍精确核验实际半径；遇到非有限值、舍入证书失败或一次修正后仍越界，明确记录拒绝，不循环修复。

记最终字值 y，实际偏移 s=y-b，误差 e=s-t*d_beta。
完整坐标字值、s 与 e 都保留，以便消费者按同一 baseline 独立重验。

## 4. 实际字值的充分条件与精确门

精确恒等式为
\[
g_i\cdot s-tm_i
=t[(1-\beta)a_i+\beta m_i]+g_i\cdot e. \tag{G3}
\]
定义
\[
B_i=\sum_j|g_{ij}e_j|
\le\|g_i\|_1\|e\|_\infty,\qquad |g_i\cdot e|\le B_i.
\]
于是保守但直接的充分条件是
\[
B_i\le t\beta m_i. \tag{G4}
\]
利用非零的原 LP 余量，更紧的充分条件为 B_i<=t[(1-beta)ai+beta*mi]。
二者通过都保证实际 guard；二者失败却不自动说明 guard 失败，因为真实有符号误差可能更有利。
最终必要且充分的线性门直接以 Fraction 检验 gi·s>=t*mi，不使用浮点容差。
代码分别保存精确实际门、保守充分门和更紧充分门，不混用这些布尔值。

## 5. 根 CE 线性目标的精确损失

令 V_LP=g0·d_LP，V_ref=g0·d_ref。因 d_ref 对同一 LP 可行，V_LP>=V_ref>0。
混合后的理想线性值及损失为
\[
V_\beta=(1-\beta)V_{\rm LP}+\beta V_{\rm ref},\qquad
V_{\rm LP}-V_\beta=\beta(V_{\rm LP}-V_{\rm ref}). \tag{G5}
\]
故理想相对损失在 [0,beta)；这是线性模型结论，未声称真实网络收益保留同样比例。
对实际保存步，精确损失为
\[
tV_{\rm LP}-g_0\cdot s
=t\beta(V_{\rm LP}-V_{\rm ref})-g_0\cdot e. \tag{G6}
\]
其与理想损失之差的绝对值至多 B0。若 t*V_beta>B0，则可严证 g0·s>0。
实际偏移若同时满足缩放盒和缩放 guard，则缩放 LP 的最优性还给 t*V_LP-g0·s>=0。
程序核验上述恒等式和条件，完整报告每个 t 的真实有理损失，不把近似小数当证书。

## 6. 与实际端点筛选的关系

线性 guard 是候选资格门，不代替实际 q+ 端点评价。每个 t 的 F64 偏移须重新核验，不能沿用 t=1 的证书。
未来实验可按固定 k 顺序检查同一原 baseline 的独立候选，并只接受首个同时满足以下条件者：
- 原始全训练域 root CE 严格增加；
- mean quality 不降，mean pixel error 不升；
- 1/4 Armijo：实际根 CE 的保守改善下界至少为 (g0·s)/4，其中 g0·s>0。

若根 CE 由包含区间给出，下界采用 new_lower-old_upper；这样通过才支持真实 CE 改善的比较结论。
质量或像素采用现行精确值时可直接比较；若仅有区间，应使用相应的新下界对旧上界、新上界对旧下界。
这里只把保存参考梯度当作固定预测量。q+ 可能有台阶，且存在参考图/真实图差异，不宣称 g0 是 q+ 的梯度。

若另有可靠曲率、梯度误差及端点误差界，可用
\[
\Delta A_i\ge g_i\cdot s-\epsilon_i\|s\|_2-\tfrac12 L_i\|s\|_2^2-\delta_i^{old}-\delta_i^{new}
\]
给真实门的充分条件；现有保存材料没有提供可用的这些数值界，不臆造它们。
根方向为正、线性 guard 有余量、甚至所有24个字值资格通过，都不能保证八个实际端点中必有成功项。
预定格点全部实际拒绝是合法结果；资源上限导致未完成则必须独立标记，不能称为全拒绝。
三项训练均值通过也不推出逐点不退化、未见分布改善、或递归 NDU 动态全局最优性。

## 7. 工件、成本与原失败

PLAN 与 PROTOCOL 在计算前冻结。RESULT 保存全部24项，含失败、每项成本和完整字值误差。
每种子 CERTIFICATE 给出来源、输入、精确混合方向和恒等式；CANDIDATES 给出8个完整候选 bias 字值及门结果。
代码记录源字节核对、种子准备、每项代数检查、总过程墙钟与进程 CPU、max RSS；计时范围写入 EXECUTION。
所有副作用仅在本补丁独立目录，原 RESULT 与三份原 PROPOSAL 在运行前后检查 SHA256。
9301 原 stored_declared_margin_feasible=false 仍保留；本补丁成功与否不改写这项历史失败。
