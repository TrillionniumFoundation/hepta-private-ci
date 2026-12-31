# HCSN baseline 单次 Colab 轨迹：独立只读审计

## 结论

本次固定 `clean_d2` 的 7 参数实验达到了预先设定的后验根距离门限。26 次标量提交、29 次完整图观察、两个轮末诊断，与冻结协议、逐事件轨迹、方法调用账目和正常子进程终态一致。独立标准库审计只执行一次，**618/618 项检查通过，54 份输入前后 SHA256 相同**。没有重新导入或运行 HCSN 图、mpmath、NumPy、旧求解器、旧资格或 Colab。[E1–E4]

第 13 次提交后，标准化坐标的后验根距离上界约为 `4.675088218573078e-10`，尚未达到 `1e-10`。第 26 次提交后，该上界约为 **`2.200908767865066e-14`**，在首个通过检查的轮末停止。这里报告的是已有区间包含与收缩假设推出的距离上界，没有直接观察未知精确根或读取 TRUTHS。[E1, E2]

结论限于同一固定解析图、同一局部盒、同一预条件矩阵和同一目标。执行结构是 **一个物理进程、7 个逻辑 owner**。它提供了有读龄、坐标舍入和完整函数观察的条件异步更新实例；没有提供一般大模型历史权重恢复、真实多主机通信性能、恶意节点诚实性或等精度端到端加速证据。

## 1. 来源、准入与实际终态

生产 source freeze 为 `f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523`，绑定 33 份文件。实际归档增加 freeze 本身、单次授权、root review 和两份已有资格原件，共 **38 个成员、903,771 B 展开数据**。压缩包为 170,567 B；实际 Colab 入口为 240,106 B，低于冻结的 262,144 B 源码门。本审计以纯文本替换重新核对模板与入口逐字节一致，没有执行 builder 或入口。[E3, E5]

既有资格为一次调度、8/8 组通过。此次只核对其身份、结果与实际准入的对应关系，没有重跑资格或扩大成对整个旧测试集的重新审阅。child 的 source-before 覆盖 33 份生产冻结文件，source-after 覆盖含准入材料的 38 份；outer 的 before/after 均覆盖全部 38 份。四个来源快照与本地原件一致，未记录源变动。[E1, E3, E5]

外部 HeptaRuntime 收据构成同一请求与同一源码身份的 `PLANNED → REMOTE_TERMINAL → COLLECTED` 链；provider terminal 为 `succeeded`，run 的 `submit_attempts=1`，观察收据引用同一 job/payload，release 阶段为 `released` 且 release 尝试 1 次。`submit_local` 的排队记录和后来的 run/observation 是同一次任务的不同阶段，不能加成多个科学执行。内层仅启动一个 owned child，正常 exit 0，`terminal_unknown=false`，没有超时或 kill，云执行已停止。[E3, E6]

原始 10 份产物总计 **579,302 B**。独立审计重新检查每一传输块的 base64 解码、偏移连续性、块 SHA、版本一致性、拼接后完整 SHA，以及 provider manifest、收集 manifest、本地产物间的对应。没有缺失的预期产物。两个 stderr 均为空；child stdout 解析后等于 child public JSON，provider stdout 解析后等于 bundle receipt。[E3, E6]

前置的源传输错误和其他未明终态过程另有原始收据保留。**本报告中的零重试是本次已绑定科学执行的零重试**，不是整个研究会话没有前置失败；这次成功不能关闭此前无关任务的 UNKNOWN。

## 2. 审计重算了什么

本次审计完整静态读取了实际调用链的 14 份 Python/模板文件及桥接、实际协议、核心同行审阅文稿；对冻结的其余文件做字节绑定。精确读取范围与身份另见 `READ_SCOPE_V1.json`。旧整盒 RESULTS 作为固定历史依据解析相应记录，没有重新求 Hessian、重新估计收缩率或把目录枚举称为语义审计。[E5]

