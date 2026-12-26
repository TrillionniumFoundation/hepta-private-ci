# 真实前向舍入归因：独立结果审阅

## 结论与范围

本次已独立读取主结果、外层回执、完整 46 文件 JSON 归档、冻结源码，以及此前固定 J 实验的 36 点 JSON；重算了预先指定六点的 O/A/B/t 向量、两组恒等式和全部范数。**在这些材料及下述范围内，没有发现阻断结果解释的算术、来源或恢复记录不一致。**这次审阅没有运行模型、没有重复既有测试、没有新 AD/JVP、没有求解新方向，也没有远端动作。

结论的边界也很明确：本轮真实比较成功结束，不能据此写成逆问题达到目标、纯曲率已被分离或训练得到加速。16 个新 NPZ、旧观测 NPZ、225,083,392 字节旧 J 数组与原参数数组均未由本次审阅读取；完整字值和整词表差异的运行证据来自冻结实现产生的读回记录及其固定原始 JSON，不能冒充审阅者再次读取了实时张量。

## 1. 固定来源与独立检查

| 材料 | 字节数 | 独立核对的 SHA256 |
|---|---:|---|
| FORWARD_ROUNDING_ATTRIBUTION_RESULT.json | 109,457 | 5d27a9f9d7bd2388f01e9385232f74fdc9002b9ec7e6b498b32ec966207092b0 |
| FORWARD_ROUNDING_ATTRIBUTION_OUTER_RESULT.json | 17,398 | 7c24e3c85b713d2aff18b2060cda9d506a2db78eaa7e5d235491360381d709f1 |
| ATTRIBUTION_CORE_RESULT.json | 650,624 | 11c9ee27a035417d9439b5d6f59e4e9739e435c0a25293a79ae9d87af52ef7d8 |
| 完整 JSON 归档 ZIP | 411,205 | bf3d63338605e447c265cd872d33856069f1633b84eb4455186e335d4b723d1b |
| FROZEN_J_CORRECTION_RESULT.json | 74,340 | fcb775933a6baaa2a8aa6201c189c5a874f2d4828b541b0d448ccc8169984eb5 |
| 原 FULL_PARAMETER_INVERSE_RESULT.json | 1,338,443 | ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d |
| 原 correction/CORRECTION_RESULT.json | 145,040 | 84a092c6a7609193b70073b963fed49dedddeacee5a6c98c74b74504948d922e |
| 归因 SOURCE_FREEZE.json | 3,665 | ff49f83180df7f8d60365b931f8511558c31ff90ed8ca322f64df71fce67fe2c |

46 个归档成员逐一核验长度与 SHA，成员原字节合计 2,600,418。另核对冻结清单内 24 个源文件，以及两份已读回安装版 Transformers 源文件。安装版 `modeling_gpt_neox.py` 为 34,516 字节，SHA `340a7b5beabde6b5531c3557a3340289f584966d99c6bf6df1a06409b66b0d98`；`modeling_rope_utils.py` 为 43,192 字节，SHA `55cc0c8cb76f592ab178b4662adcbdf4ad5012bb0b4249c0a96603141f18e9ac`。本次没有重新探测远端安装环境。

源码固定于 [commit 556109ee0ffad69aa42214c09d06145ba5b1dcc8](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/556109ee0ffad69aa42214c09d06145ba5b1dcc8/research/pft_boundary_solver_20261214/continuation_20261219/full_parameter_inverse/forward_rounding_attribution)。协议复用原目标、原 J、原 dual 系数与历史观测；没有改动这些输入。

## 2. 比较对象和精确恒等式

固定旧父参数为 \(\theta_0\)，原 J 与已记录 dual 生成方向为 \(\delta\)。令 \(\theta_B=\operatorname{RN64}(\theta_0+\delta)\)，\(\theta_A=\operatorname{F64}(\operatorname{RN32}(\theta_B))\)。B 的名称 `ideal_F64` 不表示实数精确运算。

- \(O\)：此前固定 J 实验记录的原 F32 路径输出。本轮没有重跑六个历史 candidate 的原 F32 前向。
- \(A\)：同一独立 clone、同一 promoted 路径在 \(\theta_A\) 下的两标签 log probability。
- \(B\)：同一 clone、同一路径在 \(\theta_B\) 下的两标签 log probability。
- \(t\)：原始带导数父观测加预注册 \(\epsilon\) 的固定目标，没有按新的父控制重定中心。
- \(O_0,B_0\)：原 F32 推理父控制与 promoted 父控制；\(\ell\) 为复用旧 J、同一方向逐参数块累加的名义线性变化。

直接目标残差分解为：

\[
O-t=(B-t)+(A-B)+(O-A).
\]

去除对应父控制偏移后的分解为：

\[
O-O_0-\ell=(B-B_0-\ell)+(A-B)+\big[(O-A)-(O_0-B_0)\big].
\]

