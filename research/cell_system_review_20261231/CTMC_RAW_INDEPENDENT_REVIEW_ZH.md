# CTMC R5 原始归档与 36 点比较独立复核

## 结论

固定结果提交 ba65f02cbb486286772e24f98bc7031063977e1c 的原始 CTMC 归档已完整读取，长度、SHA-256、Git blob、内层归档、全部成员和保存结果一致。本次独立标准库检查器实际退出 0，完成 **63,101 项字节、结构与已存算术断言**；不是 63,101 个新科学样本。

原 36 个冻结点全部通过相应 coarse 0.02／fine 0.01 门。每点的 CTMC 保守误差上界也严格小于同点旧 state_barycentric R4 的已存 F64 误差下界。此处 R4 是状态投影比较，**不是 posterior validation R4**。旧 R4 本来的 21 个过门、15 个失败及 overall=false 均保留。

这项结果支持原固定参数、初态和时刻上的替代方案。它不单独证明任意初态、全空间、全时间、输入持续变化或真实 Agentd 的闭环稳定性。后续 R16 的均匀算术结果另见 [当前研究状态矩阵](CURRENT_RESEARCH_STATE_MATRIX_ZH.md)，不能追溯扩大本 R5 原资格。

机器结果：[CTMC_RAW_READONLY_RECHECK_V3.json](CTMC_RAW_READONLY_RECHECK_V3.json)。实际检查器：[recheck_ctmc_archive_v3.py](recheck_ctmc_archive_v3.py)。

## 固定身份与执行历史

| 对象 | 身份 |
| --- | --- |
| 科学源码 | 91a95f434195d249c56f75e8a0da54df0572452d |
| 原结果提交 | ba65f02cbb486286772e24f98bc7031063977e1c |
| 原科学执行 UUID | d3165cf3-0b59-40fd-882f-14966d85ec46 |
| 原冻结 payload SHA-256 | c651ad1a3fafbd59eadc3abe2c77cb62320240080acb590aacfe82b33f4a5140 |
| 外层 ZIP | 8,350,220 字节；SHA-256 029d2916828923c54cb472af6d80d0c8535f1af075f58fc9afed289fee973188 |
| 外层 Git blob | 83ab88d7ddeff5974ba5d7ca5b7d85d58e64b434 |
| 内层 ZIP | 8,341,086 字节；SHA-256 cd9c03fa55d7e21bf760d23cbafdb95e81ae8159645824de6f69996c3b40b2f2 |
| 原 RESULTS.json | SHA-256 89768037bafbebacd36c2141d793361071e7f78f0504ab946039f4f295617d9e |
| 本次检查器 | 29,824 字节；SHA-256 2e215c2d23c0a22053d582e9fab0fe3c655170c0b8d7a33ec77dbc026347f3cf |
| 本次机器结果 | 111,272 字节；SHA-256 3007dbe08dc64c7df0e66f371a248afbcee8071a11806e08ea3964843063ad79 |

原协议先尝试可用云资源：Colab 无 ready account／容量冲突，Kaggle 三个账户返回 401。没有成功提交云科学任务。随后是冻结 payload 的 **唯一首次 ROG CPU 科学执行**，而非另一个 UNKNOWN 科学任务的重跑。

先前 e5f6da5 中的 unknown_popen_return 是 controller 的源码分支修复；准备阶段实际是 0 execute、0 science，不能据此虚构一个已经观察到 UNKNOWN 的 CTMC 任务。另一个 TOMAS owner 的 UNKNOWN 属于不同身份，本结果没有解决它，也未对它重新提交。身份依据为固定提交中的 [执行来源](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba65f02cbb486286772e24f98bc7031063977e1c/tools/hcsn/state_generator_20261230_r5/results/EXECUTION_PROVENANCE.json) 和 [原包装回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ba65f02cbb486286772e24f98bc7031063977e1c/tools/hcsn/state_generator_20261230_r5/results/CTMC_CLOUD_RECEIPT.json)。

本次归档传输曾超时，留下 1,572,864 字节原前缀；后续按同一不可变 URL 的 HTTP 206、精确 Content-Range 续读。完整前缀、最终长度、完整 SHA 和 Git blob 均核对。元数据联网超时的旧传输记录与最终身份核对记录分别保留；传输恢复不是新的科学执行。

## 实际复核范围

| 层次 | 本次实际读取／重核 |
| --- | --- |
| 外层归档 | 9 个唯一成员、CRC、路径和完整字节；wrapper、资源读回、stdout／stderr、实际 child.py、内层 ZIP、科学 receipt |
| 内层归档 | 8 个成员；manifest 恰好覆盖其余 7 个成员，长度与 SHA 全匹配 |
| 来源 | 10 份冻结科学／协议文件与 8 份发布结果文件的 Git blob、固定 ref、字节；源码 before／after、一致的实际 materialization 清单 |
| 日志 | 4,980 个有序事件，按原 scope index 对齐 2,490 个开始／完成配对，允许真实嵌套；无未完成、重复或失败 scope |
| 权重 | 24 张表、8,472 个已存权重；Q512 区间递推、下一项、存储 F64 舍入及误差／质量／尾界恒等式 |
| 生成元 | 6 组、1,704 行；实际 NPY destinations／counts／probabilities 与 JSON 行对应，零 padding、总质量 2^48、存储 dyadic 与逐行 L1 误差 |
| 数组 | 24 个实际 NPY 成员的 dtype、shape、extent；693,672 个保存的 power 浮点值全部解析并检查有限性、非负性和声明包络 |
| 标量组合 | 用保存的 powers、投影权重和 Poisson 权重重构 240 个 CDF 的 84,720 项点积；精确 Fraction 与顺序浮点和、各误差分项及最终区间相符 |
| 更新读出 | 72 个累计分量的原固定不应期位移、分量组合与误差项；36 个最终点的 fresh／mixed、参考区间、判定门及旧 R4 比较 |

