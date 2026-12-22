# HCSN realized-feature 下降界：独立数学与源码静审

日期：2026-12-21（America/New_York）。审阅者：`/root/research_evidence`。本次只检查代数、常数、边界和保存算术诊断源码，没有执行模型、回归求解、训练或保存数据重算。

## 结论

两种下降界的常数与充分条件均正确。任意保存目标位移的形式不需要假定原线性求解无残差，适合本次既有工件诊断。它是此前 HCSN 审计中理想目标 feature 下降及求解残差项之外的实现误差延伸；不等于新的训练成功、泛化、全策略收益或速度证明。

## 1. 固定头的全局二次上界

令固定头的 logits 为 $z=W^T f+b$，$A=WW^T$，$p=\operatorname{softmax}(z)$，$g=W(p-e_y)$。偏置固定，不影响下述 feature 导数。

softmax CE 的 Hessian 为 $W(\operatorname{diag}p-pp^T)W^T$。由于 $\operatorname{diag}p-pp^T\preceq I/2$，对任意 feature 位移 $h$ 都有

\[
L(f+h)-L(f)\le g^T h+\tfrac14 h^T A h.
\]

这里是固定头、同一标签和同一 feature 坐标下的全局上界，不要求位移足够小。完整 HCSN 动力学必须实际产生所比较的 feature。

## 2. 任意目标位移与自由运行误差

令 $\delta=f_{\mathrm{target}}-f_0$，$e=f_{\mathrm{free}}-f_{\mathrm{target}}$，并定义

\[
m=-g^T\delta-\tfrac14\delta^TA\delta,\qquad
r=g+\tfrac12A\delta.
\]

将 $h=\delta+e$ 展开，得到

\[
\Delta\mathrm{CE}\le -m+r^Te+\tfrac14e^TAe.
\]

设 $R=\|r\|_2$、$L_A\ge\|A\|_2$、$\varepsilon=\|e\|_2$，则右端不超过

\[
-m+R\varepsilon+\tfrac14L_A\varepsilon^2.
\]

当 $m>0$ 时，足够条件确为

\[
\|e\|_2\le
\frac{2m}{R+\sqrt{R^2+L_A m}}.
\]

该表达是二次方程正根的有理化写法，常数 2 正确。在本 CE 构造下，$m>0$ 不会遇到分母同时为零；若 $A=0$，则 $W=0$、$g=0$，从而 $m=0$。对称矩阵的最大绝对行和在精确算术下可取作 $L_A$，不需要特征值分解。

保留有方向的条件 $r^Te+e^TAe/4\le m$ 通常比范数球宽松。充分条件失败只表示这个保证未成立，不能据此断言实际 CE 必然增加；更不能单独确定唯一故障原因。

## 3. 精确 ridge 方向特例

若 $d=-(A+\lambda I)^{-1}g$、$\lambda>0$、$0<\alpha\le1$，取 $\delta=\alpha d$，则

\[
m=B_\alpha=
\alpha[(1-\alpha/4)d^TAd+\lambda\|d\|_2^2],
\qquad r=g+\alpha Ad/2.
\]

当 $d\ne0$ 时 $B_\alpha>0$，代入上一节即为原提议半径。$d=0$ 或 $\alpha=0$ 不主张严格进展，不能继续无条件使用可能出现 0/0 的半径式。实际保存方向含线性求解与乘法舍入时，使用上一节的任意 $\delta$ 形式更准确，不需要重解回归或忽略原残差。

## 4. 已读源码与静态核对

完整阅读的分析器：

- 路径：`/workspace/scratch/d01ae8c518bc/hepta-delivery-work/analyze_saved_realization.py`
- SHA256：`b62a2101014eaf16abfb16af269b95e233e1729a649485aba270f5c738394124`

另外核对固定 6fb 快照中的 `tools/hcsn/reachable_inverse_20261221/reachable_targets.py`：原保存 adjusted displacement 是 capped direction 乘逐样本共同 beta，candidate 的实际目标位移为 scale 乘该 adjusted displacement。分析器对 CSV 和 scale 的使用与此一致，并核对保存的逐例目标 CE。

静态未发现阻断问题。分析器核定原 ZIP、原 model/header、完全不变的 90 个 head 参数、256 个原注册样本及顺序；对 4 个原候选消费保存的 free features。它分别计算任意目标位移的 margin、方向项、二次项、直接二次上界，并核对分解一致性、原目标 CE 和原候选均值。只有 margin>0 才计算正半径，符合本诊断的充分条件范围。

该代码不导入实验模块，不执行 HCSN 动力学，不拟合、改候选或选择新参数。它仍做实际算术：256+1024 次 affine-head 重构、1024 次 target-logit 计算、256+1024+1024 次 softmax/CE。准确口径是 **0 次新的完整 HCSN/dynamics forward，新增 1280 次 affine-head 重构、1024 次目标 logit 计算和 2304 次 CE**，不应写成全部模型相关计算为零。

## 5. 数值与结论边界

分析器使用 Python F64、`math.fsum` 与按规模放大的 $10^{-11}$ 检查容差，报告也明确不是区间算术。浮点构造的 Gram 与行和没有外向舍入，因此上述精确数学定理与本次浮点诊断要分开：保存数据在容差内符合不等式，不等于取得每个实数或 F64 操作的严格区间证书。

本审阅没有重新运行数据计算，也没有独立复核新 SUMMARY 的计数。实际 1024 条诊断、充分条件命中数、原样输入身份、耗时及退出码由主代理的独立执行记录提供。已有四个候选的训练/开发质量结论不因本静审改变。
