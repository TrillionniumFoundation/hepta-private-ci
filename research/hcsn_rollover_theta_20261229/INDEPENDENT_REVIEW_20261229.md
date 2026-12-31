# 独立审查：HX 全局停止证明、正记忆与直接编辑

日期：2026-12-29。审查文件：`HX_GLOBAL_RENEWAL_THEOREMS_ZH.md`、`theta_memory_experiment/{memory.py,qualify.py,README.md}`、`long_duration_fix/upstream/model.py`。第 1–4 节保留首次独立审查结果；获主代理授权后的修复与真实重跑结果见第 5 节。仅修改指定研究原件，未修改主代理已复制的仓库副本。

## 结论

HX 的单调充分条件、Green 正性及无穷时域绝对可积性推导成立；renewal 收缩与输入增益常数成立。原记忆卷积与单位 DC 增益低通已经明确区分，有限保留行也没有被宣传成全局知识保持。发现的 **1 项可复现代码缺陷**及 **3 项数学语义/初始条件**现已修复。修复前执行证据保留在 `INDEPENDENT_REVIEW_PROBES_20261229.json`；修复后资格为 **42/42**。

## 1. 必须修复：门控检查的 delta 不是实际返回的 F64 参数差

审查版本 `memory.py` SHA256 为 `ac921eace464a72dd499112c566dcb7102abd7caf18bec97a010d97fa849179c`。

`preserved_readout_proposal` 检查 `||delta||` 和 `||K @ delta||`，随后直接返回 `theta + delta`。F64 加法舍入会改变实际更新，所以返回对象可能违反两个已检查的约束。这不是未见输入泛化问题：**连声明要保留的同一个 K 都可能漂移**。

可复现输入为 `theta=[[3*S],[S]]`、`K=[[1,-3]]`、`X=[[1,0]]`、`Y=X@theta+0.5`。函数接受的三组结果如下：

| S | 报告的保留漂移 | 实际 `K@candidate-K@theta` 的范数 | 实际更新范数 |
| --- | ---: | ---: | ---: |
| 1e12 | 2.22e-16 | 1.220703125e-4 | 0.527033411 |
| 1e14 | 2.22e-16 | 0.015625 | 0.528716385 |
| 1e15 | 2.22e-16 | 0.125 | 0.515388203 |

保留容差是 `1e-10`；三者均违规。第二组设置 `max_update_norm=.528` 时，报告更新范数 `0.527046277` 通过，但实际更新范数 `0.528716385` 超限。所有输入都是 API 当前允许的有限数。

**首次审查建议：**先 materialize `candidate=theta+delta`，检查 candidate 和实际预测有限性，再用 `actual_delta=candidate-theta` 检查更新预算，用 `K@candidate-K@theta` 检查实际保留漂移，记录最终 `X@candidate-Y`。原 delta 的几何诊断可以保留，但不能替代这些检查。新增大基值舍入回归，同时保留现有失败的 held-out 质量结果。首次审查时尚未改动原实现；后续已按此修复。

现有 37/37 资格的源码 hash 与本次读取的源码一致；这些有限样例并未覆盖本反例，因此旧记录仍可保存，不能继续说其原接口已检查所有返回候选的实际保留与更新半径。

## 2. 证明需要补明的三点

1. **变分不等式在边界的解释。**定理 1 中 E 为 C1、分区 C2，通常在 V=b 没有经典二阶导数。写成“V>0 上满足经典 max 方程”不精确。建议说明 V≠b 时为经典方程，全域为障碍问题的验证解（或以等价 proper min 方程表述粘性解）。现有广义 Itô 验证路线正确，不受此措辞修正影响。
2. **低通初态。**第 3.1 节由输入 `s(t)∈[0,1]^d` 推出所有 memory state 在该立方体内，还需明确 `m_j(0)∈[0,1]^d`。同初态两输入的增益不等式本身不需要该范围，但不变域结论需要。实际资格用初值 0.2，满足该条件。
3. **时钟局部可积性。**第 3.2 节的 `v(t)>0` 可测还不够；需加 `v∈L1_loc`，保证每个有限物理时刻的 `A(t)=integral_0^t v` 有限，且得到与给定初值一致的绝对连续解。`v(t)=1/t` 在零点附近是遗漏条件的反例。加入局部可积条件后给出的时间重参数化和增益推导成立。

多参数梯度式 (8) 最好顺带注明采用哪个诱导矩阵范数，或明确逐参数坐标使用该界；这属于定义补齐，不影响标量参数版本。

## 3. 已独立确认成立的关键环节

