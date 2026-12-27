# Action-CE 严格区间层：唯一实际资格的独立只读审阅

## 结论

这一次固定七组、本地有界精确算术资格的保存证据通过独立审阅。在声明的输入与支持范围内，未发现确定的源码、区间方向、实际返回或归档阻断。这里接受的是一次资格运行的原件及有限接口语义，不是七次科学实验，也不是对真实 B2、物理动作误差或生产 F64 整图的资格。

本审完整读取四个 Python 源、理论、协议、源 manifest、此前 ndu_theory 源审及其身份原件；完整解析 CALLS 的全部 125 行、17 个成功返回和 8 个预期异常；逐成员核对 10 件 ZIP 的原字、SHA、CRC 和 EOF。另以独立标准库有理数解析，对保存端点的显式等式、界和原检查逐项复核。**没有导入候选，没有重新求 exp/log/CE，没有 Taylor 求和或重跑矩阵，没有 H、模型、目标、native、Rust 或 Git 操作。**

源 manifest：`0bce9d76847fd810a005740ba2f69926d0ff3ee7af0963db75e288205b1f158b`。实际 ZIP：10,910 B，`419bfb1e028b448ffc5a96889b87ff9dffc9e55904d9b60089fa51e4dabe9f98`。原源码、协议和 actual 目录保持原字。

## 1. 从原始日志得到的计数

| 实际对象 | 独立读取结果 | 含义 |
|---|---:|---|
| intent | 25 | 顺序编号 1…25，每个只有一个相应终结 |
| return | 17 | 全部 tagged typed 图解码并逐字段重新投影核同 |
| exception | 8 | 原类型与声明的预期类型完全相同；消息和被拒绝输入均保留 |
| ordinary check | 75 | 与 CHECKS.json 同顺序；26 个语义条件及 49 个宽度条件从保存值独立核对 |
| CALLS 原行 | 125 | 25 + 17 + 8 + 75；每行完整 LF、canonical JSON 原字、offset/length/SHA 已保存 |
| 固定语义组 | 7 | 同一次 qualification 内的 C01–C07，不是独立研究实验 |
| 区间记录出现次数 | 238 | 包括 28 组 LSE 的内部返回、posterior 和主要输出；不是 238 个独立 oracle |
| Fraction 出现次数 | 846 | 全部规范分数；最大整数词位长 1,075，来自最小 subnormal 的分母 |
| 本审只读检查 | 1,043 | 身份、typed、生命周期、保存端点接线和原断言；不计作科学调用 |

17 个正常返回由 7 个 action-CE 返回、2 个 `node_envelope` 返回、3 个 binary64 解码和 5 个直接 exp/log 区间返回组成。C03 包含同一策略的平移版本，不能按名称把这次第二调用漏计。

## 2. 区间证明与实际保存边界

### 已静态审阅的数学方向

`exp_point` 在声明的 `|x|<=64` 内精确缩放到非负 `y<=1/2`，加至第 64 项；首个遗漏项为第 65 项，后续比值上界为 `y/66`。返回上下界来自正项和及几何尾，再逐次正区间平方并向外舍入；负参数使用正倒数。`log_point` 的 64 项 atanh 展开加到 `z^127`，下一项为 `z^129`，尾分母为 `129*(1-z^2)`；负尺度 `k*log(2)` 需要交换端点，源中已正确处理。

向外舍入的下端是 floor、上端是 ceil，负数也不是 toward-zero。四个 LSE 都先减精确最大值，因此正和下端至少为 1；单支持的 LSE 精确返回输入项。区间交集使用独立可证明的值/误差范围，交集为空就拒绝，不会静默写成预期值。

### 本审实际做了什么

本审没有重新生成任何 transcendental 值。对每个保存的 LSE，核对其精确输入 terms 与固定原 log、q、e 的线性关系，核对 shift/span、逐项保存 exp 区间的正性及 192-bit 网格、exp(0) 原返回、正和等于保存端点之和、最终 LSE 等于保存 shift 加保存 log 区间。随后核 raw/normalized CE、mass offset、gap、误差盒以及 posterior 的端点接线与独立范围相交。

这些是**保存值的一致性核验**；exp/log 真值包围依赖已全文审阅的有理算法与解析尾项，不是本审建立了第二个数值 oracle。源码身份、原请求和完整返回共同绑定这一结论。

七个 action-CE 返回各有七个主要区间。全部 49 个实际宽度小于原门限 `2^-120`，最大宽度恰为 **`2^-191`**。这仅是本固定输入集合的实际结果；没有把它扩为任意合法 Fraction 或任意跨度内所有输入的统一精度承诺。

## 3. 七组实际语义

