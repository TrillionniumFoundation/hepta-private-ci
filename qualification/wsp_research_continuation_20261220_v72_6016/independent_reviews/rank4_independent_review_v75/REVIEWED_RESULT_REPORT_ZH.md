# Pocket4 保存输入的 rank-4 兼容性：精确满列秩已判定

## 结果与范围

固定原始 Pocket4 `scorer.1` 输入组成的实矩阵 \(K=[G,N]\in\mathbb R^{768\times504}\) **具有精确列秩 504**，其中 ACT 的 \(G\) 有 280 列，PRICE 的 \(N\) 有 224 列。因此 \(G\)、\(N\) 分别满列秩，它们的列空间交集为零。这闭合了这批保存输入上任意四行实数目标的线性可表示性问题。[实际结果](actual/RESULT.json)

本次运行没有构造新参数，也没有执行完整模型、梯度训练或 HIA。满秩成立并不保证最小编辑的幅度合格、F32 存储后约束成立，或新行情上的收益提高。下一步应构造明确的孤立候选，逐项测量这些差距，不能把线性存在性当成质量验收。[终态](actual/TERMINAL.json)

实验身份为 `wsp601614-pocket4-rank4-mod65521-workspace-v75`。这是当前工作区的独立 CPU 诊断，不是 HeptaRuntime 云运行资格；原来的云任务身份和未决历史没有被改写。旧有分数消元运行在证据容量门停止，保留的 34 列下界仍是那次原结果；本次使用另一份事先冻结的固定素数协议完成判断。[冻结协议](frozen/PROTOCOL_FROZEN.json)、[运行意图](EXECUTION_INTENT.json)

## 真实输入和参数谱系

输入来自已保存的 72 次 `EVAL_NO_GRAD` 完整模型捕获：32 个 PRICE 样本、40 个 ACT 样本，每个样本保留七个 marker 的 768 维原始 F32 输入。所有 marker 均有效，qtype 为 choice。原始 packed 顺序是 PRICE 后 ACT；科学矩阵的列顺序明确重排为 ACT 的 280 列，再接 PRICE 的 224 列。这里的 504 列并不是 504 个独立市场样本。

原始 packed 文件为 1,548,288 字节，SHA-256 `eeb36a25f751bccd1b42afd0102d9c202f82546fc738eb2f4bf8032fb1086902`。完整的 14 项输入共 2,410,316 字节，包含全部 72 个原始 receipt、捕获清单的 937 项记录、当前和父 adapter、各自 manifest、源码及已保存的 B 秩结果。原 `admit/recheck` 校验逐项绑定原字节、顺序、样本身份、因子形状与来源，计算前后均保持一致。[输入绑定源码](frozen/source/modular_cloud_binding.py)、[完整输入索引](SOURCE_FREEZE.json)