独立脚本只从原 DESIGN 解析全部 49 个非零有限小数矩阵项，从原目标文件选择唯一的 `clean_d2` 七元向量。微小的非零项没有阈值截断。每次更新重新形成精确有理区间：

\[
I_i=\widehat z_i+\sum_{j=1}^{7} A_{ij}\bigl(y_j-F_j(\widehat z)\bigr),
\qquad F_j(\widehat z)=[\ell_j,r_j].
\]

审计以带符号乘积的区间和重算上下端点，核对中点、nearest-even 网格值，以及存储值到整个区间的最坏距离。它使用**已经保存的函数区间**，没有重新评价函数。存储的 406 个端点均为规范有理数且分母为 2 的幂；原始 `_mpi_` 内存元组未另外留存，因此端点的实际转换还依赖冻结转换器、可信串行 wrapper 和既有资格，不能声称做了第二次独立函数区间计算。[E1, E2, E5]

`q=3/10` 仍有明确历史前提：原 whole-box 结果的高精度显示端点按已审 mpmath 1.3.0 格式化语义加宽精确 `1e-70`，再进行有理数比较，结果严格小于 `.3`。本次验证了这段来源和精确比较，没有形式化验证整个 mpmath，也没有把原记录本来仅冻结的较宽有理门改写为原生 `.3` 检查。实际点区间则通过二进制端点转换，不使用显示字符串取端点。[E5]

## 3. 26 次更新与误差门

所有事件 `k=0,…,25` 都满足 owner=`k mod 7`，坐标 `j` 读取状态版本

\[
s_j(k)=\max\{0,k-((k+j)\bmod7)\}.
\]

182 个坐标读取的最大读龄是 6。读龄 0 至 6 的频数分别为 32、30、28、26、24、22、20。每个连续 7 次提交都覆盖全部 owner；owner 0 至 4 各提交 4 次，5 和 6 各提交 3 次。27 个保存状态均在 `||z||∞≤1e-5` 盒内和 `2^-48` 网格上。每次仅更新所属坐标，26 次确实均改变了完整状态，query、reply、commit 的上下文与状态摘要全部相符。[E1]

恒等项来自同一混合读取向量的旧 owner 坐标，没有把当前坐标与旧向量上的函数值混用。一个事件的全部七个观察也对应同一输入身份。该条件使逐事件计算适用冻结的收缩更新论证。[E1, E5]

中心变换残差上界约为 `1.249990824270848e-6`，低于 `5e-6` 的准入门；`E0=1/140000` 覆盖中心根距离界和正误差平台。全部坐标总误差通过 `ε=1e-14` 门，最大值的向外十进制上界为 **`1.707083959698055761327e-15`**。这包含区间评价与实际量化；最大区间宽度的向外上界为 `2.692438408862970504214e-71`，所以本次存储误差主要由网格舍入贡献。它并不意味着一般任务的评价误差也这么小。[E1, E7]

| 已提交事件 | 预条件残差上界，约 | 后验根距离上界，约 | 先验包络，约 | `≤1e-10` |
|---:|---:|---:|---:|---|
| 13 | 3.272561753001155e-10 | 4.675088218573078e-10 | 2.142857152857143e-6 | 否 |
| 26 | 1.540636137505546e-14 | 2.200908767865066e-14 | 6.428571558571429e-7 | 是 |

后验公式为 `r/(1−q)`，先验递推为 `E←qE+ε`。两者逐个有理数核对。**实际停止依据是完整当前状态上的后验检查**；第二轮的保守先验包络本身还没有达到 `1e-10`，不能把这次快收敛说成所有允许延迟轨迹的两轮最坏情形保证。[E1, E2]

最终标准化坐标的显示值为：

```text
(-3.1249999921101335e-7,  6.249999984220267e-7,
 -1.2500000003967670e-6,  9.375000011857537e-7,
 -6.2499999842202670e-7,  3.125000098691544e-7,
 -9.3750001539660840e-7)
```

