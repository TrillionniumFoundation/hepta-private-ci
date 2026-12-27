# Learned8 Pure8：实际局部证据与完整 NDU 边界独审

## 结论

原始成功证据支持**这一个冻结局部读出资格**通过：8 组、20 次包装调用、16 次正常返回、4 次预设拒绝；49 个请求／返回／报告 capture 完整落盘并得到组级 durable ACK。未发现需要推翻该结论的数学或来源矛盾。它不包含共享硬头、完整 21 节点反传、native C0、自然输入、硬输出、费用标定或训练。

审阅发生在实际运行之后。正式源提交为 `b8758836dab231abfa06e37bed7311afe63be901`，normal job 为 `1a2b4f47f9c-d253-3702f`：succeeded、exit 0、complete、durable，741／0 字节两流，未超时、未截断。source manifest 为 `23314733bbc814c8be48c416b35ae9bfddbee0e09739c406dacf0a82e443eb5c`。完整路径、字节和 SHA 见本包 `SOURCE_AND_EVIDENCE_PINS.json` 与 `EVIDENCE_INSPECTION.json`。

本审没有重新调用候选 forward／pullback／reference／qualification，也没有重新运行 runtime 的 340 项程序。仅核对 43 项已保存证据身份、29 项 source payload 身份；用原封存 storage reader 读取 11 个指定 capture；从其中原输入独立推导 6 个代表性有理坐标。程序与实际只读返回均随包保存。

## 八组实际结果能证明什么

| 组 | 实际检查与可采用结论 | 必须保留的限制 |
|---|---|---|
| R01 | 全零 mix 的输出、四状态 VJP 与旧局部读出逐字相同；势系数 bar 为零，mix bar 非全零。 | 是共同准入域内这个 N2 夹具的数值核对。非零 mix bar 来自解析端点公式，没有新增端点单侧 FD；不证明全树零 mix 的全部返回或身份相同。 |
| R02 | 三格质量扰动在保存权重实数语义下保持总质量和旧一阶矩；此次保存的两行旧输出甚至逐字相同，新输出第 8 列之差恰为 `1/256`。 | 这是合成的即时区分例。不能推出这些状态已由真实 rollout 到达，也不能推出旧读出未来永远不能区分，更不能推出 NDU 或硬质量改善。冻结门本来仅要求旧 F64 差不超过 `2^-38`，不能把本次恰好相等提升为普遍逐字定理。 |
| R03 | 原独立 Fraction 参考对 32 输出、16 learned、16 boundary bar、784 mass bar、3136 potential bar、8 mix bar，共 3992 个坐标逐项比较通过。 | **3992 个坐标不是 3992 个独立方向资格**：这里是一组固定 N2 输入和一个固定 cotangent；两个基本质量行相同。容差是逐坐标 `2^-38(1+|reference|)`，不是所有输入上的误差外包或 IEEE 运算导数。 |
| R04 | 原始输入不变；`-2^-48` 与负零原词保留；实际输出满足独立 F64 feature cap。 | 不把有符号的小负质量解释为严格概率，也不宣称任意旧 State 都可通过新精确 L1 门。 |
| R05 | mix `-2^-30` 被 `[0,1]` 门拒绝，原异常保留。 | 一个固定越界点，不能代替全部错误输入类别。 |
| R06 | 一个 potential 为 `1+2^-30` 被 `[-1,1]` 门拒绝。 | 同上。 |
| R07 | 独立 L1 helper 对 `1+2^-27` 拒绝。 | 该对象不是经旧 State 准入的状态；不能把它称为完整 core 非法状态资格。 |
| R08 | 修改 output、保留旧 seal 的 tape 被拒绝。 | 这是原字变动检测，不是公开 dataclass／seal 的不可伪造性证明；没有测试同步重造全部字段和身份。 |

原实际 R03 最大绝对误差逐类为：

| 类别 | 最大绝对误差（精确有理数） |
|---|---:|
| output | `1/9223372036854775808` |
| learned | `0` |
| boundary bar | `3/57646075230342352` |
| mass bar | `1/36028797018963968` |
| potentials bar | `0` |
| mix bar | `1/36893488147419103232` |

这些最大值不用于替代逐坐标判据。runtime 已保存的比较逐坐标使用自身 reference 的界，本审读取并绑定了该记录与其独立参考源码。

## 独立核的局部数学

令 `m[n,c,k]` 为原 active40、age8、escape1 的完整拼接，`phi[j,c,k]` 为 8 个跨全部 8×49 状态的势。输出后八维是

\[
o_{nj}=2\sum_k w_km_{njk}-1,\quad
u_{nj}=\tfrac18\sum_{c,k}\phi_{jck}m_{nck},\quad
f_{nj}=(1-\lambda_j)o_{nj}+\lambda_j u_{nj}.
\]

