# 完整 He–Xiong 金融核、神经扩展及实际接线补核

本补核使用主线固定提交 `45f4d808197b04a6a68ba4b2ac3d6f0c80944573` 和既有研究提交 `d6bb277d16ff65ca9af6e193a53b8b6387b49552`。只读源码、原记录和压缩归档，没有新运行金融定价、梯度或训练实验。完整记录见 `FINANCIAL_KERNEL_RECORD_REVIEW.json`；其生成程序为 `review_financial_kernel_records.py`。

## 1. 存在完整金融公式实现

**仓库已经有原 He–Xiong 模型的债价、自由边界、股权价值及局部自动微分实现；不能把整个仓库概括为只有二次 Call 或平滑风险函数。** 主线源为 [R11 kernel.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py)。Git blob 为 `509a4811d9f6ac9b96ef8933e82bd8ad6045f040`，11926 bytes，SHA256 为 `1a7fb9480bca8fd127241b2488834bc682626f817469f8a69e07097f74adf4b6`。

| 原模型构件 | 实际源码定位 | 本轮确认的实现 |
|---|---|---|
| 式 12 的静态自由边界 | `FullHX.__init__`，113–131 行 | 九参数、流动性贴现率、债券期限、rollover 项及 B 差商共同构成分子/分母；并检查正边界与局部停止域 |
| 首达概率 F 与贴现首达量 G | `first_hit`，146–151 行 | 两项正态 CDF 公式和指数尾项 |
| Appendix A 辅助项 | `B`，133–144；`A`，153–173 行 | 差商及可去奇点附近的导数积分评估 |
| A7 股权表达式 | `raw_equity`，175–180 行 | 包含完整金融现金流、rollover 和 A 辅助函数，不是二次多项式替代整个模型 |
| 式 8 债价 | `evaluate`，259–262 行 | coupon、存活本金与违约回收项；违约区返回回收债价 |
| 值和 Jacobian 接口 | `evaluate`，230–266 行 | 输出 `[boundary,equity,F,G,debt]`，Jacobian 的十列为九金融参数及状态 |

参数顺序为 `r, delta, sigma, alpha, tax, liquidity, maturity, coupon, principal`。当前显式箱为下界 `[.04,.01,.08,0,0,1e-4,.01,.5,20]`、上界 `[.15,.2,.8,1,.6,.1,20,10,100]`，还要通过正边界及流量条件。状态可为正资产 V 或非负 `log(V/V_B)`；不是任意参数的无条件有效实现。F 是概率，G 是贴现首达量，二者不能只因被称为 risk 就自动解释为完整 Put 合约。

## 2. “完整公式”与“每点精确 A7”须区分

R11 的近边界算法是对同一金融方程的数值评估：182–215 行依据完整股权 ODE 的零值、零斜率递推十阶 Taylor 多项式；217–227 行在 `x≤L/2` 使用该截断多项式，在 `x≥L` 使用 `raw_equity`，中间以五次权重混合，`L=min(.002,.02σ√m,.05/(1+|a|+z̃))`。有限阶 Taylor 与固定八点 Gauss 差商积分有近似误差；不能称每个输入都直接计算了精确实数 A7。

C2 权重在两个状态接缝处的前两阶导数消失，可保持各分支在精确算术下的相应拼接光滑性；它不是浮点误差界。参数 `min`、绝对值和算法切换的分支面另有可微性问题，不能把状态方向的 C2 权重泛化为全部十维输入全局 C2。

`Dual` 给出执行表达式的前向一阶切向量，没有替代 spike 梯度。其适用范围是相应分支内及声明数值域。默认区将 F/G 延拓成 1，原风险在边界一般非 C1；资产坐标和相对边界坐标的导数语义不同。`mixed32` 先量化输入、内部全部 FP64，再转 FP32，采用常规数值 AD 约定，不是对离散舍入映射求导。纯 `float32` 虽是可调用审计模式，现有失败记录不支持将其作为已资格化训练路径。

## 3. 实际保存的验证范围：已读取原数组，不只看 passed

[R12 数值记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/tools/hcsn/unified_cell_r12_20261031/numerics/NUMERICS_ZH.md) 使用原 R11 核作为控制，并另写 `StableHX` 数值候选。原核 SHA 与本轮读到的源码完全相同。原结果在 [OPERATOR_EVIDENCE.tar.gz](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/tools/hcsn/unified_cell_r12_20261031/evidence/OPERATOR_EVIDENCE.tar.gz)：454582 bytes，SHA256 `59b6186d6cdc301b2e09c83794f793da3b8bcbb31cb36de4b92d8b8a107aa575`。

本轮核对该归档全部 35 个成员的 bytes/SHA，全部匹配原清单；从 `numerics/FINAL_RESULTS.json` 读取 192 行真实保存的五输出和 5×10 Jacobian，重新计算误差及原 passed 判定，未发现不一致。没有重算原 80 位参考或重新执行金融算子。

这 192 行来自 48 个固定输入乘四模式；原箱内 32、箱外 16。它是含旧失败点及重复状态的开发集，不是独立随机样本或新任务验证集。误差定义为 `max(abs(actual-reference)/max(1,abs(reference)))`；原门为 FP32/mixed 值 `8e-7`、FP64 值 `2e-8`、Jacobian `2e-5`，不是极小尾概率的相对误差门。

