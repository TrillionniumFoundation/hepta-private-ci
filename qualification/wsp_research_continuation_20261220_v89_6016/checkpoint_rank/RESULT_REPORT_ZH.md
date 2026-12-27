# 真实 Pocket4 保存响应的最小秩：四个固定列已给出严格障碍

## 这次新增了什么

当前 Pocket4 `scorer.1` 的适配器为 A∈R^(2×768)、B∈R^(4×2)。对已经明确提出的层内目标——在保存的 ACT 输入上恢复父响应，在保存的 PRICE 输入上保留当前响应——本次从运行前固定的四个输入列得到**精确秩 4**。因此，任何 rank 2 或 rank 3 的实数线性适配器都不能精确满足这个目标；这个结论允许同时修改 A、B，并非只限制固定 B 的编辑。[原结果](RESULT.json)、[运行前协议](PROTOCOL_FROZEN.json)

已有 V75 结果证明完整 K=[G,N] 的 504 列精确线性无关，因而任意四行目标均可由某个四行有效矩阵实现。结合本次必要条件，**这批实数层响应等式所需的最小适配秩就是 4**。V75 是先前独立执行，本次没有重新消元。[V75 原报告](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/51247127161449ca403c7465b168135e280e6375/qualification/wsp_research_continuation_20261220_v72_6016/rank4_workspace_v75/RESULT_REPORT_ZH.md)

这解决的是一个确定的表达范围问题。精确层内匹配比最终标签正确、收益改善更强；不能由此推出 rank 2 无法获得有用的近似、无法改善 NDU，或生产模型应立即升级容量。本次得到的通用平方误差下界约为 1.03596×10^-16，很小且刻意保守，不能用它声称 rank 2 的实际质量差距很大。[原结果](RESULT.json)

## 固定目标与证明

令父、当前有效适配增量分别为 Dp=Bp Ap、Dc=Bc Ac。保存的 ACT 特征为 G∈R^(768×280)，PRICE 特征为 N∈R^(768×224)。这些列来自 40 和 32 个样本各自的 7 个 marker，不是 504 个独立行情样本。目标为

\[
D G=D_pG,\qquad DN=D_cN.
\]

协议在计算前固定第一条 ACT 样本的前两个 marker，记为 G₂，以及第一条 PRICE 样本的前两个 marker，记为 N₂。原 packed 顺序中它们对应样本 32 和样本 0。没有扫描后选取最有利的子式，也没有零子式后的备选规则。

选出的四列目标矩阵为

\[
Y_4=[B_pA_pG_2\quad B_cA_cN_2]
=[B_p\ B_c]
\begin{bmatrix}A_pG_2&0\\0&A_cN_2\end{bmatrix}.
\]

实际的三个因子行列式均非零，直接对 Y₄ 进行 4! 项排列求和得到的行列式也与三者之积完全相同。令 S=2^149，将每个原始有限 F32 字解码为整数 Sx；则 Y₄ 的整数分子按 S³ 缩放，其行列式按 S¹² 缩放。所有非零判定在任意精度整数上完成，没有 SVD 阈值、浮点容差或素数选择。[实现](exact_saved_response_rank.py)

对任意 rank(D)≤3，rank(D[G₂,N₂])≤3，而 rank(Y₄)=4，所以等式不可能成立。反过来，由既有 rank(K)=504 可取实数左逆 K†，满足 K†K=I₅₀₄；定义 D=YK†，即得 DK=Y。D 只有四行，所以秩至多 4；本次子式又迫使它至少为 4。这一充分必要性没有声称范数预算、机器舍入、父模型保护或端到端质量也自动通过。

### 保守的数值下界

设 Y₄ 的奇异值为 σ₁≥σ₂≥σ₃≥σ₄>0，T=||Y₄||F²。由三个非负数的算术几何平均不等式，

\[
\sigma_1^2\sigma_2^2\sigma_3^2\le(T/3)^3,
\qquad
\sigma_4^2\ge\frac{27\det(Y_4)^2}{T^3}.
\]