这是计算得到的网格状态，不是从 TRUTHS 得到的真参数。完整 Fraction 保存在原轨迹与审计结果中。按固定尺度 `(.01,.01,.1,.1,.1,.01,10)`，物理坐标逐项距离上界分别不超过 `2.200908767865066168510e-16`（第1、2、6项）、`2.200908767865066168510e-15`（第3、4、5项）和 `2.200908767865066168510e-13`（P）。[E1, E7]

### 原始观察残差

下表是最后一次完整观察的 `f(z)−y` 区间。使用标准库 Decimal 对已审精确分数按 22 位有效数字向外显示；上下端点最后一位的差别主要是报告显示加宽，不是实际区间宽度。原件保留完整有理端点，未把浮点显示相同的两端改成零宽度。[E1, E2, E7]

| 观察 | 显示下界 | 显示上界 |
|---|---:|---:|
| F(80) | −6.579300297115963166809e-15 | −6.579300297115963166808e-15 |
| F(90) | −3.601910446149114258566e-15 | −3.601910446149114258565e-15 |
| Call(100) | 2.036580683295773109881e-15 | 2.036580683295773109882e-15 |
| Call(150) | 1.002933145578006249704e-15 | 1.002933145578006249705e-15 |
| G(80) | −6.505464599601284357430e-15 | −6.505464599601284357429e-15 |
| Call(80) | 2.771204143650268375600e-15 | 2.771204143650268375601e-15 |
| F(100) | −1.694552626335877716550e-15 | −1.694552626335877716549e-15 |

## 4. 观察和字节账目

29 个 point 调用由 1 次中心准入、26 次坐标事件、2 次轮末诊断组成。没有额外启动点，没有失败前缀或科学重试。每次实际观察都构造一次 ClosedHX，按 80、90、100、150 的固定顺序计算 4 个资产方法对；单行 A 更新仍使用完整七观察。[E1, E2]

| 角色 | 尝试 | 完成 |
|---|---:|---:|
| 完整 point／observer | 29 | 29 |
| ClosedHX 构造器 | 29 | 29 |
| equity | 116 | 116 |
| first_hit | 116 | 116 |
| 选定区间解码 | 203 | 203 |
| 二进制端点解码 | 406 | 406 |

完整 trace 另记录 3,480 个 CDF 请求、870 个单点 CDF cache entry。依照冻结的缓存清空与命中分支，这对应 2,610 次点内 CDF 复用；它是由源码和记录推导的计数，没有新增计时器。whole-point cache 为 0。[E2, E5]

29 个调用只有 **25 个不同的精确输入**：观察索引 0、1、2、3、4，也就是中心准入与前四个事件，都使用零向量，但 baseline 仍执行了五次完整观察。本次只把重复工作准确记账。将来若复用，必须另行绑定完整输入、图、目标／矩阵语义及数值精度，并测量缓存读取和核验成本；本数据没有产生缓存版的实测速率。[E1, E2]

| 逻辑编码类别 | B |
|---|---:|
| 初始 context packet：9,191 B × 7 | 64,337 |
| 26 个 query | 16,026 |
| 29 个 reply | 81,843 |
| 26 个 commit | 8,897 |
| **总计** | **171,103** |

这些是实际生成的编码长度，query/reply 已走解析路径，commit 编码被保留。七份初始 packet 含来源摘要、A、目标和调度上下文，不是七份源归档。这些字节没有通过真实多主机网络发送，不能当作网络流量或通信耗时。[E1, E5]

显式有理运算账目也相符：2,166 次 attempted/executed/completed，7,600 次 number check，26 次舍入，最大 748 位，低于固定 8,192 位门。该统计只描述被显式计量的 Fraction 操作，不是全部 Python 整数运算、哈希、JSON、图内区间操作或机器指令数。[E1, E5]

## 5. 成本及其包含关系