| 模式 | 箱内通过 | 箱内最大值误差 | 箱内最大 Jacobian 误差 |
|---|---:|---:|---:|
| 原 R11 FP32 | 2/32 | 0.0162872771 | 61.8149427 |
| 新 StableHX FP32 | 20/32 | 2.071089e-6 | 5.222419e-4 |
| 原 R11 mixed32，内部 FP64 | 32/32 | 4.413708e-8 | 6.883215e-8 |
| 新 StableHX FP64 | 32/32 | 2.483402e-15 | 2.497667e-12 |

另外保存的候选接缝记录为 FP32 3/33 通过、FP64 33/33 通过；这项接缝检查属于新的 `StableHX` 积分/过渡方案，不能标成旧 R11 接缝的统一证明。箱外诊断通过也不改变准入箱。保存的短拟合是三个金融参数、三个固定 log-distance、12 次 Adam 更新，并非完整网络或普通语义标签训练。

主要保存身份如下：

| 记录 | SHA256 |
|---|---|
| 原 R12 数值协议 | `78754ad5e676eaa91b9c12b4512141519afd6c3cb1b94cf433f4219ff99ae1bd` |
| 归档 `numerics/FINAL_RESULTS.json`，819792 bytes | `4878591c7ef9bfb358e84c6bcc784335e52f08ef3a6d6912bb4c1a9a84f237ee` |
| `FINAL_SUMMARY.json` | `bcca590ee8947e5d72c3b9d1f9f397cad15c1722e9a56ce86f5fc961a9c530f5` |
| 归档 `JOIN_RESULTS.json`，237548 bytes | `6f3535d8704b8eb7f40edde831d871ef9ddaebe1d4a2414741a6a3bd3a4047c9` |
| 归档 `FIT_TIMING.json`，15466 bytes | `306913974e5dc020cac430e20b5b66d0936f968d1ca82403ab153609f788e19f` |

当前固定主线未打包 replay 脚本直接要求的 R11 `reference.py` 和 `EVIDENCE_ARCHIVE.json`，因此不能从当前目录声称该历史实验命令立即完整可重放；需要恢复其固定历史输入。当前缺少展开后的 `FINAL_RESULTS.json` 和 `FIT_TIMING.json` 不代表结果丢失：本轮已实际从上述归档读到它们。未搜索全部历史分支，也未断言历史参考不存在。

## 4. 训练和执行调用链已存在，但作用范围明确

[R12 contract.py](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/45f4d808197b04a6a68ba4b2ac3d6f0c80944573/tools/hcsn/unified_cell_r12_20261031/contract.py) 的 `FinancialOutputs` 在 23–40 行实际调用 `HX.evaluate` 并保存 5×10 Jacobian，backward 用上游梯度矩阵乘该 Jacobian 回传九参数及状态。该桥是 CPU FP64 的一阶桥，内部 `detach().cpu().numpy()` 不构成全设备或任意高阶自动微分支持。

`model_terms` 用 VB 定位 reset 并构造有限 CTMC，还可把 equity/debt 送入 payoff。`models.py::DistributionCell`、`training.py` 与 `run_fits.py` 是真实调用链，不只是声明。当前监督 `forward` 使用 `prices=False`，拟合三个物理参数 sigma/liquidity/maturity 及 emission logits：主要通过 VB 参数化 CTMC/prior；不能据此称普通任务已验证 A7/债价双通道的净贡献，或称九个金融参数全部作为自由训练变量。

`tools/hcsn/.../native/content.rs` 中也有命名 FullHX 的冻结模型读取与执行，但 `full_gates` 使用固定 cubic/Hermite 表、固定 checkpoint 和风险 patch；不能把该代码名等同于运行时对任意九参数直接执行 `FullHX` 的全部定价公式。既有 `NeuronModelPort` 研究执行适配器也不自动等于 Agentd 默认产品模型。此前对主线 loader 的结论保持：实际产品 HCSN 路径主要是明确版本化的 PD01，QVI 是另一研究格式。对已审 `hepta-neuron/hepta-agentd/hepta-learning-artifacts/hepta-automation` 的定向调用搜索没有发现直接调用 Python FullHX 的产品路径，未推断仓库外服务的情况。

## 5. 另外两类实现不能冒用完整金融核的结论

1. **独立金融参考。** 研究分支 `audit/hx_reference.py` 有式 8 债价、式 12 边界，以及独立 killed-resolvent 积分计算的 equity；它明确不直接复用 A7。保存结果含九个参数组、480 个首达质量次序案例；Table I 的 B=67.44151539060367、debt=61.12967918039485、equity=36.8460885537803。原结果 SHA 为 `466a91bdd29c08a4765bc60c94839f9889c430c13a3739fb3a48ddbb06500577`，本轮只读没有重算，不能当作新精度资格。
2. **R20 原生静态参数构造。** `native_financial_r20_20261101/financial.rs` 只接三金融参数，其余六个固定；构造静态 VB 与合成的 40-state 再生律。其 `NUMERICAL_SCOPE.md` 明确不是完整 equity/debt 原生实现、连续停止证明或可训练网络。
3. **新神经 family。** 最新 reset QVI、affine renewal、moving-boundary flow 自己定义状态、注入、不应期和反馈。它们可以借用停止/首达/解析核技术，但不是原金融合约在任意可学习边界下自动成立的改名版本。

准确的研发判断应是：原金融全核和部分一阶训练接线已有基础，不必从零重写债价或 A7；剩余工作在明确模型族、动态现金流/再生假设、可微状态与边界、产品契约以及可证实的任务收益之间建立一致接口。单一金融核存在，不会自行证明普通标签下免 BP、全模态优势或所有 blocker 已关闭。
