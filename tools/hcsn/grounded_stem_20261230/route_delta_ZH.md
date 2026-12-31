# HCSN 主线增量与独立分支证据边界

主线截点为 190ee3510770dfcc8a4cbb990c3b9193215584cc。独立分支取 ace061450a4be6d94744ac575d7c37f6e6ee9516 下本研究目录 route_ 前缀文件。两个快照分别固定，不推断已经合并。此后新进展需另行记账。

## 实际覆盖

[路径清单](route_delta.tsv) 保存主线区间内 459 个去重路径和独立分支 36 项。前 451 个主线路径复取自 cbdbc132。经 GitHub 确认至 190ee351 的唯一增量是八项新增，另在该提交逐项读取它们。分支按上述截点读取。每项均通过 GitHub 读取原始字节，取得 Git blob 标识、实际字节数及 SHA256。主线共 8,734,915 字节，分支 448,591 字节。所有路径均按区间终点版记录。中间版本的变动标志单独保留。检查对象身份不意味着已逐行评审全部源码。

| 主线区间 | 新提交 | 返回路径 | 新增 | 修改 |
|---|---:|---:|---:|---:|
| 36dfe373 → 159b88bd | 58 | 295 | 292 | 3 |
| 159b88bd → 63013c41 | 10 | 37 | 34 | 3 |
| 63013c41 → 190ee351 | 34 | 131 | 127 | 4 |

三个区间共 102 个提交，均在单次比较的 300 路径限制内。459 个路径中包含 tools/hcsn 的 127 个、参数场 4 个、HCSN 审计 10 个、并行 NDU 318 个。没有把 NDU 路径计成 HCSN 算法进展。

从主线 [完整路径清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbdbc13299e9ab9cddeb27dd20c050bd0c46d012/research/hcsn_free_boundary_audit_20261230/TRACKED_BLOBS_63013c.tsv.gz) 恢复 63013c41 的 36,066 个 blob，tools/hcsn 下 1,959 个、120 个子目录。前两个区间有 328 个路径在第三段保持不变，逐项复取的 Git 标识和字节数与原清单完全一致。应用第三段全部新增与修改后，目标清单为 36,193 个 blob、786,925,321 字节，其中 tools/hcsn 下 2,015 个、122 个子目录。数量是清单增量重建，未将全部约 787 MB 的历史内容重新下载。

[快照信息](route_delta.json) 中 normalized_sha256 采用按路径精确排序的 UTF-8 行，格式为 Git blob、十进制大小、路径，制表符分隔并各以 LF 结束。原清单保留上游顺序。重建摘要不会替代 Git 树对象。

## 主线解决的范围

以下依据主线 [R2 汇总](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbdbc13299e9ab9cddeb27dd20c050bd0c46d012/research/hcsn_free_boundary_audit_20261230/R2_RESEARCH_ZH.md)、[状态账本](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cbdbc13299e9ab9cddeb27dd20c050bd0c46d012/research/hcsn_free_boundary_audit_20261230/R2_BLOCKER_LEDGER.json) 和增量内相应源码与证据。下表主线数字来自其记录。只将有独立重放的条目列作交叉验证。

| 实现 | 已有证据 | 仍缺的条件 |
|---|---|---|
| first_passage_reset、first_passage_refractory | 已有固定系数下的首达、reset 和正不应期有限和，后者独立算术复核 105 项及 98 个高精度分量 | 同步耦合、输入改变、跨窗流式反馈下需要携带距离分布和剩余不应期。有限窗初态合同不能代替持续流 |
| free_boundary_renewal_network | 较早账本标 execution_pending，随后 [190ee351 的单次资格](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/190ee3510770dfcc8a4cbb990c3b9193215584cc/tools/hcsn/free_boundary_renewal_network_20261230_r2/QUALIFICATION_ZH.md) 已通过 14/14。编辑命中目标，其余 19 个 F64 参数和下层输出不变 | 额外四输入的平均损失由 0.02328225 升至 0.02372037，缺少非目标任务改善或受控不退化的证明 |
| feature_fast_inverse 和参数场 | 七个规范坐标、指定观察族及小盒中有局部识别和固定目标反演，快速候选有严格终点核查 | 需要扩大可识别域、给出噪声传播、处理等价参数与不可达目标。联合 QP 的满行秩假设不适用于 354×48 的任务 |
| phase_orbit、phase_response_edit、phase_adjoint | 自主周期含初态和周期的导数，局部响应编辑有保护对照，有限窗伴随有数值比对 | 局部误差和保护结论受模型及窗口限制，需外部长期漂移、冲突合并和回滚验证 |
| hia_gaussian_fixed | 专用 CDF 与密度有原生资格，内部实现相对旧 HIA 提速 | 主线报告公开调用仍慢于宿主对照约 4.34 与 3.30 倍。完整网络、反向路径、设备与 ABI 可移植性未闭合 |
| task_margin_edit | 24 列、只加一个 m 的 25 列都可实现边际但预算 4 严格不可行。新入口拒绝复数预算。主线 48 列全后验仍为 preparing | 不可行结论限定于旧坐标和指定纠错对。新表示要另验算成本，旧留出已被观察 |

## 独立分支实际贡献

* [route_belief](route_belief_ZH.md) 重新解 42 个设计。独立单纯形与主线 HiGHS 在线性 m 的两组 50 个 F32 数值分别一致，稀疏缺项重建的正负零与原字节仍有差异。类别内的新增交互 u0·m²、u1·m² 各自能使 HCSN 和 EWMA 同时通过预算及边际，不能归因为 HCSN 独有。
* [route_count](route_count_ZH.md) 针对固定整数信念字典，压缩出四个共享附加项。43 份对偶覆盖至多三列的 697 个子集。适用条件是同一计数映射、候选集合和 354 行约束。
* [route_order](route_order_ZH.md) 和 [route_stream](route_stream_ZH.md) 保留短序列迁移失败。末项在先前四条完整流严格胜过其余无标签候选。7 步代理的稳态进步没有自动转为全流胜过末项。
* [route_experts](route_experts_ZH.md) 将静态与末次切换的似然判别精确化为计数、末项和单一跨题 d。16640 输入乘七状态同判。在不同的四条冻结流上分别胜过其余 16 个候选。未覆盖任意制度或更换任务后的正迁移。
* [route_dates](route_dates_ZH.md) 选用外部日期分布并合成格式切换。独立自由切换的冲突无法靠历史唯一判别。年份缓存的跨来源优势在掩蔽年份后消退。这是手工规范化器的适用性界限。

本分支的试验没有替换主线冻结探针。主线的复核与本分支独立结果不能重复记作不同任务。干细胞验收还需同一可加载参数和状态版本下的任务绑定、跨任务留出、连续写入后的局部性与逆操作、实际消费者读回、匹配成本的 Transformer 基线及真实多模态和设备闭环。theta、参数场的理论联系和已完成的低维识别不提供通用权重内容。

## 重放

[校验程序](route_delta.py) 不联网。只提供本目录文件可核查路径格式和分段计数。提供主线原清单后可重建两个完整清单摘要。若具备含两个固定提交的完整 Git 对象库，第三条命令还会重做差异、读取全部增量文件字节并验证目标 ls-tree。两个可选模式分别标记执行状态。

```sh
python -B route_delta.py
python -B route_delta.py --manifest /path/to/TRACKED_BLOBS_63013c.tsv.gz
python -B route_delta.py --git /path/to/checkout
```
