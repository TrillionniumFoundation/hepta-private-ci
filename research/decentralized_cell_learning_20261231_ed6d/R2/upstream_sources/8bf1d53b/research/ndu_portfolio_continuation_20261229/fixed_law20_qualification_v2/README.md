# FixedLaw20 V2：固定小标签任务的有限资格

固定 20 个候选调用和后续 25 个独立参考调用已完成。ROOT 已独立核验完整 ZIP、全部原件身份、源与环境前后绑定、结果和退出证据；见 [最终实际接受](reviews/ROOT_COMPLETED_ACTUAL_REVIEW.json)。本目录原件来自唯一 request ndu-fixedlaw20-local-ca8ebade3ce1-v1，没有科学重试。

## 真实结果与保留边界

候选入口为 17 次 optimize 和 3 次 evaluate_at，共 10 个正常返回、10 个预期拒绝。候选原件先形成 84 项封存，再加载独立 Decimal 参考。实际参考为 20 次 point 和 5 次 analytic，共 25 次；包括 27 次参考根、7560 次参考 h 计算和 22 次 mathematical backup。

| 正例 | 原始状态 | 完成点数 |
| --- | --- | ---: |
| P01_interior | GAP_REACHED | 1 |
| P02_boundary | EVALUATION_LIMIT | 8 |
| P03_degenerate_tie | GAP_REACHED | 1 |
| P04_paid_support | GAP_REACHED | 3 |
| P05_unvisited_upper | EVALUATION_LIMIT | 1 |
| P06_no_evaluation | EVALUATION_LIMIT | 0 |
| P07_shared_zero_history | EVALUATION_LIMIT | 2 |
| P08_reservation_stop | RESERVATION_LIMIT | 0 |
| P09_context_and_risk | EVALUATION_LIMIT | 3 |
| P10_boundary_point | ONE_PAID_FACE 点资格 | 1 |

所有原始区间、拒绝原因和预算停止均保留。every_search_gap_closed=false；没有把没有评估的情形补成有下界，也没有把预留预算停止写成收敛。作用域仅为完整声明的有限付费目录或指定付费面。参考的 outward_roundoff_proof=false；自然校准误差和实际在线规划费用为 null。模型、训练、native 和有限差分调用均为 0。

候选原账本分别记录 attempted_units=4650145、reserved_units=4450145 和 metered_entries=24890。它们是不同记账字段，不能替代真实端到端物理费用。

## 执行与完整交付

权威工具终态 chunk 2d542c 为 exit 0；科学 child exit 0，监督器报告完整进程树清理及 quiescence。科学监督时间为 4.826728688 秒，原 TERMINAL elapsed 为 5.15034444 秒。SOURCE_BEFORE 与 SOURCE_AFTER 逐字相同。

实际目录有 182 个文件、660960 字节，其中科学输出 167 个文件、566203 字节。完整 ZIP 有 261 个成员、1434233 字节未压缩内容，包含 75 个静态源/授权文件以及 actual、host 和捕获元数据。ZIP 为 486724 字节，SHA256 为 98e2a7202b312e309aaefbd38c694c86b73db0cdff9dd130595be2d0afb6129f。

ZIP 和原始归档回执在同一次冻结编排调用内保存到 Library，然后才返回模型。Git 的 originals/ 保存全部 261 个 UTF-8 原始成员，未重序列化原 JSON；delivery/ 保存同调用 carrier 和独立归档回执。完整持久位置列于 [交付索引](delivery/LIBRARY_INDEX_V1.json)。

## 资源与历史

实际仅承诺 CPU 0、每进程 hard/soft AS 512 MiB 及已记录的文件大小、时间、文件数和总字节门。aggregate_owned_cgroup_memory_verified=false；没有聚合进程树内存强制上限的证明。宿主输出上限按流关闭后的实际字节验收，Library 转移属于科学进程终止后的数据工作。

冻结 SOURCE_ONLY、DENY_ALL、pending 和历史失败文字均按原字节保留。新实际接受记录描述本次有限资格；它不证明自然任务校准、全神经网络全局最优或所有搜索差距闭合。