| 范围 | wall s | CPU s | RSS KiB | 含义 |
|---|---:|---:|---:|---|
| 29 个 point 内层记录合计 | 12.245617077 | 12.164635761 | 未单独测 | 已包含构造与资产方法 |
| core body | 12.296973645 | 12.215670826 | 未单独测 | 含 point、journal 和坐标算术 |
| child 主函数记录前缀 | 12.785791341 | 12.622939129 | 26,716 | 尚不含最后成本／public 工件序列化 |
| **完整 owned child，wait4** | **12.905510705** | **12.715542** | **26,716** | 包含启动、导入、绑定及最终子工件 |
| outer parent 前缀 | 12.951687279 | 0.094310635 | 114,548 | wall 已含等待 child；止于 receipt 写入前 |

point、core 和 child 是嵌套范围，不相加。独立父进程 self CPU 与完整 child CPU 可以相加，得到 **12.809852635 CPU 秒**，但这仍不包含 parent 最后的 receipt/stdout 写入以及所有 provider/router 开销。parent 的 RSS 是该进程高水位，不与 child RSS 加成同时峰值。[E2–E4]

单点 wall 的 min/median/max 为 0.357333551／0.379277325／0.650943152 秒。29 个构造器 wall 合计 2.041633102 秒，116 个 equity 合计 10.121931713 秒，116 个 first_hit 合计 0.031067209 秒；这些均包含在 point 费用中。部分 first_hit 的 CPU 差记录为零，只表示当前计时分辨率下差值为零，不表示该方法没有执行或没有成本。[E2, E4]

实际 child 的限制是单 CPU affinity、512 MiB **地址空间**、CPU soft/hard 210/211 秒、wall 240 秒、单文件 8 MiB；core 内部 wall 门为 180 秒。provider 任务 timeout 为 300 秒，资源契约允许的 wall 上限为 600 秒。实际完整 child 未触碰任何这些上限。[E3, E5, E6]

child 显式读取 76 次、1,807,542 B；outer 显式读取 83 次、2,337,158 B，两进程计量范围合计 4,144,700 B。这不包含所有 Python 和 mpmath 导入、旧模块 loader 以及全部操作系统 I/O，也不包括物理网络。170,567 B 源归档、579,302 B 收集产物和 171,103 B 逻辑 packet 是不同对象，不应混成同一种通信量。[E3, E4]

provider 事件中，allocate、bind、submit_local、run、release 各有一次 intent/response 配对。其 elapsed 是控制层阶段时间，包含等待和调用开销，不能用 run 的约 60.61 秒代替图计算的约 12.91 秒，更不能据此生成计费金额。原始 provider 总 CPU、全部物理 I/O 和账单费用没有记录，审计结果保留 null。[E6]

资格成本另列：已有资格完整 child wall 0.287523673 秒、CPU 0.266919 秒、RSS 17,100 KiB。独立只读审计本身的计量前缀 wall 1.103648938 秒、CPU 0.832424024 秒、RSS 22,148 KiB，也不归入 baseline 图执行。[E4, E8]

## 6. 已闭合与仍需实证的范围

本次闭合了固定 clean_d2 实际轨迹的来源、准入、逐步调度与误差门、完整七观察费用、条件后验目标及完整正常终态。原始记录保持原字节，没有为了通过审计改写 frozen source、轨迹或结果。[E1–E6]

仍未由本次结果证明的事项包括：整库形式正确性；盒外全局反演；从任意少量 input/output 唯一恢复历史 LLM 权重；真实多节点网络与并行收益；一般任务保持；缓存或 coalesced 方案的实际收益；与旧不同容差同步求解器的公平速度对比。root 的新 coherence 推导和任何缓存修订都不属于此次冻结执行，不能把其理论效果倒填到 baseline 成本。

当前具体的后续优化依据是前五个同点重复调用以及稠密 A 对完整观察的共同依赖。对这些点做新方案时，应保持数学对象和精度门一致，单独冻结和测量，并以本次原件为比较基线。

## English abstract

