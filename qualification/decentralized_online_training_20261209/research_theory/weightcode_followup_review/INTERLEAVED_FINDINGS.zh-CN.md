# 已完成交错计时：独立原件复核

## 结论

**完整原件现已补齐并独立验证。** 八份新 delta NPZ 全部与原单次 delta 逐字节相同；固定父参数及三项原 add_dense 运算只需重建同一个已知 child 一次，即得到原 `6c9bc3bd…` canonical SHA，且八份原 70 张量身份与重建后的所有 C-order bytes 摘要相等。没有重跑程序或模型。

固定顺序 A B B A A B B A 的八次执行全部报告相同 child 和 257 个改值。四组事前固定相邻配对中，B 的 update 时间、同范围外部 wall 和 cgroup CPU 都较低。独立以 Decimal80 重算的几何 A/B 分别为 **1.2168744431、1.2148951012、1.1865631675**。按 (1-1/(A/B)) 表达，B 的几何相对 update 时间少 **17.8223%**，同范围 CPU 少 **15.7230%**。

这只描述同一个公开、已知、固定工作负载的四组重复计时。没有独立任务样本、BP 对照、总体显著性或一般训练加速结论。原先单次原版 **128.0504143126309 s**、候选 **151.1566130979918 s** 的负结果完整保留，候选在那次比较中慢 **23.1061987853609 s**。新的交错序列不覆盖旧结果。

## 原始时间与 CPU

A 是原程序 `b003c6b9…`；B 是仅删除死诊断的候选 `c9ac84fd…`。下列 update 来自各自完整 `UPDATE_RECORD.json`，CPU 是从 `OBSERVATION.json` 保存的原 `cpu.stat` 前后整数微秒直接相减；没有将 RUSAGE_CHILDREN 当作完整进程树 CPU。

| 序号 | 程序 | 原 driver update/s | 同范围外部 wall/s | cgroup CPU/s |
|---:|:---:|---:|---:|---:|
| 1 | A | 162.796441474 | 163.099065188 | 402.701586 |
| 2 | B | 157.388860231 | 158.427618540 | 354.809848 |
| 3 | B | 94.502334842 | 94.802867178 | 280.026708 |
| 4 | A | 105.609456010 | 105.888846768 | 312.165997 |
| 5 | A | 205.206431206 | 205.454069025 | 430.927321 |
| 6 | B | 135.805691202 | 136.060410134 | 324.753559 |
| 7 | B | 107.250650296 | 107.537084251 | 299.308048 |
| 8 | A | 134.641466478 | 134.921476475 | 353.392983 |

| 冻结配对 | A/B update | A/B 外部 wall | A/B cgroup CPU |
|---|---:|---:|---:|
| 1、2 | 1.034358094 | 1.029486315 | 1.134978604 |
| 3、4，按 A=4/B=3 | 1.117532770 | 1.116937176 | 1.114772227 |
| 5、6 | 1.511029688 | 1.510020945 | 1.326936408 |
| 7、8，按 A=8/B=7 | 1.255390677 | 1.254650686 | 1.180699902 |

CPU 记录的测量窗口与八次 `run_update` 对齐，patch 应用、完整参数核对、外部源校验和日志写入不在这个窗口内。整个专用 cgroup 的总 CPU 比八个窗口之和多 **13.659763 s**，不能把该外部开销偷偷加入一边。原 source 核验与实际计时 wrapper 均已只读核对；独立算术没有导入或调用 producer 的 `paired_analysis`。

wall 跨运行变化明显，主机负载在原件中逐次保存；这里没有机器完全独占的证据。交错配对减少了一些固定顺序混淆，但四对不是独立任务，也不能把可变负载彻底排除为因果因素。CPU 与 wall 在这组配对中方向一致，支持这个具体删除工作量的候选在本序列成本较低；不能由此推断任意程序或权重编辑比 BP 快。

## 身份与原件保管范围