前八维保持原 boundary 变换。对后八维种子 `s[n,j]`，三个新条为

\[
\bar\phi_{jck}=\tfrac{\lambda_j}{8}\sum_n s_{nj}m_{nck},\qquad
\bar\lambda_j=\sum_n s_{nj}(u_{nj}-o_{nj}),
\]

\[
\bar m_{nck}=2w_k(1-\lambda_c)s_{nc}
 +\tfrac18\sum_j\lambda_j s_{nj}\phi_{jck}.
\]

`readout_fraction_reference.evaluate` 直接按这些式子读取保存 F64 的精确有理数，没有调用候选 readout、matmul 或 VJP。候选的旧支路缩放、新势支路、batch 汇总与这些式子一致；λ=0 拷贝旧输出，同时计算 u 以保留合法的单侧 mix bar。

新准入按每个 cell 的 **绝对质量和** 精确比较 `1+2^-28`，没有把质量截断或重新归一。由 `|phi|<=1`，实数 learned 特征满足 `|u|<=1+2^-28`；实际 F64 输出仍另过 `1+2^-24` 门。这两个界不能互相替代。仍只有 16 个瞬时特征，新增 3144 个参数不会消除 392 维初值信息的全部压缩。

本审的六个独立保存词推导覆盖所有六种 R03 返回类别。例如 learned[1,4]=45/4096、escape bar[1,1]=967/8192、potential bar[4,2,17]=−3/32768 均与保存参考及 F64 返回精确相等；另外三个坐标的非零舍入误差也落在原门内。完整分数、capture 名称及 NPY SHA 在 `EVIDENCE_INSPECTION.json`。这六项是针对原证据的代数抽核，未冒称重复完成全部 3992 项。

## 保存与实际成功范围

原 RESULT 25,737 B、SHA `a4520b5a1de09974c903b7bbaa44429f1375a1a9fcc43deb60ce7f9a054bd31c`；原 frames 415,613 B、SHA `b6a7507de3ad13b9edc1fa1eb806a792f3df372445d1bc166bf449330bdc0b35`。本次本机原字身份均相符。

49 个 capture 包含请求、返回、拒绝异常和检查前报告；9 个组为八个 case 加最终结果。最大精确整数为 1075 bit。20 是冻结包装调用数，不含所有嵌套旧 readout 算子或底层浮点运算。group-commit 的 written 与 durable 阶段仍分开，不能写成每 primitive 都独立 fsync。

runtime 的 340 项只读审计与 typed 49 项回读已保存并通过。本审核了其源码、报告及当前原件身份，未重复整套实现。两 ZIP 的整 SHA 和 producer 成员 SHA／CRC／EOF 核验继承已有成功来源；本审没有再次下载或逐成员扫描 ZIP。

## Learned8 到完整 NDU：应继续完成的最小事项

这些是下一完整包的闭合条件，不是本次 Pure8 的失败，也不要求重跑 Pure8：

1. 消费这里的实际 source／normal／archive／close 绑定；七个完整图模块尚未在 Pure8 导入或执行。下一包仍须独立绑定目标解释器和 NumPy，不能把 desktop 局部运行说成任意环境的数值保证。
2. 固定一个**新非零 mix anchor**，所有扰动使用同一份 head 数组、叶 G/M 原字和系数。21 叶的 `attach_leaf_bars` 必须恰一次；不允许每个扰动重置 anchor，也不能把旧保存 G 贴到新 anchor 后称为新硬质量。
3. head→learned readout 的全四状态 bar 与 20 个 scalar C0 full-state bar、actor/kernel boundary 条相加后，20 物理边逆传；root initial pullback、input pullback 各一次。22 参数块和 embedding direct＋encoded 两条完整汇总。已有源级推导支持该接线，完整图数值资格仍待新包。
4. external CE 的保存 M 已含旧 base/setup/copy/emit/refine。extra fee 只在 root 再扣一次。当前 native 分支拒绝 external CE cotangents；固定 M 的诊断变化不能称为新硬风险改善。动态根 M 转静态 15 的新增 F64 `exp(-4/2000)` 转换须单列保存与费用，不能伪称恢复未保存的实际静态评分。
5. 当前 `evaluate_actual`、`evaluate_proposal` 与旧免费 tariff 保护继续有效。硬输出接受必须另有目标访问时序、全 cohort、实际 payload、完整费用和真实 G/M 合同；详见 `FIXED_ANCHOR_AND_HARD_RISK_CONTRACT_ZH.md`。

建议在下一协议保留一句结果范围：**“Pure8 已通过；完整树资格只验证固定连续终端扩展的 NDU 数值链；硬质量、真实风险、费用标定和采纳尚未由该资格建立。”** 不新增局部矩阵来重复已经通过的事项。