独立脚本从主结果及旧安装 JSON 构造上述向量，没有调用作者的 `attribution_vectors`。六点共 48 个向量与保存值差 **0**；两组恒等式逐分量重算的差也均为 **0**。用 `math.hypot` 独立算范数，与保存值最大差 **5.421010862427522e−20**。六点 \(K\nu-z\) 最大范数为 **6.938893903907228e−18**；这是记录系数的代数检查，没有重新求解线性系统。

## 3. 六点全部结果

协议预先固定每个 \(\epsilon\) 的点 0 和点 11。点 0 对应原 inverse 单步，点 11 是原 12 点预算轨迹的最后一点；没有选最优点代替终点。表内均为二维标签 log probability 向量的 L2 范数。

| epsilon | 固定点 | 历史 \(\|O-t\|\) | \(\|B-t\|\) | 同路径安装变化 \(\|A-B\|\) | 历史/提升路径差 \(\|O-A\|\) | \(\|B-B_0-\ell\|\) | 父中心化路径差 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.001 | 0 | 8.75172487e−5 | 4.69777722e−4 | 2.43524977e−5 | 3.65165696e−4 | 7.56834352e−5 | 1.80784653e−4 |
| 0.001 | 11 | 7.79158374e−5 | 1.43585076e−4 | 8.23574166e−6 | 1.13633704e−4 | 2.53040913e−4 | 6.56912148e−4 |
| 0.01 | 0 | 4.18080627e−4 | 4.18479844e−4 | 4.06787968e−5 | 4.16605211e−5 | 1.26232460e−4 | 5.03398831e−4 |
| 0.01 | 11 | 2.32419386e−4 | 6.50511338e−5 | 5.63940945e−5 | 3.05765529e−4 | 7.74391611e−5 | 8.35828017e−4 |
| 0.05 | 0 | 5.96582869e−4 | 3.79318101e−4 | 3.18128183e−5 | 2.36410695e−4 | 2.30451122e−4 | 7.69738251e−4 |
| 0.05 | 11 | 9.61667231e−5 | 1.12350486e−5 | 6.61281569e−5 | 4.12792314e−5 | 2.38905691e−4 | 5.68481448e−4 |

父中心化路径差为 \(\|(O-A)-(O_0-B_0)\|\)。B 的目标残差并非一致变小；仅作与旧 \(10^{-6}\) 门限的描述性比较，六个 B 残差也均未低于该数。`complete=true` 意味着固定比较流程、计数及恢复完成，不意味着逆问题达到旧成功门限。

**范数不是可相加的误差份额。**例如 \(\epsilon=0.001,k=0\) 的第二坐标，\(B-t\) 约为 \(+4.69730\times10^{-4}\)，\(A-B\) 约为 \(-2.40614\times10^{-5}\)，\(O-A\) 约为 \(-3.64042\times10^{-4}\)，相加才得到约 \(+8.16266\times10^{-5}\)。相反方向的抵消影响最终残差，不能把任何范数与 \(\|O-t\|\) 的比值称为“贡献百分比”。

## 4. 父控制、执行精度与可解释范围

记录中的原 F32 父 before/after 与此前固定 J 父控制，**2×50,304 logits 的完整字相同**，两标签值也相同；promoted 父 before/after 同样完整重复。本次独立核对了对应 core/main 值、状态、NPZ 身份摘要及比较记录；没有从未取回的 NPZ 再计算整词表差异。

\[
B_0-O_0=(-8.947078828036581\times10^{-6},\;5.437526327920494\times10^{-4}),
\]

其范数为 **5.438262368512947e−4**。父控制整词表最大差记录为 **0.006016232697608759**，Frobenius 差为 **0.2272928988123685**。这是固定执行路径上的控制偏移，不能与候选参数安装变化混成同一个舍入量。

源码明确：clone 全部参数及已注册浮点缓冲提升为 F64，logits 要求实际 F64；但 eager attention softmax 显式经 F32，RoPE 频率和三角函数也显式经 F32。未注册的 `original_inv_freq` 属性实际仍为 F32，其 4 个元素另有审计。应称 **参数/logits 提升路径**，不能称全 F64 前向。实际路径限定为 GPTNeoXLayer、eager attention 与 default RoPE，不能把同文件中未执行的 RMSNorm 类当成本模型的执行证据。

\(A-B\) 是同一受控 promoted 路径下改变安装参数值的观测差；\(O-A\) 同时跨历史执行时刻与数值路径。旧 J 来自原 F32/autograd 路径，未在 promoted 路径重算。因此 \(B-B_0-\ell\) 仍可能混合有限步长效应、旧导数与新路径不匹配及运算舍入，**不能称纯 Taylor 曲率、Hessian 范数估计或统一误差界**。六点数据没有证明 RN32 映射收缩、权重唯一识别、全局可达性或训练加速。

## 5. 36 点历史身份与 12 份新安装

独立审阅逐一读取旧 core 的 36 点、主结果 compact summary、36 个独立 point JSON 与 36 个安装 JSON。每点标签/索引、z、dual、实际两标签值、安装状态 SHA、完成和恢复状态一致；每份安装记录包含相同顺序的 76 个参数，合计 **2,736 条**记录标明精确词值读回。36 个安装状态 SHA 互异；本轮六点历史值、z、dual、目标均与预注册端点一致。

