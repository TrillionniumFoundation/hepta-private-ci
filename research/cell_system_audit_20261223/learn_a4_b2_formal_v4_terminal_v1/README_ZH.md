# V4 原始失败与冻结收集结果

## 判定

原正式实验 `1a2a6aec3fa-d253-18d85` 的权威退出码为 **1**。控制器为 `RETURNED_INCOMPLETE`，原科学报告为 `INCOMPLETE`。原件收集 job `1a2a7eed215-d253-1bdd6` 的退出码为 **0**；这是收集完成，不改变正式实验失败。

固定分母仍是 **7 方法 × 8 种子 = 56 单元、112 次代际关闭**。已保留 44 个单元的三态文件、88 次关闭记录，其中 17 为 FAILED_NO_CANDIDATE、16 为 NO_UPDATE、55 为 REJECT；尚无 ACCEPT。关闭记录不等于科学成功，三态文件也不等于完整含 E 的单元。缺失 12 单元为 last_row 的后四种子及 shuffled_credit 的八种子。七个方法不是七种细胞。

## 原始终止原因

`original_study/ORIGINAL_CONTROLLER_FAILURE.json` 保留原 traceback：`study_driver.selections → unit_envelope.close` 要求原单元状态为 KNOWN_RETURN 且预算为 WITHIN，否则抛出 `unknown or over-budget original unit cannot be replaced`。

last_row、种子 20261223104 的已观测 unit gross 为 **1,200,842,431,640 ns**，超过冻结的 **1,200,000,000,000 ns**，还未加分摊共享成本。原分配规则仍是 `56 × unit_gross_ns + all_shared_science_ns ≤ 56 × 1200000000000`。phase 报告同一单元 active 为 1,200,113,692,863 ns；两者作用域不同，不相加。终止不是外层 h 超时或用户取消。

9 个 FAILED phase 中，八个属于 box_lsq 的八个种子各自 g1/step000 optimizer；另一个为 last_row a5.s3 的 g2/step037。原 cost report 保留它们，不把八次 BVLS 工程失败算作有效强基线的负结果。逐阶段实际错误仍需独立定位；本提交不依据聚合统计猜测其原因。

## E 和调用记录

没有 E_RELEASE / E_RELEASE_EVENT 文件，没有 E 事件或 E 槽原件。冻结收集器在读取与归档任何 E 原件前检查原始释放次序；本次没有释放。收集不读取外部 E 数据集、不补 E、不重新打分、不替换候选、不重新派发模型。

已保留的 8,052 个 phase BEGIN/COST 对中，8,043 为 COMPLETE、9 为 FAILED。该作用域内精确 Reader 调用为 **76,161**，实际 native RETURN 为 **42,045**；原 Reader BEGIN/RESULT 和 native BEGIN/RETURN 文件数分别吻合。native 预留数 44,102 不等于实际调用数。以上是原始保留 phase 的计数，不声称 56 单元完整执行；收集器新增 Reader/native/model/qualification 调用为 **0**。

## 完整原件保存与发布边界

已在 ROG 保存并逐成员回读校验完整归档：

- 路径：`/home/qian-qi/hepta-cell-fcf2-b2-v4-terminal-delivery-20261223-v2/RAW_ORIGINALS.tar.gz`。
- 大小：**845,613,332 B**；SHA256：`2835c573206bd158fb98d9fb643dcef75af5d8840d36ddcfea2b42eda53ab4e7`。
- 原始常规文件 **880,316** 个、**3,847,646,654 B**；完整前沿含文件/目录/socket 元数据 **938,590** 项。
- archive 成员 **880,331** 个，即原文件和 15 个生成控制/索引条目；全部成员哈希一致，未解包另建副本。
- 原前沿 JSONL **273,960,676 B**，SHA256 `d9c3150a8f9c9628c51346fc9fdd985e268e82624cca9cd6b030d1de2828a9ee`。归档后与回读后均一致。
- 原文件索引 JSONL **159,441,315 B**，SHA256 `891ebe791f6f331a7666a3fe06c0ea24496ab6d6e7b3013ce13fad3c13fffe99`。SQLite 是可由原前沿重建的工程缓存，不是原科学证据。

本 Git 目录发布冻结收集源码、完整小型收集报告、原控制器失败/终态、完整 SCIENTIFIC_RESULT 和运行时控制原件。**845 MB 完整 archive、273 MB 前沿和 159 MB 成员索引目前保存在上述 ROG 路径，未声称已上传本 Git 目录或 Library。**没有删除原件腾挪空间。

## 成本口径

连续、无重叠的已观测科学区间合计 **19,778,064,685,445 ns**（约 5 小时 29 分 38.065 秒），其中共享科学区间 **8,064,722,880 ns**，各单元按固定分母 56 分摊。原始报告中 `exact_complete_scientific_ns` 字段指已保留连续区间可精确相加；它**不证明完整 56 单元或最终终态写入已覆盖**。本次最后 receipt 写入成本仍未观测，历史全链成本仍为 null。

已观测整个原 cgroup CPU 前缀 **17,012,540,028,000 ns**；原 h 启动到终态实时时间跨度 **19,799,786 ms**。metadata 的已测 **15,226,494,817 ns** 与科学时间口径分开；嵌套 phase/A2/native 时间不重复加到 gross。物理写入字节未知，3.85 GB 保留体积不是累计物理写入。

收集 h 启动至终态跨度 **529,170 ms**，是事后工程成本，不加成科学方法优势。归档后实际剩余磁盘 189,432,053,760 B；空间预算检查通过，未调整科学预算。

## 下一步与结论限制

继续诊断八个 BVLS optimizer 原错误和 last_row 的时间分布，在独立源码候选中修复确定的工程问题；所有新研究需要新的前沿、输入和事前预算。本次失败记录完整保留。

本提交不建立 E 改善、连续两代改进、局部学习优于 reverse mode、有效七方法排序或 RSI。是否形成以细胞为基本单位的系统，仍须分别通过实际 owner/consumer 闭环、信用与真实同集合损失、独立任务收益和改进器自身改进这几层验证。
