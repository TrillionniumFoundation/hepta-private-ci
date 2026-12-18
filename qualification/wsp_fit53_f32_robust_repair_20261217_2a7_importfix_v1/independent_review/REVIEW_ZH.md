# F32存储鲁棒修复的独立复核

只读取既有33设计世界、保存的候选/系数/Actor输出/状态值，不调用项目solver、Actor、world generator。独立程序不import被审计的数学或value实现。结果PASS；详见同目录REVIEW.json与READ_LEDGER.json。

| 检查 | 独立结果 |
|---|---|
| 完整safetensors | 4tensor、4324个F32词；逐词与JSON及连续模型的F32 cast一致 |
| 连续问题 | 36,348条原有理数约束全部通过 |
| 舍入后部署问题 | 另36,348条有理数约束全部通过 |
| 连续原始—对偶gap | 1.5334309203726507e-11，46个非负乘子 |
| Head范数 | 连续 .08712584980501498；F32存储 .08712585370953263 |
| 原Actor保存分数的最小witness–unsafe margin | 6.10135806853318e-5，超过2^-15 |
| Bellman直接代入 | 53,808条，candidate与reference均逐态核对 |
| 两law完整值 | 所有状态不低于reference；66个根/law组合全部相同 |
| 严格改善 | 每law56状态，共112 state-law组合；28动作改变 |
| 新科学调用 | solver=Actor=world=randomness=0；审核24.776秒 |

候选完整safetensors SHA256为 `4fb6dc02dfd1ed5f6c7622efbe61d0d7650dd195fa3d0a356a12c482eb14e429`，源协议SHA256为 `17babeac43ff289d8a2eccfa1c5f0e214bb8729e5af1232cdd00f55108e36993`。

## 舍入界为何成立

所有连续head坐标绝对值严格小于8；binary32 round-to-nearest在这个域的绝对半ULP上界为 epsilon=2^-22。独立逐词核对的最大实际cast误差是115697147/9007199254740992，小于该界。冻结hidden49包含bias且每项绝对值不超过1。

一个线性Q读出的变化至多49epsilon。提交score为±tanh(z/2)，全局导数绝对值至多1/2，其变化至多49epsilon/2。因此任意两个合法score之差的扰动都不超过98epsilon。连续问题对所有unsafe比较均预留2^-14，由此得到理想实数score的舍入后余量下限：

\[
2^{-14}-98\,2^{-22}=\frac{79}{2097152}>2^{-15}.
\]

这个界仅对head舍入生效；W1/b1的F32存储效应已通过其实际保存字重新计算hidden，并成为本次固定问题的输入，不能把它隐含吞进98epsilon。记录的interval源码与前次独立审阅的v2逐字相同，SHA256为 `8124fd99f8cb1c1a4116c99ab55b65cf7c37bdb0021b1c05e6d7a0cd99863ea1`。本次另做8,202个Decimal90交叉检查，但该高精度数值检查本身不是形式证明。

## 三种保证必须分开

第一层是上述理想score的Lipschitz扰动界。第二层是在实际舍入后的参数字上，直接以Fraction重新检查全部保守多项式约束，部署margin按预注册从2^-14降到2^-15，同时重新核对head半径、trust和reference目标上界。第二层不是从Lipschitz界自动推得，而是独立的精确原始可行性检查。第三层是保存的原Actor实际F64输出与first-argmax，随后以归一化冻结law做完整Bellman代入。

连续gap只证明固定、更严格margin的连续凸问题；部署问题使用较弱margin且参数受F32格点限制，不能因此宣布离散全局最优。当前执行语义也明确是**F32存储权重读入原F64 Actor**，并不是F32矩阵乘法、激活或HIA原生整图推理的数值保证。所有结果仅覆盖此前已曝光设计33，没有泛化或生产结论。

首轮独立审核的输入locator误把已含inputs/的manifest路径再加一次前缀，立即在身份读取阶段失败。原审核源码及失败记录保存在 `independent_f32_storage_review.before_manifest_fix.py` 和 `f32_storage_review_manifest_path_failure/FAILURE.json`；修正路径规则后重做只读检查，没有重新调用科学求解或Actor。
