# 零新增乘子证明什么，以及下一步应核哪一类共享关系

## 已有数据所支持的命题

设旧外松弛
\[
P=\{x\ge0:Ex=e,\ Fx\ge f\},
\]
新增560行记为 \(Ax\ge b\)，于是 \(P_{\rm TV}\subseteq P\)。两者优化同一线性目标 \(c^\top x\)。一个扩展系统的对偶证书为
\[
z\ge0,\quad w\ge0,\quad
E^\top y-F^\top z-A^\top w-c=d\ge0,\qquad
B=e^\top y-f^\top z-b^\top w.
\]

**命题。** 若已逐项严格验证 \(w=0\)，则 \((y,z)\) 是旧系统的有效对偶证书，且 bound 仍为同一个 \(B\)。

**证明。** 把零向量代入两式即得到旧系统的完整列条件与目标。对于任意 \(x\in P\)，
\[
c^\top x
=e^\top y-(Fx)^\top z-d^\top x
\le e^\top y-f^\top z=B.
\]
所有不等式只使用旧系统约束、\(z,d,x\ge0\)，完全不使用新增560行。证毕。

本包不是仅在文字中引用这个命题：它由 NUMERICAL hex 重建全部对偶，先完成4184行系统的原尺度还原与424列修复，再删掉560个严格零乘子并重算旧系统全部424列和目标。只有正常运行后，才能把命题绑定到实际 certificate。

ROOT 的原件只读摘要曾报告新候选 upper 较旧值降低约 \(5.3991\times10^{-6}\)，并发现560个新增 repaired z 均零。该摘要不是接收器的成功结果；实际输出将逐项有理确认或拒绝。若确认，这个减少应归为“更强的旧 LP 对偶证书”，不能归为“TV 限制收紧了最优值”。

## 零乘子不意味着约束冗余

即使一个对偶证书是最优的，某条新约束的零乘子也不能证明该约束由旧行蕴含。例：旧类 \(0\le x,y\le1\)，目标最大化 \(x\)。加入 \(y\le1/2\) 严格缩小可行域，但仅使用旧 \(x\le1\) 即有最优值1的证书，新行乘子为零。

在本次证书中，尚且没有旧/新 LP 的精确 primal 与 dual 相等证明。因此不能从零乘子推出两个 LP 的最优值相同，也不能推出全部560行恒不活跃；数值 active/slack 和 dual support 亦非同一命题。

原有一般五动作例已说明：单坐标 Lipschitz 加每节点 P21 比率限制，不自动推出同 RHS 的全部双动作子集界。但那个例只涉及两节点简单类，未满足本 catalog 全部8 contexts、flow、quality、alias 和 tangent 行，因此也不能把它当成当前完整 P 的非蕴含证据。两种方向都应保留。

若未来确需证明某个新行 \(a^\top x\ge\beta\) 对旧 P 冗余，一份可直接有理验算的充分证书为
\[
a=E^\top\lambda+F^\top\mu+\nu,\quad
\mu,\nu\ge0,\quad
e^\top\lambda+f^\top\mu\ge\beta.
\]
对任意旧可行 \(x\)，右侧逐项相乘即可得到新行。对560行逐个找到这样的证书才是行蕴含路线；本包未求这些证书，也未把当前 zero-support 向量冒充它们。

## 当前证书真正没有恢复的共同参数语义

原同 reach siblings 的88B actor features 已逐字相同；320个方向已有160条 E 行表示，ROOT 已通过 sibling320 v2 接收。再添加它们没有作用。原280个 root singleton Lipschitz 也已经保留，本次560只把五动作概率的子集差补成同常数 TV 约束。这些都是共同参数 law 的必要条件。

必要差界仍不等价于一个共同参数头。原固定 catalog 的确切模型为
\[
q_{n,i}=\frac{1+11p_{n,i}}{16},\qquad
p_{n,i}=\frac{\exp((3/2)\tanh t_{n,i})}
{\sum_j\exp((3/2)\tanh t_{n,j})}.
\]
相同的80个 state weights 及10个预算相关 offsets 必须同时产生所有节点的 \(t_{n,i}\)，并满足原 hexagon 与 box4 lift。旧 occupancy 外松弛只保留部分必要关系，不能从逐对距离界恢复共同 affine map、非线性激活与 normalization。

一个精确必要等式可写成：任取参考动作4，由 \(p_i=(16q_i-1)/11>0\)，必须存在同一批可实现参数，使所有节点同时满足
\[
\log\frac{p_{n,i}}{p_{n,4}}
=\frac32\bigl(\tanh t_{n,i}-\tanh t_{n,4}\bigr).
\]
这里 \(t_{n,i}=w_i^\top h_n+a_i\) 在 root、\(t_{n,i}=w_i^\top h_n+b_i\) 在 child，且同一个 \(w_i,a_i,b_i\) 跨全部 contexts 使用。不能为每个 context 各复制一组独立参数后宣称原共享类已恢复。

该等式揭示实际缺口，却不直接给廉价线性 cut：softmax 的共同平移自由度、tanh 的非线性、不同 reach 的占用量乘积都需同时处理。把每个 node 的 logit 当独立变量、仅加入宽泛区间，会再次产生松弛。未经验证的数值 activation fit 也不构成不可实现证书或有效 global upper cut。

## 一条应优先审查的后续路线

在继续追加 LP 行之前，应以已保存的 LP numerical point 作为待验对象，检查“全体节点能否由同一90参数实现”这一明确问题，并把结果限定为可实现性诊断。若要把诊断转成新全局上界，必须提出对原整类成立的有理外包围，例如对共同 affine activations 建立有限 box 分区，在每个分区内给 tanh/exp 的严格包围并保持同一参数变量；对全部分区取上界最大值才能覆盖原域。

这条路线的收益来自共同参数的非矩形可实现性，不来自反复缩小已知 \(17/221184\) 的 variance-free tangent 网格误差。其代价也真实存在：90维 box/hexagon 全局分支最坏指数增长，分区数不能藏在单次 LP 的旧4秒菜单内。没有完整覆盖与每分区有效证书时，只能称局部诊断或未闭合研究，不能宣称 global convergence。

因此本轮不启动新的拟合、分支或 LP。先完成当前 zero-support 的严格接收并保留其有限结论，再由 ROOT 为有实质共同参数约束的新实现独立冻结源码、菜单、预算和失败语义。当前32κ、三个 profile、已证下界和旧上界来源均不改变。
