# 原 F379 单行冲突：保存对偶记录的结果后推导

## 结论与证据范围

已执行的 IDEAL LP 中，唯一非零 truth 乘子属于原 TRAIN index 109 / row_id 24020109，且恰为 1。其余正支持只有五条系数非负条件和七条原保护行。保存的精确驻点等式因此给出该行在这十二条条件下的上界 U<0，原保存最优点恰达到 U。无需再求单行 LP：这个样本本身已在这些条件下无法修正，并非仅仅“三十行不能同时修正”。[S1–S3]

本次完整读了 487837 B 的 IDEAL.CHECK、三份 proposal、RESULT、完整 30 truth 行及原域四行/成本投影；核对字节身份、支持索引、分数字符串和保存零 slack。没有重新计算驻点点积，没有新 LP/KKT/模型/消费者调用。下面推论以已完成的原独立 KKT 验证为前提，不把字符串核对称为再次执行 KKT。NECESSARY/SUFFICIENT 的完整 CHECK 没有在本次重新读取，相关数值沿原 RESULT/proposal 的保存结论。[S1–S4]

IDEAL 上界的显示值为 −0.03168863483346947；数学权威值是附表保留的完整分子分母。NECESSARY / SUFFICIENT 显示值分别为 −0.031688634833467615 / −0.03168863483347131；十进制近似不参与证明。actual_backend_qualified=false，实际 binary64 分类排除仍为 null；没有 F32 字段、交易收益或总体泛化结论。[S1,S2]

## 1. 单个 truth 支持给出的精确恒等式

原域行是 g_i(a)=c_i+A_i a≥0，a∈R^12。原 LP 最大化 δ，另有三十行 m_t(a)−δ≥0，其中 m_t=y_t(b_t+d_t a)。

独立 checker 的驻点符号为
\[
e_\delta+\sum_i\nu_i(A_i,0)+\sum_t\omega_t(y_td_t,-1)=0,
\quad\nu_i,\omega_t\ge0,\quad\sum_t\omega_t=1.
\]
保存记录只有 j=24020109 的 truth 权重非零，且 ω_j=1。令 T 为另外十二个正支持、U=y_jb_j+Σ_{i∈T}ν_i c_i，则前十二维驻点等式立即给出
\[
\boxed{m_j(a)+\sum_{i\in T}\nu_i g_i(a)=U\quad\text{对所有 }a.}
\]
因此十二个 g_i≥0 就蕴含 m_j≤U<0。原保存点 a* 在完整 F379 可行，且所有正支持 slack 精确为零，所以 m_j(a*)=U。

这同时证明单行在完整 F379、乃至仅保留 T 的十二条条件上，最大值都恰为 U。放宽预算、删除 finite-halfword hull、换平方损失、删除其他非支持条件，均不能修复这行，只要 T 仍全部保留。预算不在此见证中不意味着它对其他样本或其他目标无作用。

该行原标签为 −1，故其理想原读出 f_j=−m_j≥−U>0，总是错误的正动作。量词只覆盖固定保存特征与这些约束中的参数，不覆盖其他表示、输入或消费者。

十三条正支持不是已证明的最小不可行子系统。严格正的对偶乘子也不能证明每条保护都单独不可缺；删除某条支持后，旧见证失效并不等于可行。

## 2. 支持来自哪里

LP index、TRAIN index 和坐标均从 0 开始。保护符号锚是原 current 字段，成本锚是原 zero-posterior parent，二者不同。[S2,S5]

| LP index | 原行 / 坐标 | TRAIN index | 角色 | 保护符号 | TRAIN 标签 | 原动作正确 |
|---:|---|---:|---|---:|---:|---|
| 1,2,3,8,11 | a_1,a_2,a_3,a_8,a_11≥0 | — | 非负系数域 | — | — | — |
| 27 | 24020014 | 14 | selected_static_truth | +1 | +1 | 是 |
| 34 | 24020021 | 21 | selected_static_truth | −1 | −1 | 是 |
| 157 | 24220046 | 174 | dynamic_old_sign | +1 | −1 | 否 |
| 173 | 24220062 | 190 | dynamic_old_sign | −1 | −1 | 是 |
| 190 | 24220079 | 207 | dynamic_old_sign | +1 | +1 | 是 |
| 215 | 24220104 | 232 | dynamic_old_sign | −1 | +1 | 否 |
| 233 | 24220122 | 250 | dynamic_old_sign | −1 | −1 | 是 |
| 400 | truth_24020109 | 109 | 未保护静态 truth | — | −1 | 本上界排除 |