任意秩至多 2 的四列响应 Z 满足

\[
\|Y_4-Z\|_F^2\ge\sigma_3^2+\sigma_4^2
\ge\frac{54\det(Y_4)^2}{\|Y_4\|_F^6}>0.
\]

第一步是最优低秩逼近的标准结论；也可用 Z 的至少二维右零空间及 Y₄ 的最小两个奇异值直接得到。实际脚本没有计算奇异值，而是把最后的表达式保存为精确分数及仅供阅读的小数。该弱界没有证明实际最优 rank 2 误差接近下界。

## 实际执行与成本

一次固定执行 exit 0；结果 9,913 字节，SHA-256 `3b3f15cea2c3bf50efa138621860971c02e5db13b27d39a27284cec00aefd454`。科学执行解码 6,160 个 F32 字，做 8 个长度 768 的精确目标点积、32 个 B×AX 乘积、4 个小行列式，并核对 72 份保存特征切片的原 SHA。没有构造候选，没有新激活捕获、模型前向、梯度、参数写入或网络调用。[完整执行回执](EXECUTION_TOOL_RECEIPT.json)

源码 CPU 0.013481413 秒、wall 0.017060339 秒，计时截至结果序列化前；工具观察的完整进程 wall 约 0.06485 秒。峰值 RSS 15,992 KiB。运行使用当前工作区 CPython 标准库，CPU soft/hard 4/5 秒、AS 128 MiB、FSIZE 1 MiB、alarm 10 秒。这不是云 GPU 实验，也不冒称 HeptaRuntime 的资源分配回执。

当前 adapter 9,988 字节、SHA `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0`；父 adapter 9,572 字节、SHA `52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73`。本次协议另外绑定已有源码、原 packed 特征、worklist 和先前因子秩原件，共 8 件、1,831,322 字节。输入在计算前后逐字相同。

## 对后续修复和公平比较的直接影响

若 Agent 选择“精确恢复上述响应”作为子目标，应在进入梯度训练或直接求解前执行表达范围检查。本例中，继续在 rank 2 上追求该等式的零残差不会成功。可以保留 rank 2 改成明确的近似质量目标，或者声明 rank 4 的新候选族并与同为 rank 4 的传统训练对照。

rank 4 工件比原模型多 1,544 个 F32 因子参数；因此跨容量比较不能把全部收益归因于直接编辑算法。原 loader 仍严格要求 rank 2 的 PROFILE；类支持 rank 4 并不等于生产模型已经支持或采用该工件。[绑定模型源码身份](PROTOCOL_FROZEN.json)

生产 forward 的真实顺序是两次 F32 线性运算后加到 base 指定行。本证明把存储数值解释为实数，不把两次舍入运算等同于一次有效矩阵乘法。后续仍需对独立 loader、完整模型、原 ACT/PRICE 任务和候选诱导的全局目标分别验证。

## 复现入口

完整原始输入沿用已交付的 `Hepta_Pocket4_Rank4_Actual_Budget_Complete_20261220.private.zip`，其历史交付 SHA 为 `693d375ecdd3b22a731cfa10818c5e88fd9c2bee4100e830abeea464510ed8a4`。包内路径为 `root_wsp_v72/rank4_workspace_v75/inputs/`；本次没有复制或重新制造原参数包。[原始私有包](https://chatgpt.com/library?file_id=libfile_fde3_f-cddc268c21a48191afb41a6884c241fb_8da960a3c0b48191a74898256d846263&account_id=personal)

在新的结果路径运行：

```bash
python exact_saved_response_rank.py \
  --protocol PROTOCOL_FROZEN.json \
  --input-root /path/to/extracted/root_wsp_v72/rank4_workspace_v75/inputs \
  --output /path/to/new/rank_result.json
```

协议逐 SHA 绑定输入和源码，输出文件必须不存在。复现运行有自己的计时和进程身份；原结果不会被覆盖。