- 在 `R≤p`、`qR≤c` 下，违约前现金流 `H(t)` 非降，存活到期有非负终端跳增；同噪声 GBM 耦合因此给出债券价格非降、运行收益严格增加。
- 光滑粘贴积分等于零、运行收益严格增加及 `eta>1` 给出唯一变号点与 `H(x)>0`。因算子分解为 `D(∂-eta)(∂+gamma)`，文中的一阶关系和正 Green 表达符号正确。
- 有界债券现金流使 `|g(V)|≤A+delta*V`；`E integral_0^∞ exp(-rt)|g(V_t)|dt≤A/r+V`。股权线性增长界与 `E exp(-rT)V_T=V exp(-delta*T)` 足以完成原验证的尾项处理。这里 r、delta 均严格正。
- renewal 的矩阵测度上界、不同输入 forcing 界及当前参数的 `lambda=.5,L=1` 正确；结果限于给定状态核，未扩大为任意 residual 网络。
- 显式对数网格的解析带界、截断尾界及归一化后 `2*(T_h+D_hN)` 误差界一致；有限精度和严格实数界已经分开表述。
- 记忆 `step` 是 `dq=-rate*q+u`，`lowpass_step` 是 `dq=rate*(value-q)`。独立单模态数值例 `rate=2,weight=1` 得 `r(0)=1`，但持续单位输入的原卷积趋于 0.5，低通趋于 1，符合文档。
- 原记忆核的有限时域误差、低通 BV 输入的积分分部误差式正确。文档没有把 Brownian 路径当成 BV，也没有从 relaxation 的统一误差推出 impulse-kernel 导数的逐点误差界。
- 直接编辑资格中 fit 改善、test SSE 恶化、候选未采用、改变时钟破坏固定行保持的事实全部保留；“零梯度更新”仅用于有外给目标的固定特征线性求解，未宣称得到全模态知识。

## 4. 长 dt 补丁再审

审查的候选 SHA256 为 `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3`。当前代码已经屏蔽未选 Taylor 分支：`series_gap=where(near,gap,0)`；因此 dt≈1e20 时不会先在未选分支生成三次多项式溢出。远离零的指数输入为 `-abs(gap)≤0`，并以较慢衰减缩放，避免原 `exp(+abs(gap))*0`。

相等率附近仍选 signed Taylor 分支，保持对应局部一阶/二阶路径；未选尾部分母在近零处置为 1，不会产生 0/0。对本测试中有限且可由 F32/F64 表示的 dt≈1e20，静态审查未发现新的必然非有限项。是否通过 Torch Hessian 路径仍以主代理冻结 Colab 的实际测试回执为准，本次没有再次执行 Torch。

若配置值本身无法被选定 dtype 表示，或用户传入非有限控制，则是另一个入口合同问题；不能把此补丁解释成任意数学实数下的机器可表示性保证。

## 5. 授权修复与最终资格

`preserved_readout_proposal` 现在先生成实际 F64 候选，再对该候选的参数差、保留输出差及目标残差进行检查与记录。非有限候选、输出、范数或预算被拒绝；`proposed_delta_norm` 和 `linearized_affine_retention_error` 仅作为原 delta 的诊断。

实际运行命令为 `OPENBLAS_NUM_THREADS=1 python research/theta_memory_experiment/qualify.py --output research/theta_memory_experiment/qualification.json`。本地 CPU F64 运行 **42/42**；新增 5 项分别为返回诊断一致性、上述 3 个保留舍入反例以及实际更新范数超限。最后一项把保留容差放宽到 1，独立检验更新半径，拒绝理由确认为实际更新范数超限。

修复后仍记录独立测试 SSE 从 `0.0005597640224` 恶化到 `0.9458473568`，`heldout_quality_gate_passed=false`、`candidate_admitted=false`。这些门控修复没有把局部线性编辑提升为全局语义保持或学习优势。

证明现在将 (3) 的经典方程限制在边界两侧；全域采用 `C1 ∩ W2,1_loc` 的弱互补和广义 Itô 验证，说明边界没有导数跳跃原子、未停止 GBM 的单点占据时间为零。另明确低通的初始立方体条件和正时钟的 `L1_loc` 条件。

| 最终文件 | SHA256 |
| --- | --- |
| `theta_memory_experiment/memory.py` | `e976e759765940cd8b17fc862a07604adf380b96c06a233eac315334e29bee5b` |
| `theta_memory_experiment/qualify.py` | `f99a5d9af56735317c7923f56de9679af617c6e70479ef4c5b81b2ef0503116b` |
| `theta_memory_experiment/qualification.json` | `df5ff7df16b678f7ad5380891677e300cf4a4ea86de30c2536bc27cd6aac7af8` |
| `HX_GLOBAL_RENEWAL_THEOREMS_ZH.md` | `ffc5937b023569c2a6c7c18409a2e553613fd51eaf4b1e2a000268d1732e480e` |

原 37/37 的 `qualification.json` 已逐字保留为 `qualification_v3.json`，SHA256 为 `3ae5f5af66130393926532c325d501cfafbfc977d719f76447e4d69844554716`。更早 v1/v2 也未覆盖。上述 SHA256 是文件内容摘要，不是 Git 提交 SHA；远端提交由主代理统一处理。