An independent, single stdlib-only audit passed 618 checks over 54 immutable inputs. The collected Colab baseline performed 26 coordinate commits and 29 full graph observations, with 29 model constructors, 116 equity calls and 116 first-hit calls. All source bindings, stale-read versions, exact interval updates, nearest-even 48-bit grid writes, encoded packet lengths and terminal records agreed. The posterior root-distance bound was approximately 4.6751e-10 after 13 commits and 2.2009e-14 after 26, meeting the frozen 1e-10 threshold at the second checked epoch. The complete owned child used 12.9055 wall seconds and 12.715542 CPU seconds. Nested timings are not additive. This is a fixed seven-parameter conditional contraction experiment in one physical process with seven logical owners, not a result about general LLM weight recovery or physical distributed speedup. The original whole-box and mpmath display-guard assumptions remain explicit. No graph, numerical library, prior qualification or cloud experiment was rerun for this review.

## 证据索引与身份

相对路径按完整交付包的 `original/` 与 `audit/` 目录说明。公开包不含原始 provider 私有请求／传输文件，另提供脱敏投影；完整原件保存在私有 Library 归档。

| 引用 | 原件或审计结果 | SHA256 |
|---|---|---|
| E1 | `original/actual_colab_v1/artifacts/result/CORE_TRAJECTORY.json` | `c06cab8bd9b0c4be1bdaa74f984ead2a74cce267e57deb212498c8b328837d4c` |
| E2 | `original/actual_colab_v1/artifacts/result/HCSN_PUBLIC_RESULTS.json`；`OBSERVER_TRACE.json` | `ea2bfffbfc447067300b76f2088369938fc260751bb8746863edbd8756567ca5`；`9152860e828ddb31a448b8707eafd8f82b40a6ce0e6d976b600f5fcd9090a976` |
| E3 | `original/actual_colab_v1/artifacts/result/BUNDLE_EXECUTION.json` | `4c238b2bed95882950ebcd5461a8066888c8289f34c2c6c5c43f2e2c021c04de` |
| E4 | `original/actual_colab_v1/artifacts/result/HCSN_COST.json`；`audit/readonly_actual_v1/PEER_AUDIT_RESULTS_V1.json` | `46f340e3da8b0310e370e8c534272aeedee2f02e027c4270b5136eb6ae9ce4ca`；`b677c8cce427c8557ad6f9637d8dde5705333a238c0fbd6b07f77faa5ba3f1a1` |
| E5 | `original/SOURCE_FREEZE_V1.json` 与其逐项绑定的协议、源码、原 DESIGN/RESULTS/target | `f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523` |
| E6 | `audit/readonly_actual_v1/PROVIDER_RECEIPTS_PUBLIC_PROJECTION_V1.json`，绑定两份私有原件 SHA | `18b3ee5f616710306f30eac1b98c07a01e8944cffa86f7e4082d760f1ede46bd` |
| E7 | `audit/REPORT_DISPLAY_VALUES_V1.json` | `bfd3f97ac43fe6967589578eb9172d6980f9514ba31b0348210fb06f25efd022` |
| E8 | `original/qualification_v1/STUB_OPERATOR_RECEIPT.json`，公开另有摘要；`audit/AUDIT_EXECUTION_RECEIPT_V1.json` | 资格原件 `bc3f2b2d7268b59fb8181fe7d0f78087d7b45708b98e724746189fa4a50b98a9`；审计执行收据见交付 manifest |

独立审计源码为 `audit/audit_saved_baseline.py`，SHA256 `3824a573584bd8035ffc7a56f455dddedd524e09414f9bbc4f9bdf728cd98a1f`。新输入清单 SHA256 为 `887a3730af7d4d657f2c9674452b63b0c54566a2cad5e5e23f90835622413eb7`，新审计源码冻结 SHA256 为 `4d76823420afc9c6e8038b4625b542a4fd0cc6cded277a41ef7c0266995ba59d`。这些身份描述复核工作，不替代原实际执行的 source freeze。