七条保护中两条锁住原错误、五条锁住原正确。两条错误行原本就属于固定 22 个错误 dynamic_old_sign 保护；此处只把原 TRAIN 元数据与对偶支持对应，没有用 exposed64 挑行。[S5,S6]

种子 12110023 的错误镜像行是 24220046/47（LP157/158），种子 12110052 是 24220104/05（LP215/216）。每对均为 markov/dynamic_old_sign，符号相反但都与各自原标签相反；每对 required-margin token 分别相同：0.025174271872593884 和 0.006421870150203516。原 22 错保护仍为既定 11 对，不重新选择。[S6]

## 3. “镜像”不等于保存有理行完全相同

完整 truth 原件中，24020108/109 的标签相反、signed bias 精确相同，但十二个 signed-linear 系数全部不同；absolute_old/error_constant 相同，十二个 error_linear 全部不同。第 0 个 signed-linear 的共同分母为 73786976294838206464，两分子为 10978842829215043059、10978842829215010301。因此不能直接复制 109 的单行排除给 108。[S4,S7]

四个错误保护行也不是精确重复：24220046/47 常数相同且非零，十二个系数都不同；24220104/05 常数相同且非零，八个系数不同。同一非零常数使正比例倍数只能为 1，故不同系数排除了完整仿射行的正比例相同。但它们仍可能在受限域上互相冗余；字符串差异本身不回答这一点。[S8,S9]

## 4. 无需新 LP 的近镜像传递界

原预算和非负约束给出 a_h≥0、Σw_h a_h≤B，B=4−old_cost≥0，w_h>0。对任何仿射差，
\[
\sup_{a\ge0,\ w\cdot a\le B}(\Delta c+\Delta v\cdot a)
=\Delta c+B\max(0,\max_h\Delta v_h/w_h).
\]
B=0 时仅 a=0；B>0 时令 x_h=w_h a_h/B，将全部允许质量放到最大正系数上即可证明。它是预算单纯形的精确支持值，对其内部原域仍是有效上界，不调用求解器。

取 Δ=m_108−m_109：
\[
m_{108}\le U+\Delta c+B\max(0,\max_h\Delta v_h/w_h).
\]
完整输入已经保存，本次尚未计算最终数值/符号，所以仍不宣称该镜像对已同时排除。

再考虑只删除原错误支持 i，保留镜像 j。令
\[
\rho_{i\leftarrow j}=
\max\{0,\ c_j-c_i+B\max(0,\max_h(A_{jh}-A_{ih})/w_h)\}.
\]
保留 g_j≥0 可推出 g_i≥−ρ。在只删除 24220046、24220104，保留原预算、非负域和其余保护时，旧见证仍给出
\[
m_{109}\le U+\nu_{157}\rho_{46\leftarrow47}
+\nu_{215}\rho_{104\leftarrow105}.
\]
右侧若负，严格证明只删两条仍不够；再加前一式的 Δ 支持值可检验 108。右侧非负仅说明该外界不够强，不能标成可达或不可达。此处下标简称均指完整 24220xxx 行号，不改变行身份。

这些式子用全域预算而非实际点处误差，故覆盖允许参数全域。随包纯有理参考只评价固定表达式，不重算原 KKT 或 LP，也不生成候选。本轮目标调用为零；数值结果须另有新身份的有限执行。

更一般地，若仅把支持条件改为 g_i≥−η_i，η_i≥0，便有 m_j≤U+Σν_iη_i。它提供明确的放松量必要界，但不能把对偶价格当成逐条删除的充分因果结论。

## 5. 下一反事实固定同一目标与数据

固定同一原 30 truth、同一 max-min signed-margin 目标、保存特征、旧 48 个物理词、12 非负系数、原母锚预算 4 及 finite-halfword hull，只改变保护集合：

| 域 | 保护剩余 | 参数域行 | 加30 truth后 | 新 LP |
|---|---:|---:|---:|---:|
| ORIGINAL379 | 354 | 379 | 409 | 0，复用已有结果 |
| TWO_WRONG_MIRROR_PAIRS_RELEASE375 | 350 | 375 | 405 | 1 |
| WRONG22_RELAX357 | 332 | 357 | 387 | 1 |

中间域固定删除 24220046/47、24220104/05 四个原错误保护。这是“同源镜像对闭包”，不是“精确重复半空间”；删除集合不随未来最优值改变。22 行域的成员必须与此前 WRONG22 选择记录逐一相同。被释放的四行/22行不自动加入 truth 目标，否则比较同时换了域与目标。

