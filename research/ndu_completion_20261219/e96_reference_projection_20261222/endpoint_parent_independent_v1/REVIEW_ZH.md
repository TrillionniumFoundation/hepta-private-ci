# Mixed96 保存父端独立静审

结论：在本次已冻结父端的 8 个 Python、两份完整差分及直接接口范围内，未发现新的确定阻断。这个结论是源码审阅，不是执行通过；最终装配、source/write 有限帽和实际 H 终态仍由 Root 后续绑定。

## 固定来源与复核方式

审阅根为 /home/qian-qi/.cache/ndu-e96-reference-projection-source-282018167c22-v1/endpoint_parent_review_v1。SOURCE_MANIFEST.json 为 1858 B / SHA256 67aa57fef2c6ff5bb59934a75df66cb55268e320e29b9f805df06e28fdb157cb；15 件合计 100423 B。本次完整读取并首末比较 15 件，全文、大小、SHA 全部相同；24 个直接依赖逐件与 SOURCE_BINDINGS 的原 pin 相同，来源表附后。没有导入候选、AST、NPZ 解码、模型、Fraction/LP/秩求解、资格、HIA、Native、Git 或科学执行。
PARENT_DIFF 的四个目标分别从绑定父文件按原 hunk 坐标与旧字节重建，全文等于候选；COLLECTOR_DIFF 也重建相等。四项为 +38/−37、+11/−22、+8/−13、+7/−2；collector 仅 +1/−1 路由。此处只做文本/字节核验。

## 双角色、完整模型与恢复

e96_saved_roles.py::Checker.check 逐字连接已准入 old64/new32 原字和候选字、两个候选 SHA、固定 <f8 的 (64,)/(32,) NPZ 成员以及完整 21 角色身份。两个成员必须恰为 image_refiner_2_bias.npy 与 image_refiner_0_bias.npy，其余 19 角色保持基线。它没有调用旧的单成员 candidate_bytes。
事件序列独立从 10 条 witness、512 行 origin/hit 和 finally 的 baseline 建立；每次按 64→32 两项 attempted/returned/validated 和 phase_before 核对，最后恢复 baseline、非 poisoned。origin 2069 次角色/4138 次参数 copy，hit 1045/2090；768 B×实际角色数的 copy payload 与 Linear MAC 分列。
NPZ 读取复用原 baseline_io.Reads：24 档案、每档最多 8192 B、48 个成员、文件字节 196632 B、成员展开 117360 B。固定 inventory、NPY 版本/header/有限 F64/形状、整档 SHA、读前 extent+1 预约、所有实际返回字节、关闭与未释放预约均保留。report 的 role_calls 仅累计完整核验项；失败项保留 records/IO，不冒充完整实际 copy 总数。

## 96 维斜率、实际五门与负项

e96_saved_reference.py::slope 与 child e96_staged_decision.assess 使用同一 Work/read_record 顺序读取完整 actual_signed_products[0]、actual_directional_products[0]，重新计算 p/4 并核保存 threshold。p>0、32768 位返回门和原 10 秒 cooperative Book 均保留；非时间账本逐字段相等，只排除 elapsed_ns，双方实际耗时分别记录。
e96_saved_rows.py::check_trial 不调用 child assess 作为判定 oracle：它逐项折叠原 512 行 cheap 精确差、integer MAC、完整可用 CE 行、负项及向外区间。Armijo 用 root 增益下端 /2^160 ≥ 完整 96 维 p/4；root joint-moment 汇总与 mean conditional CE 明确分开。
cheap 任一假时，root/CE/Armijo 保持 None，未产生的 CE 行不补算；全部 cheap 真才要求 512 条 CE 及原三门与新增两门的完整一致性。每样本负质量/负收益/MAC 增加/像素恶化等仍完整保存。均值门通过不表述为逐样本非劣，也不把保存区间的算术一致性说成重新执行 exp/log。

## 同次运行 baseline 与成本

原 baseline_saved.py 和 saved_hard_mac_arrays.py 的字节不变：先完整关闭的 origin 才能成为后续 hit，仍核同 seed、同完整模型/语义状态/source freeze/输入、完整 26 物理数组、count words、reward payload、整数路径 MAC 和实际读取账本。candidate 端仍必须有真实完整 forward；hit 不伪造新 dense/role-copy/编译调用。
父端重新消费固定准入文件、原 proof 与 24 个已保存新槽验证，严格连接 CANDIDATE_PLAN、model_bindings 和 child admission。先前 core/admission 审阅范围维持，不把这个父核当成再次构造新槽。
e96_saved_registry.py 从实际 trial/CE 前缀核工作量：两个上游 4608 reverse 合计 9216，本轮 0 reverse；只有实际 CE 的 reward keys 计为 exp calls。两个参数 copy 的次数及 payload 独立于物理路径 MAC、审计全叶 forward 和父端读取开销。
旧 candidate 历史逐字相等比较被明确移除，因为 mixed96 候选不同；同运行 baseline origin 未删除。historical_same_candidate_comparison_applicable=false 与此相符，旧历史 TRACE 缺失没有因此被恢复或关闭。

## 失败收尾、库存与实际终态

e96_backtrack_saved.py::close_checks 先收数组 close 的独立失败，再分别保存 baseline/role/reference 进度；读查主错存在时保留主错，并附 cleanup/save notes；没有主错时最早清理错误仍抛出。三个 report 本身在本冻结实现中只整理已存在字段，不执行模型或新 I/O。
e96_saved_control.py 的 k-major、seed 顺序、第一接受及两候选 SHA 与 child 对接；全部 24 槽须完成有结论的搜索，技术 incomplete 不能落为 all_rejected。本批来源固定 24 个 qualified 槽，成功搜索要求三个完整 origin。
完整 child 集合仍是 10+41×trial+16×CE-trial；两个旧 HISTORY 附件替换为两个 MIXED 附件，父附加文件数仍为 10。原每文件 128 MiB、科学原始流/数组门、最终输出 4 GiB 与实际完整库存未放宽。
collector 唯一变化是路由至 8 行 e96_saved_outputs；原 Owner 的真实 wait、回收/ECHILD、双流关闭、source/runtime/input 首末和最后库存/期限门保留。局部 complete 不替代 actual child 0 与 Root 读取到的外部 H 终态。
Root 已另行发现并交作者修订的“104 输入 6.1 MB 超过旧装配 4 MiB 半帽”属于最终装配来源字节合同；此报告不声称该尚未交付的装配已修复。科学 3000 秒/2 GiB/CPU200/4 GiB 的原预算不因本审阅改动，也不增加新资格层。