归因 runner 自身只对点 0/11 的 **六点**读取旧 NPZ、旧详细安装并重建安装字，另读取两个旧父 NPZ。审阅 36 点历史 JSON 身份不能扩大为本轮重跑了 36 点。

新的 12 份安装详细 JSON 均已逐文件核 SHA。每份覆盖 **76 个参数、14,067,712 个参数元素、1 个 buffer、1 个 plain tensor 属性**；所有 expected/actual 数组摘要一致、记录的不同存储字总数为 0。独立按参数名和 buffer 名重新组合完整安装状态 SHA，与 branch 观测及详细记录一致；逐参数核对旧 ideal delta SHA、旧 F32 安装字 SHA、名义线性变化，并重建历史 F32 完整状态 SHA，全部匹配。合计新安装参数记录 **912 条**。

12 份详细恢复记录均为对应 branch 的 `finally` 恢复，重新生成的完整词值审计与 clone 父一致，未出现 emergency 恢复；core 的 12 个 restoration record 与这些逐次记录相符。这里复核的是完整原始 JSON 中的实际执行记录，未重新读取实时参数内存。

## 6. 调用、时间与内存

| 事项 | 实际记录 |
|---|---:|
| clone 候选 / clone 父 / 原 F32 父前向 | 12 / 2 / 2 |
| 普通 canonical 前向合计 | 16 |
| 普通 prompt visits / input token visits | 32 / 4,096 |
| loader 内部探测，单列 | 2 backbone calls / 32 token visits |
| clone 安装 started / completed | 12 / 12 |
| 原模型 candidate 安装 / 恢复写入 | 0 / 0 |
| 新 reverse AD / JVP / section solve | 0 / 0 / 0 |
| core wall / CPU | 43.0743497070 s / 49.958874285 s |
| 主结果装配前 wall / CPU | 51.0018669390 s / 57.323208806 s |
| 外层 wall | 52.3197564860 s |
| wait4 子进程 user+system CPU | 58.445901 s |
| 外层 supervisor 自身 CPU | 5.649949764 s |
| wait4/process peak RSS | 1,250,009,088 B |
| 采样进程组 RSS 峰值 | 1,266,405,376 B |

这些计数由 core 的 16 个逐阶段记录独立累加，并与 main/outer 核对。主结果计时包含 admission、loader、历史读取、clone 实验及恢复，最终序列化由外层覆盖。core、main、outer wall 相互包含，不能累加成总耗时；主结果 CPU 包含在相应子进程 wait4 口径中，也不能重复计入。进程组采样 RSS 可能重复计入共享页，不是硬性整体内存上界。外层退出码 0、owned process group stopped 为真，没有自动重试。

## 7. 恢复范围的精确表述

原父模型没有候选安装，也没有恢复写入；其状态是保持并通过完整检查。已注册参数/缓冲 SHA 为 `05e0a519073cb098d09d86a130d6aa6f58d6fe1aef3551265a479c9af13017a2`，前后新鲜完整词值审计逐项相同。不能写成发生了 12 次原父恢复。

clone 的 finally 恢复覆盖参数、buffer、plain tensor 属性，另核对 gradient flags/slots 与 module modes。clone 与原父的注册存储独立性及 alias 对应在构造时校验。结论限于这些实际审计的模型状态，不扩张为 Python 对象所有任意属性的快照。

一个需保留的来源细节：`PromotedIdentity.metadata()` 的 `full_promoted_parent_word_audit` 引用初始化审计，因此 `PROMOTED_PARENT_WORD_AUDIT_AFTER.json` 文件名本身不能作为额外一次新鲜词值快照。12 次 restoration 的 `full_word_audit` 才是恢复后新生成的详细记录；最终源码强制的 `check_parent`、控制前后状态摘要和上述记录共同支持本次恢复结论。不能把 AFTER 元数据重复算成第 13 次恢复。

## 8. 审阅记录与发布口径

独立核算脚本为 `review_attribution_actual.py`，机器结果为 `INDEPENDENT_ATTRIBUTION_ACTUAL_REVIEW.json`。归档到达前的 `INDEPENDENT_ATTRIBUTION_ACTUAL_INITIAL_CHECKS.json` 原样保留，SHA `c4164f58b1abf1e7f53665c383469364ad71e01e51567c3ee37615b27973a54c`。第一次归档核对因审阅脚本将相对路径传给绝对路径报告函数而停止；仅将审阅入口路径 resolve 后完成复核。没有改动科学冻结源，也没有因此重跑科学实验。

可以发布的结果是：固定六点的真实比较完成；同 promoted 路径下安装舍入对输出有可测影响；父路径偏移和候选路径差同样不可忽略；向量恒等式、历史身份、安装/恢复记录和预算计数一致。此证据没有把全部残差归因为权重 F32 安装，也没有把提升路径残差变成纯曲率或训练成功结论。该 JSON 归档明确排除 16 个仍保留在原主机的 NPZ，不能把归档读回等同于 NPZ 原数组再核验。