两次新 IDEAL LP 可以直接使用原保存 IDEAL.LP.anchor：删除条件保持原可行性，不需要隐藏的 Phase-I、额外求解或新特征构造。原 exact_lp.py 已支持≤409行，可以逐字复用；独立 checker 的409行/379分界必须在新版本显式参数化并核对，不能声称旧固定checker直接适用新行数。每次仍最多128轮，不重跑原三个LP。[S3]

删除集合嵌套时，δ_ORIGINAL≤δ_PAIR≤δ_WRONG22。精确最优值比较要求完整原始/对偶检验；超时、循环、未完成不是不可行。独立核验的正 margin 可行点可以证明相应理想问题有解，但不证明 F32 可存储或实际 binary64 正确。

- δ_PAIR>0：释放这两个错误镜像对已足以让原三十行理想目标可行；原 F379 仍不可行。
- δ_PAIR≤0 而 δ_WRONG22>0：仅释放这两对还不够，其他错误保护也参与限制。
- δ_WRONG22≤0：在剩余正确保护、非负域和预算等条件下仍有冲突；不能称无约束 12 维表示无解。
- 若只获得不完整求解或不足的对偶界，结论保持 UNKNOWN/INCOMPLETE。

这一比较回答固定样本、共享系数下保护合同与可达性的关系，不是重新训练、更换平方目标或使用新 holdout。完整轨迹 NDU、Reset、停止以及生产采用均不在范围内。

## 6. 分类与后端边界

原实际保护合同若成立，354 个动作固定为332正确/22错误，因此同一 TRAIN384 至多362正确，尚未证明可达。当前单行理想排除进一步使保存有理特征上的理想分类器至多361正确。实际 backend 尚未资格，所以不把361直接声明为真实 C.score 上界；镜像传递尚未计算，也不声明360。

NECESSARY 使用 m+e，只有真实读出误差被 e 全域覆盖时，其负上界才排除实际正确。SUFFICIENT 使用 m−e，它的内域无解不排除真实正确。三个显示数值很接近，不等于真实 backend 的误差界已经验证。

## 原件与代码引用

[S1] actual tree b59021ef6bfdcf7d30fabadd8f0343c274395f73，H 1a2d634bafd-2493-17b1；RESULT blob 173cc5c5b55b0de920a27c42b3bfe55c75b7069c，13473 B / SHA256 229809167ffc7189857f1cabb9cd8240126dce220cca5cec81e5574eb69e35c3。

[S2] 完整 CHECK blob 8aab007af1f4fbb07f87c0863d0f5a68cd69dc92，487837 B / edad7019c68a1220762173e4009a4e1a4f3ebdc1155da218c0c2152a1302d3b0；IDEAL.PROPOSAL blob 0ae50690781c4157ea44b09050139405a697d266。完整支持/分数在 SAVED_CHECK_AND_SUPPORT.private.json；未重新执行驻点算术。

[S3] source tree cbd33d5010cf452735493b87269c9e2ef979ddb0，freeze d22f718ec30b2ea51be7de58f3d380c54f8d78934436b00f0cb52ed3e93c0a86；exact_lp.py f6e32aed8606b9250dd98eed8f522cf53204006f；independent_lp_check.py 67836bf1999d6bd02ac2855729559e30ea42abed；decision_problem.py 5b46801de5a6cd31e6b31287c98921af060155af。

[S4] 全30 truth blob 86a7b6c82c3859e5cfca70cd488c6c61591625ba，189963 B / d1a8c70a8602d5ca262b63b427494da912d712a6489dda40513ee9072948de66。

[S5] 原 Stage A ZIP 748086 B / 6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e。两原成员 ORIGINAL_CONSTRAINTS.json、TRAIN_EPISODES.jsonl.gz 的身份与本地元数据工具 e67b04 保存在 ORIGINAL_METADATA_EXTRACTION.private.json。

[S6] MIRROR_GUARD_METADATA.private.json，工具 bc2b87 exit0；再次仅词法读同两原成员，float token保持字符串，0 NPY/NPZ、Fraction、模型、求解器。它确认两错误对及原22错误成员，不证明半空间冗余。

[S7] MIRROR_LITERAL_COMPARISON.private.json，仅规范分数字符串的符号/等值比较。

[S8] 原 DOMAIN 投影 blob 72f2835006e1c18b0ae4652bc8f967db05ce5db4，13510 B / 32110159b4bc18ac64a62bdb2743a39aaea71ba6b12b2c1ad76ba73af68508c5；完整原 DOMAIN 为771029 B / 3b075bc9b6d7465d97627c7b191fadef89410ae53649c31b41890a38df74c22e，由 Root 全字读取，本次只读投影。

[S9] MIRROR_GUARD_LITERAL_COMPARISON.private.json，两个相等非零常数与系数差异的结构比较；受限域冗余未计算。
