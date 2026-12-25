# Pocket4 原四行 W1 与 W3 联合上界：31 个原错误行仍被排除

## 结果

按执行前冻结的协议，完成一次原 PRICE32 上的联合 W1/W3 解析上界计算。**31 个原错误行全部被严格负的上界排除，唯一未排除的是原本正确的 row 7。** 因此，在本文明确定义的部分求值理想函数、原四行 W1 mask、共享 W3、固定 current ACT 与原 parent 中心名义预算中，top1 正确数上界仍是 1/32。

这次没有产生或替换权重。其价值是扩大了已排除的参数族：先前只有固定 H 的 W3 球，现在还允许原四个 W1 输出行联合改变。对同一理想允许集，换直接编辑算法或反复梯度优化不能绕过这个上界。它不是全模型不可修结论，也不把实际浮点执行或交易收益包含在内。

| 保存结果 | 数值 |
|---|---:|
| 原错误行被排除 | 31/31 |
| 未排除行 | row 7，原本正确 |
| 全部 pair 上界 | 192 |
| 严格负 pair | 114 |
| 最弱的“逐行最佳排除依据” | row 14 / competitor 5，−0.12244569216641472 |
| 最强的逐行排除依据 | row 31 / competitor 0，−3.3340677312930156 |
| 所有负 pair 中最接近零者 | row 10 / competitor 5，−0.003263923062955503；该行另有更强依据 |
| current 已观察 unmerged-vs-merged margin 最大残差 | 3.7938813808097195×10⁻⁶ |
| current 四通道 hidden anchor 误差的数值向上界 | 0.0006501085650277084 |

表中小数仅为显示。完整整数/有理数在 `SAVED_RESULTS_SUMMARY.json`，全部 192 个区间和 1,792 个 anchor 在私有完整包的 `output/DETAILED_BOUNDS.private.json`。其中 `new_bound_solves=0` 描述保存结果汇总步骤；正式源事件实际计算了 192 个新 pair 上界和 12,288 个固定分段上界。

## 参数族与结论边界

输入 X 是原 LayerNorm 后的 scorer1_input。四个可改通道使用理想 GELU(Ax+b)，其余 764 通道保留原捕获 H 常数。parent anchor 也依此定义，未将 current 捕获 H 直接充当 parent。W1 bias 和其他参数固定；共享 W3 的 bias 在两类间隔中相消。

原 F32 norm-reference 字被精确解码，预算是原 R7 名义实数层相对半径 1/200、全局相对半径 1/400。ACT 固定 current 的改动消耗总预算。完整三层 norm、差分及 mask 外逐字不变均通过输入核对。四行有效矩阵允许集放松了 factor 表达约束，原 ACT40 输出保护也放松；这是排除时使用的较大理想族，不能从未排除点推导保护或表达约束可行。

联合上界保留 W1/W3 交叉项：

\[
\text{margin}\le M+tD+LC(a+t)d_1,
\quad d_1^2+t^2\le G,
\quad L=113/100.
\]

使用固定 64 段处理共同球，GELU 通过 Mills 比率、Machin/Taylor 与有理向外舍入包围。完整推导与执行前承诺在 `PROOF_REVIEW.zh.md`、`PROTOCOL_DRAFT.json` 和仅改状态得到的 `PROTOCOL_FROZEN.json`。

**本次尚未关闭两项实际执行边界：** 原 F64 norm_report 的浮点准入与名义实数球的差别；未来任意未合并 A/B factor 执行的统一 F32 误差。current 的小残差只是一个固定点，不可推广为所有候选的保证。若另有有效的 eta/sigma 统一界，可使用保存的条件式 actual_margin≤U+(a+r3)eta+sigma；本次没有擅自令它们为零。

原 552 父子尾部的 CPU/NOOP FAILED、264/552 完整内部 NOOP 不匹配，以及独立初始化探针都保持原状。这里不重跑它们、不反填缺失运行时记录、不声称实际模型质量已经改善。PRICE32 已曝光，不是 fresh holdout；标签到候选语义的独立静审另行进行。

## 成本与身份

唯一正式任务：Pocket4 `1a29a63a4e3-d253-5ce5`，终态 exit 0，stderr 空，未重跑。单 CPU affinity [0]、nice 15、CPUQuota 100%，AS/MemoryMax 512 MiB、CPU 60 秒、wall 90 秒、监督超时 120 秒；实际资源限制原样保存在结果中。

| 项目 | 实际 |
|---|---:|
| 内容输入 | 53 文件，6,496,285 字节 |
| 完整层预算检查 | 3 |
| 解析 preactivation 点积 / 标量乘积 | 1,792 / 1,376,256 |
| 解析 GELU 包围 | 1,792；895 个网格点，482 个尾部区间 |
| 固定分段上界 | 12,288 |
| 原 current 保存 margin 检查 | 192 |
| 新候选、fit、SVD、encoder、原模型 runtime | 全部 0 |
| 分析 CPU / wall | 0.751919275 / 0.857728177 秒 |
| 峰值 RSS | 97,576 KiB |

内部时间截至输入核验和分析完成、输出序列化之前。外层任务回执、字节复制准备（wall 1.413450953 秒）、传输和归档记录分开保存，不把内部计时冒充总研究成本。

关键 SHA-256：

- 源码：`90d9ca102d9c3c220d73ea9db20a455e753382b777e7f35908ddb36572e64e5b`
- 冻结协议：`0be8c43d38e884c34eba267b7c42465675db105ddfc452f9d35aac80342f3e94`
- 输入 manifest：`6ce8c365abe294f6fb2593299d01d14c743030e423eb08f293165ba7f03ba755`
- 原始 RESULT：`29ca208a499f2a39af1e549e6063cfb9e6afa1a318513944afbc70e7e75381d7`
- 完整 DETAILED_BOUNDS：`431862e2cc0e434f6de06d0126c73dff9b52cb685d3b640a8813c5ebaeb2981c`，1,404,262 字节
- 本次输入 zip：`034f2a540beb5dbdb33e18ba8d22952be502a86576ce343a5cb28b2a548bbc56`，4,062,082 字节

## 复现材料与历史排重

完整私包包含源、冻结协议、原始输入 zip、全部数值区间、源和输入 manifest、原始 stdout/stderr、任务回执及保存结果汇总。内层 53 个输入文件和外层归档成员均逐字验证。生产模型、服务、交易及账本均无修改。

旧 W3 上界独立核验已发布于 `d02476ce7671783849a7e57464abe9c14af0da1c`；旧 ACT 上游盒界发表于 `hepta-runtime/fa2dc968f20d7f61c3348c43838f57ee9bef66cf`。两者均未重跑。本事件新增的是四行 W1 与 W3 同时变化下的 PRICE 上界，不重复旧 W3 SVD/14 头对照。数学由 HIA 线程和根分别静审，执行前获批准；所有后处理只读取已保存的本次结果。
