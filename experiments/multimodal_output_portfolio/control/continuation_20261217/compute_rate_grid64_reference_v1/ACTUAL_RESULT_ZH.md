# Positive grid64：实际原件完整收件与 HIA 对照数据

## 结论与固定身份

原成功作业 1a28c2292e6-774e-7011 的 19 个 manifest 叶文件已完整正常只读收件，逐份原版本、bytes、SHA256 与冻结 manifest 一致；全部原字 Git 创建并读回相同。叶文件合计 224578 B，加既有原 report/manifest 共 21 件、231174 B。
原任务目录为 /home/qian-qi/HeptaRuntimeTasks/ndu-compute-rate-grid64-20261218-v1。收件没有重新启动作业、运行科学源、重放 RNG 或重新枚举 oracle。
原 source 为 8e77dc638c587c9398879c599ec8af1e4d21a80b（16989 B，SHA256 c16254910ceb0a7d1ed7ae9de7cdca8016343165fe2ea709e5e576e6fbc40256）；原 report 833300fb28225b1d5bd07ccb8acb6f65a4a5bd86，manifest 65da485490c6b40a6a3013cb26b35091a55f44ef。

## 真实结果与已收内容

原 report 记录 16 个成功 case、12 个指定 DomainError、766480 个完整 oracle 枚举点、6575 个 worker 内检查。16 个 case JSONL 每份恰为 candidate→oracle→verified 三条；candidate 合计保存 1024 条逐步 frontier/选择/count/gap 轨迹。
roots.json 保留 p24 与 p96 各 65 个原根区间记录；原 reference 报告 root24_iterations=1820。该计数是原 worker 的 65×28，不能改称 HIA 优化候选的实际 VM/native 指令数。
原件中的 8 个随机种子为 61001..61008，报告 64 次 stdlib MT19937 调用；cases.json 保存已抽出的实际输入。收件只读这些输入，不再取随机数，也不作条件 IID 结论。
每份 oracle 原记录保留 47905、argmax 端点、候选与最大值端点、编码约定和 enumeration_sha256。原件没有逐点存下全部 47905 个取值，因此本次不能从摘要独立再造完整枚举流或复算其流哈希。

## 收件与结构复核

完整收件索引：716ee4dd5ff93ecceb7d475a39a4bcde094744ca（15829 B，SHA256 ec1ab6dadffa99b62355c37ea5ccd14719c1b7c8968e2e90cc2a9fd3d89f8983），列出全部 19 原件、原版本、原 H 完整回复及失败读取历史的 Git 身份。
初期 SSH255／deadline 读失败与稍后的五份单读失败均保留，未改写成科学计算失败。ROOT 停止并发同主机读取后，正常 read_multiple_files 的两批 6 份／5 份补齐缺件；每份仍用返回的精确 version 与 manifest 对比，再以完整原字符串独立核 SHA/Git。科学 JSON 没有解析后重序列化。
该工具明确 atomic_snapshot=false；因此本报告只证明各份原版本与完整内容匹配，不声称跨文件原子快照或 readonly lease。report/manifest 是 ROOT 此前已保存的原件；本次没有重新下载或改动它们。
已收原字的独立结构复核共 5538 项通过，完整记录 84a28f6c61a7f75824e30ff0324a9829fa85ac4a（509312 B，SHA256 1b934120896186ce4f910a384c54de1f84ed8b62528ca3f4f8ba8b71ffd36b9b）。该数与 worker 原 6575 项严格区分。
复核范围包括全部叶身份，case 名称/原输入/汇总一致，64 步计数衔接，保存 frontier 的大小关系、最大下界及最小索引并列选择、排除 winner 的已保存 gap 累计，最终 counts/gap/packed，一份 oracle 的已保存端点算术与舍入余量，以及 12 原拒绝标签和 65 根记录的结构。
没有重新计算 frontier 数值、平方根、全网格目标值、PRNG 序列或候选算法。p96 摘要仅作已保存数值关系复核，不冒领重新独立执行完整 oracle。
自写收件检查曾误加 2^35 frontier 幅值门，合法 boundary 记录超过它；现按原 source 的 signed-i64 合同纠正检查器范围。此审阅器假设修正已记入验证原文；原科学结果及源字节未改、未重跑。