| 组 | 原保存结果及独立核对 | 关键限定 |
|---|---|---|
| C01 | singleton Stop：raw 与 normalized 都精确为 `3/10`，gap=0，M=`1/5`；同 Stop 真比较 direct regret=0 | 菜单与支持都只含 Stop，不能推广到仅 policy 支持 Stop |
| C02 | 五个相同 q：normalized=`3/8`，正 log-mass 偏移保留，raw 更小；等误差 M=`1/7` | 常值的精确结果部分来自合法范围相交，不是独立验证所有底层 exp/log 的新实验 |
| C03 | 固定 logs=`4q`；中心 posterior 区间包含 `1/5`；gap 严格正且小于保存 log5 下界的四分之一；M 严格位于 `(1/10,1/5)`；平移 `7/16` 后 logs 不变 | supplied ideal-real logs 是合成输入；没有把它冒充实际 B2 softmax 原返回 |
| C04 | policy 只支持 Stop，但完整菜单的机会 gap=1；optimal error=`1/5`、policy error=`1/100`、direct=`121/100`；symmetric−direct=`703/50` | policy 外的 99 不进入 policy error，但最优侧 continuation 不被删除；当前 r 与共同费才在 direct 中抵消 |
| C05 | normalized=`1/5`，offset=`-1/2`，raw=`7/10`，gap=0 | raw 的抬高来自质量偏移，不是策略收益 |
| C06 | 极小支持权重及 M 的下端都严格正、上端均小于 `10^-20`；normalized=0；upper-box 输入跨度精确为 64 | 未裁掉罕见支持；本门不证明生产下溢行为与此 exact-law 一致 |
| C07 | 原词 `1/2`、负零、最小 subnormal 用独立整数位解释核同；保存 log-half 与 log-two 端点互为相反数；exp±1 的保存区间满足倒数及 outward 关系 | 未重新算 exp/log；负零的原 word 保留，实数解释为零 |

8 个拒绝分别为：Inf word、NaN word、普通 float 输入、exp 参数 65、log 参数 0、空支持、不可行支持、LSE 跨度 65。被拒绝 float `0.5` 在 intent 中保留原 `3fe0000000000000` 位串；本审没有用 JSON 数字把它改成 Fraction 后再接受。

## 4. 进程、归档与资源

保存请求确为本地 `python -I -B experiment.py actual_v1`，`retry=false`，create-only 输出。child 实际 exit 0、未超时，完整 stdout 50 B / stderr 0 B；墙钟 **1.261539654 秒**，用户 CPU 0.985279 秒、系统 CPU 0.079346 秒、Linux max RSS **11,136 KiB**。

55 秒墙钟、40/45 秒 CPU、512 MiB AS 是该子进程的限制；外层源码检查和 ZIP 写入/读回另在 child 之后执行，不能把 child 限额称为整个外层的硬限额。归档只含 10 件 actual 原件，源码由独立 manifest 及 source-before/after 绑定，不应称 ZIP 内另含完整源码。

本审逐个 ZIP 成员读至 EOF，计算 SHA 与 CRC，核对 size、member 唯一性和对应展开原字。SOURCE_BEFORE、SOURCE_AFTER、当前六件源/协议字节及 MANIFEST.original 相互一致。日志中的完整 return/exception 在原函数完成后、断言之前写入并 file fsync；这不等于 arbitrary interrupted inner locals 已保存，也没有新增目录 crash-durability 的证明。原来未声明的能力不由本次通过补齐。

## 5. 本审一次元数据收尾错误，独立保留

第一次只读审阅程序已完成全部 1,043 项检查，并保存 READ_LIST、ARCHIVE_CHECKS、CALL_LEDGER、COMPLETE_TYPED_RETURNS、INTERVAL_ENDPOINTS、CHECKS 六件完整结果。随后生成本审 RESULT 时，误将 PROCESS 中普通 elapsed-time float 交给严格 typed-return 编码器，实际报 `TypeError: float`。

`AUDIT_FAILURE.original.json` 保留该真实异常及同一份全部通过的检查前缀；原审阅程序也保持不改。独立 `finish_metadata_only.py` 只消费这六件已保存输出，核其一致性及原件身份，再用普通 JSON 保存运行元数据。它不重新解码/评价候选，不运行 75 项资格条件，不重算 exp/log/CE，也不重跑矩阵。此错误是 peer 摘要序列化错误，既不抹掉失败历史，也不改变原资格 child exit 0。

## 6. 可以接入什么，仍缺什么

当前 `policy_gap.hi` 可供已审 Fraction node 接口使用；posterior M 上界可用于已证明的精细传播式。真实 B2 接入仍必须绑定原 pre-target 五值、fixed policy/log words、支持、实际动作误差的来源与同域前提，raw-log mass 偏移须按正确层保留。本次没有读取这些新的物理/目标数据。

`physical_action_error_premises_verified=false`、`production_IEEE_graph_error_verified=false` 等边界与所有原返回一致。没有证明神经网络 uniform error、硬 codec 可微、真实策略改进、NDU 全域最优、GPU/native 可用或生产 CI。旧九案、B2、Gaussian、positive-drift 与全部失败原件不变。