本次独立验证了 RESULT 原字节 SHA `500d670c76122de5bb3dd918664c75a3d802dc8fdbdcb8f407556b3c930f6997` 及 16 份 UPDATE_RECORD/OBSERVATION 的传回 SHA/长度。每份 OBSERVATION 与 RESULT 对应项完整相等，UPDATE_RECORD 的输入、driver 时间、子进程 exit 0 和 delta 摘要一致。全部执行一 attempt、零替代、无失败、无额外测试读取。

完整 source manifest 的 **558 项**与原固定 pins 对上。初始 metadata 复核时本地只有 549 份源；完整官方包回收后，**558 份实际源文件全部重新计算 SHA256 与 Git blob 身份通过**。12 份原 HF 资产、checksum 清单和七份原 SCAN 文件也均直接读取原 bytes 核验。初始范围较小的 JSON 保留，不把它追改为已经拥有后到原件。

八轮非程序输入均与真实原版相同：experience、forward、layout、params 四份摘要逐项一致。程序 A/B 的本地原字节分别重新 hash；sandbox、解释器、driver、四线程、8 GiB 和单程序 300 s 均与原回执一致。原始 cgroup 确认 4 CPU/8 GiB，完整 job 成功且在 3,600 s 上限内。

八轮 metadata 均声明完整 child `6c9bc3bdaf347dfb6c868a71f17506bea58ab51f82707f236692604dc34198a0`，与原 child 逐张量 bytes 相等；70 张量的摘要一致，非零改动集中为 embedding 128、head row 128、head bias 1，共 257/803,975。八轮 delta SHA 均为 `8057047b4015f31fd76ebc03411d0e5f8e0bac37ed747bdfe63354329fc3c005`。

首阶段 `interleaved_metadata_v2` 明确记录当时尚未持有八份 raw delta，这一原记录未覆盖。后续 `raw_custody_v1` 独立检查 `ABBA_CENSUS_RAW_V1.zip`：468,229 bytes，SHA `a5ab1899ca02cdd1b0a88d4eec61f8448b0a7c380284caa069b4c504378e3ffa`，80 个 ZIP 成员与 79 项内容索引及清单本体全量相等；每成员长度和源前后 SHA 一致。

八份新 delta NPZ 均为 25,418 bytes，实际全部与原单次 NPZ 逐字节相同。独立读取完整原父模型，核 canonical `9cee872c…` 与 803,975 个 FP32 参数，再根据原 patch 的三项 add_dense 以原语义执行 FP64 相加、一次 FP32 cast、相等坐标保留原 bits，得到 canonical `6c9bc3bd…`，恰好 257 个改值。八份原 `CHILD_PARAMETER_IDENTITY.json` 的 70 张量 dtype、shape、字节数与 C-order SHA 全部与这个重建 child 相等。八份 delta 相同且父参数/确定性操作相同，无需重复八次同样的重建。这里没有声称曾保存八份完整 child NPZ，也没有新增 candidate。

## 可复核材料

- `review_interleaved.py`：独立读取与 Decimal80 算术；不调用 producer、模型或训练。
- `interleaved_metadata_v2/INTERLEAVED_INDEPENDENT_REVIEW.json`：完整八组原微秒计数、四组 A/B 和 A−B、几何比、原件摘要和范围字段。
- `review_collected_raw.py` 与 `raw_custody_v1/RAW_CUSTODY_AND_CHILD_INDEPENDENT_REVIEW.json`：补齐的全包/八份 raw delta/完整源和输入，以及一次确定性已知 child 重建。
- `interleaved_metadata_v1/PRECHECK_FAILURE.json`：保留初版读者错误假设全部 558 份源均在本地的预检失败；修正为 558 项 metadata 与 549 份实际原字节分别计数，没有改动任何科学结果或重跑科学。

本次复核新增程序 replay、模型 forward、测试读取均为 **0**。