| 项目 | 原始身份 |
|---|---|
| 当前 adapter | 9,988 B；`94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 父 adapter | 9,572 B；`52adec4b889f2898d554877e3534f3121503f88850920868e9adc5b6547a7a73` |
| `scorer.1` 两套原 A/B | A 为 2×768，B 为 4×2 |
| 既有 B 秩前提 | 父 B 秩 2、当前 B 秩 2、二者并列秩 4 |
| 共同 base_id | `24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7` |

本次只读取这些保存输入；没有重新连接 Pocket4 的行情 socket、导入其模型源码、调用驻留模型或改变训练状态。

## 精确满秩的数学依据

### 从 F32 原字到整数矩阵

每个有限二进制 F32 数 \(x\) 都满足 \(2^{149}x\in\mathbb Z\)。因此以原始浮点**存储值**为实数定义的矩阵 \(K\)，具有整数提升

\[
M=2^{149}K\in\mathbb Z^{768\times504}.
\]

使用运行前固定的素数 \(p=65521\)，对 \(M\bmod p\) 消元。没有尝试其他素数，也没有把浮点近似 rank 或阈值 SVD 当作精确证明。科学实现从原始符号、指数、尾数直接获得整数余数，负零自然映射为零；非有限输入会拒绝。[科学实现](frozen/source/modular_certificate.py)

本次 504 个 pivot 全部非零，未发生行交换，选中原特征行 0 至 503。对应 504×504 子矩阵的行列式满足

\[
\det M_{0:504,:}\equiv2299\pmod{65521},
\]

所以该整数行列式不为零，继而该实数子式不为零，故 \(\operatorname{rank}_{\mathbb R}K=504\)。本次完成了固定素数的试除检验，单次固定素数的非零子式已经足够；无需把素数上的秩与实数秩无条件等同。

### 独立原字重建与分解核验

保存的主矩阵来自一条向量化 F32 原字解析路径；另一路逐个解析所选行对应的 254,016 个原始 F32 字，从原字重新构造所选子矩阵。后者与保存的 \(L_{\mathrm{top}}U_{\mathrm{top}}\bmod p\) 完全相同。\(L_{\mathrm{top}}\) 为单位下三角，\(U_{\mathrm{top}}\) 为上三角且对角全非零。[实际结果](actual/RESULT.json)

乘积使用 int64。所有乘加项为非负且小于 \(p\)，每个长度 504 的精确点积至多为

\[
504(65520)^2=2{,}163{,}606{,}681{,}600<2^{41}<2^{63}.
\]

因此该 int64 矩阵乘积不存在有符号溢出；再取模得到的比较是在整数语义下进行。独立解析与乘积核验属于同一次事先声明的科学执行，并非事后再做一次消元。

## 对恢复 ACT、保护 PRICE 的直接含义

令原当前有效增量 \(D_c=B_cA_c\)，父增量 \(D_p=B_pA_p\)。考虑明确的层内目标

\[
D_*G=D_pG,\qquad D_*N=D_cN.
\]

由于 \(K=[G,N]\) 满列秩，对任意四行目标 \(Y\) 都存在 \(D\) 使 \(DK=Y\)。结合已经绑定的 \(\bar B=[B_c\ B_p]\in\mathbb R^{4\times4}\) 可逆性，任意这样的 \(D\) 均可写成 \(\bar BF\)。所以允许这套 rank-4 表达类后，上述有限输入合同在**实数层响应**意义下可行。

令 \(P_N\) 为 \(\operatorname{col}(N)\) 的正交投影，\(V=(I-P_N)G\)。因为 \([G,N]\) 满列秩，\(V\) 的列秩为 280。满足 \(\Delta N=0\)、\(\Delta G=(D_p-D_c)G\) 的唯一最小 Frobenius 有效编辑为

\[
\Delta_*=(D_p-D_c)G\,V^\dagger.
\]

相应因子可取

\[
F_*=\begin{bmatrix}A_c\\0\end{bmatrix}
+\begin{bmatrix}-A_cG\\A_pG\end{bmatrix}V^\dagger,
\qquad D_*=\bar BF_*.
\]

此处没有实际求 \(P_N\)、\(V^\dagger\) 或 \(F_*\)。这条数学后果只改变了此前“兼容性未决”的状态，尚未给出数值条件数、候选幅度或存储误差。

## 实际成本与证据

| 项目 | 实际值 |
|---|---:|
| 科学分支 CPU / wall | 3.728798483 / 15.105402866 秒 |
| 从入口首次导入起的源码 CPU / wall | 7.158390376 / 24.518278923 秒 |
| 完整进程自身 user / system CPU | 5.161998 / 2.103845 秒 |
| 完整进程自身 CPU 合计 | 7.265843 秒 |
| 进程峰值 RSS | 58,280 KiB |
| 固定素数 / 已完成 pivot | 65,521 / 504 |
| 主路径 F32 原字 / 独立路径原字 | 387,072 / 254,016 |
| 消元乘积项 / 减法取模项 | 各 76,271,160 |
| 独立 PLU 点积乘积项 | 128,024,064 |
| 运行时文件哈希检查 / 读取字节 | 3,288 / 252,708,520 |
| 新目标点积、Gram、候选、模型前向、训练、HIA | 全部 0 |

各时间范围嵌套，不能相加。源码计时不含计时器前的解释器启动，完整进程 rusage 另列；wall 包含共享宿主上的等待，不能当作独占 CPU 时间。本次原过程返回 exit 0，终态 `COMPLETED`，没有待处理证据、来源变化或被拒绝的网络/进程调用。[外层执行记录](EXECUTION_TOOL_RECEIPTS.json)、[终态](actual/TERMINAL.json)

环境为独立观察到的 CPython 3.12.16、NumPy 2.3.5、threadpoolctl 3.6.0、单线程 OpenBLAS 0.3.30；未安装依赖。导入前核对任务源与 Python 可执行文件，随后核对实际映像来源及运行前后相同身份。CPU 合作门 40 秒、soft/hard 45/46 秒、AS 1 GiB、单核、nice15、FSIZE 4 MiB、wall alarm60秒及外层65秒终止门保持。上述进程门不是宿主全局隔离声明。[入口](local_entry.py)、[独立静审](LOCAL_WRAPPER_INDEPENDENT_REVIEW_ZH.md)

保存八件二进制证明对象共 5,374,204 字节，另有 32,256 字节、1,008 帧的 pivot trace。原始对象、逐帧摘要、索引、运行前后映像、结果与终态都保留。root 的后验读取只检查保存对象的大小、SHA 和 trace 分帧，没有再执行 LU 或 PLU 科学计算。[证据索引](actual/EVIDENCE_INDEX.json)、[后验字节检查](ROOT_BYTE_REVIEW.json)

| 关键文件 | 字节 / SHA-256 |
|---|---|
| 冻结协议 | 9,922 / `970d5f267987debf521ead5e61fbb6424e1f1390ec48b168a7b05d9fd1d16b24` |
| 入口 | 6,090 / `704303cb36c11c7c022fd739ddf5639d2fbcd2636501df23306d6dccc10aed7c` |
| 实际 RESULT | 5,078 / `84a4551c52a824ebfe31c801a56ea3618b1d3ea6974fd5366575618c5c56d084` |
| 实际 TERMINAL | 786 / `3bd7046732a2051c901eeb8d29336e79df1ab246442247bcfe6d8aa2cf7ec81d` |

## 尚待闭合的真实候选问题

原 `RowLoRALinear.forward` 明确先执行 \(xA^\mathsf T\)，再执行结果与 \(B^\mathsf T\) 的乘积，最后加到 base 的指定四行，没有隐含 LoRA scale。然而 `TradingDecisionCell` 要求 profile 与固定 rank2 的 `PROFILE` 完全相等；当前 `ResidentDecisionCell` 先调用该构造器，再添加 ACT/ESCALATE 适配器并设置 resident profile。类本身允许 rank4，不等于生产 loader 已允许 rank4。因此新候选须有独立版本的 profile、loader 与容量对照，不能直接替换现有 adapter。[绑定的模型源码](inputs/model_source.py)、[resident 源码](inputs/resident_model_source.py)

rank4 会把总适配参数从 2,379 增为 3,923，增加 1,544 个 F32 参数、6,176 个数据字节。两次 F32 线性计算也不等价于实数有效矩阵的一次乘法。后续应在固定原输入上同时报告实数参考误差、F64 求解误差、F32 因子误差以及实际后端的层输出差异；再检查完整模型、同容量训练对照与新数据目标。原合同的有效权重范数限制须按真实 base 加适配器得到的机器有效权重，与实际保存的父 effective anchor 比较，不能用因子范数或实数 BA 替代该生产口径。[原始 anchor 清单](inputs/head_manifest.json)

本次的实质进展是消除了真实保存输入上的线性可表示性障碍，并给出了可以构造和验证的明确方程。是否值得替代训练，仍应由后续同目标、同支持或同容量的实测质量和完整成本来判断。