## HIA 所需的实际对照

完整对照 JSON：3f0f76b3f1e6fe30d7e261a1e98082d2e7e5790d（15548 B，SHA256 acf02872cc49fa17e156f0090dc590cbc2169160ace1ccce9e73e67d4f33a5c5）。该件从每份实际 case 原记录读取 counts/gap/packed，并只做输入位打包及逆向校验，取代先前尚缺叶文件的 provisional 6f08ee423fe924d748aa584084ee7271428a96d8。
HIA 候选 5f3fe06a88d29264c11713444b4dbdb9fdefe043 与静审 peer 21a93ca58387eeb7b9dde35e919da8c25fb86f8d 均只是准备证据；下表是 future comparison target，不是 HIA 实际输出。

| Case | h_encoded | d_encoded | 实际 counts | 实际 gap_int | 实际 packed |
|---|---:|---:|---|---:|---:|
| linear_first | 69767369065488 | 0 | 64,0,0,0 | 0 | 64 |
| negative_budget | 69836138869757 | 0 | 0,64,0,0 | 0 | 8192 |
| all_ties | 70385928242176 | 0 | 64,0,0,0 | 0 | 64 |
| symmetric | 70385928242176 | 8594130945 | 16,16,16,16 | 576 | 154652641296 |
| weighted | 70385928242176 | 34372325377 | 2,9,19,34 | 0 | 71615618 |
| mixed | 70454647714818 | 8606715907 | 42,3,17,2 | 0 | 4473258 |
| boundary | 34359740416 | 8798240506880 | 50,0,12,2 | 0 | 4390962 |
| one_sqrt | 70523417543685 | 8589934592 | 62,0,0,2 | 0 | 4194366 |
| seed_61001 | 70042448311295 | 42974844933 | 3,3,56,2 | 0 | 5112195 |
| seed_61002 | 70179803350020 | 42949679108 | 58,1,0,5 | 0 | 10485946 |
| seed_61003 | 70385844368381 | 17184079877 | 4,59,0,1 | 0 | 2104708 |
| seed_61004 | 69836071769081 | 25786580992 | 0,57,5,2 | 0 | 4283520 |
| seed_61005 | 70248522855427 | 8606722054 | 32,23,9,0 | 0 | 150432 |
| seed_61006 | 70179887240185 | 8610916358 | 2,3,59,0 | 0 | 967042 |
| seed_61007 | 70798194795528 | 68723685378 | 5,26,0,33 | 0 | 69209349 |
| seed_61008 | 70179786597377 | 17213437954 | 2,32,29,1 | 0 | 2576386 |

## 成本与当前结论边界

原 report 的 worker 观测为 wall=2.8850064519792795 s、CPU=2.577199 s、maxrss=19968000 B，范围明确止于 pre-final-report snapshot；H 的完整终态和端到端资源回执仍属于原 normal job。收件不把这些值扩展为整体研究或所有历史重试费用。
原 report 还保留 gap=2^20 的 packing 边界 word 281474976710720；这是一项原 reference 边界检查，不能据此增报第 17 个 HIA 已运行 case。
当前可更新为：positive grid64 参考已实际成功且完整原件闭合。HIA validation/workload 等原读取仍存在 observation-unavailable 记录 8c7bdebbf8daba2de874d3e0c42be8e266e25648；没有新建 context/candidate、emit、verify 或 evaluate。
当前 native lowering_refinement 仅有 unsigned scalar acyclic shared 范围，不能把本含 loop/signed 的候选称作已获得 native refinement。上述 Python 参考结果也不建立自然多模态训练、全局表示充分性或端到端 NDU 完成。
本报告、完整验证和对照 JSON 均 Git 原字回读相同；没有 H mutation、AST、候选执行或 tree/commit/ref 修改。