浮点点积按原操作顺序重构，其精确乘加参考使用保存 F64 的精确有理值。这里没有调用原模型、构造新生成元、推进新矩阵幂或生成新轨迹。

特别保留以下限制：

- 未重新执行 691,968 个生成元幂递推。数组字节、范围和下游读出相符，不等于本检查器独立证明每个 power 是原递推的唯一结果。上游已发布的 saved review 有其自身全幂递推复核；那是不同审核记录。
- 未重新执行指数种子的完整 Taylor 证明。本次核对保存区间之间的精确递推与声明误差恒等式，使用原理论适用前提。
- 未重新打开旧 R4 的完整 3,092,711 字节原 RESULTS；本次核对固定来源摘要、原导出的 F64 精确值及相同冻结参考区间。不能将导出比较称为全旧模型复算。
- 没有新的金融／Gaussian／ODE／LP／优化／随机路径调用，没有新的 provider 或 HIA 调用，没有 runtime adoption。

## 保存数值与比较

固定物理量为 D=0.32、漂移 −0.2／0／0.2、reset=0.85、不应期 h=0.2、上边界 R=4。初态为原 fresh／mixed 两种，时刻为 0.2／0.6／1.2；网格间距为 1/8 和 1/16，K 分别为 192 和 512。冻结协议见 [EXECUTION_PROTOCOL_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/91a95f434195d249c56f75e8a0da54df0572452d/tools/hcsn/state_generator_20261230_r5/EXECUTION_PROTOCOL_ZH.md)。

| 已存量 | coarse 最大值 | fine 最大值 |
| --- | ---: | ---: |
| CTMC 对冻结参考的保守误差上界 | 0.008160592865385207 | 0.0014343713031477624 |
| 读出数值误差上界 | 1.3926430553700567e−12 | 2.719962602485377e−12 |
| 相应格式旧 R4 的最大保存误差上界 | 0.019948334973771686 | 0.012502459428187729 |
| 原格式门 | 0.02 | 0.01 |

各行“最大值”可能来自不同点，不能拿最大值相减当作配对收益。严格的逐点比较保存在机器结果的 point_results，共 36 条，均用 Fraction 判定。

精度改善说明原 CTMC 构造在这个固定面板上有效；没有仅以“仿生”“细胞”或更多状态的名称推出优势。上出口作为失败吸收态、固定不应期作为物理延迟、初态／reset 只在事件边界投影等都是实际数值合同，而非通用细胞智能的证据。

## 计算成本与资源

原科学计数精确等于预注册上限：24 张权重表、1,176 个指数级数项、216 次外向平方、8,472 次 Poisson 更新、6 个生成元／1,704 行、2,112 个矩阵幂步／691,968 个幂行分量、240 个 CDF／84,720 个加权项、72 个累计分量和 36 个检查点。计数是已发生的原工作，不是本次审核新增的算子调用。

原时间是嵌套区间：

| 原记录时段 | 秒 |
| --- | ---: |
| 科学主体 | 14.530555445002392 |
| 科学过程含内层归档 | 15.232922230992699 |
| 包装至归档完成 | 15.505753386998549 |

这些时间不能相加，也不能当作与其他系统的公平速度对比。本次独立检查器的报告计时为 0.6635498329997063 秒，排除此前传输、资料读取及外部工具开销。

实际父进程地址上限 256 MiB、子进程 1 GiB，合计 1.25 GiB；两者绑定同一 CPU。cgroup 的 5 GiB／单 CPU 是另一层限额，不是实际使用量。父、子分别记录的峰值 RSS 相加不是同时发生的进程树峰值。实际 child 已 reap，正常终态和包装收据一致。

## 审核器自身失败记录

本次审核有两个未通过的先行版本，均不修改原数据：

1. V1 错把 scope journal 当作相邻的 start／complete，遇到真实嵌套时拒绝。修正为以原 scope index 配对并额外检查唯一性、完整性。
2. V2 错把 JSON 的实际行长度当作 NPY 固定三列长度。原实现先建零数组，再仅写有意义的 1–3 个槽；V3 校验有效前缀完全相等，并要求全部剩余 destinations／counts 为零。没有放宽质量、边界或 L1 检查。

V1、V2 的原 exit 1、无成功结果文件和 stderr 均保留在私有证据备份。V3 的 exit 0 与完整结果是本报告采用的资格。它们属于审核器 schema 假设修正，不是原科学方法失败，也不计作新科学运行。

## 可复核入口

取得上述固定提交中的原 CTMC_CLOUD_RESULTS.zip 后，可从机器结果的 18 行来源清单重建只读源码输入；帮助脚本只下载并核对文本字节，不导入项目：

~~~bash
python fetch_fixed_audit_sources.py \
  --review CTMC_RAW_READONLY_RECHECK_V3.json \
  --output CTMC_SOURCE_READBACK.json

python recheck_ctmc_archive_v3.py \
  --archive CTMC_CLOUD_RESULTS.zip \
  --source-readback CTMC_SOURCE_READBACK.json \
  --output CTMC_RECHECK_NEW.json
~~~

输出采用 create-only，保留原资格文件。[fetch_fixed_audit_sources.py](fetch_fixed_audit_sources.py) 对每份文件同时核对固定 ref、长度、SHA-256 和 Git blob；无需复制 200 KiB 的源码快照到这份公开审计目录。
