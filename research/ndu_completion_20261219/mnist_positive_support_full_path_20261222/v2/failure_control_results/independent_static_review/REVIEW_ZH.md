# Full-path V2 独立增量静态审阅

## 结论与身份

**静态范围 PASS：未发现 V2 新增的确定实现错误。** V1 已报告的“新 q+ 失败阻止本批独立 P*”缺口已按源码顺序修复；成本快照已正确改名并解释为 seal 阶段内部快照。此结论不代表故障注入或 30,000 输入评分已执行通过。

候选根：/workspace/scratch/282018167c22/mnist_positive_support_full_path_candidate_v2_282018167c22。
科学 freeze：4054 B，SHA256 7fab29d633e87daa5a8c9a9dab8a90a84a4d83366b36a9c9ffd014b8aa89bfe1。
候选清单：3140 B，SHA256 9dafc0edaef3192b4ecf1d69bb33660bf596b911cd7511e9ec826ab8510bc87f。
V1_TO_V2.patch：61577 B，SHA256 85818f83c5ff01b98e87f0b6ff4aca289ed56e0ff940745d4d9f7e831d695187。

本轮完整读了改后的 path_law.py、path_score.py、profile_tables.py、run_saved_paths.py、协议、INPUT_BINDINGS、请求与完成字段；另完整读了 128 行 check_qplus_failure.py、其协议及 freeze。path_gate 和四 references 与已读 V1 全字节一致。此前数学三核和外层审阅独立保留，不覆盖历史报告。实际纯字节/AST/JSON 核对 chunk 54f416、exit 0：10 AST，PLAN 从 AST literal 取出后与 freeze/request 相同；候选导入、NPZ 解码、编译、评分、模型、测试执行均为 0。

## 失败隔离与保存顺序

1. pstar_input 只从原 binary64 向量作 Fraction 独立归一，缓存限本 input；不调用 q+ compiler。pstar_reconstruct 独立形成两臂全部 320 叶及原有条件总质量/布局检查。新增拆分不改变 TI 按 j、IT 按 i、五路线补分母的原语义。
2. 每批先完成所有 P* 输入与两臂指标，再经原 save_arrays 写出、fsync、读取身份的 PSTAR 文件，最后才尝试该批 q+。因此首次 q+ 编译/资格失败不再吞掉本批已经完成的 P* 分数。
3. q+ 首错由 ledger.qplus_failure 锁存；之后该批停止，后续所有批不再调用 q+。每批 P* 仍按原固定输入/顺序继续，受到同一绝对截止和容量门约束。外层最终退出仍为 1，不把 P* 完整称为整体成功。
4. checkpoint 在 q+ 可选异常捕获范围之外；OSError、MemoryError 显式重新抛出，BaseException 取消由根失败路径处理。输入、解码、P* 归一、日志/I/O、截止等根错误不会伪装为可继续的 q+ 失败。
5. observer 在每个 q+ 节点完成后即保存 counts/cache 信息。-1 只指未完成槽；compiled_input 表示该 input 的完整 counts，不代表其路径评分已经通过。qplus_attempted_input、逐行 status、valid、首错节点及原 mask 分开保存。
6. q+ 后续失败不会删除先前完整单行；profile_tables 对全局 qplus_profile_complete 设门，所有 q+ 组/配对均值为 None，即使部分行 valid。P* 全组仍可完整输出；不通过有利交集重新定义统计对象。
7. 根失败时全局 PER_INPUT 只包含已返回批，当前批 PSTAR 可能更完整。协议明确这一证据层次；不把局部耐久文件当作全局完成掩码。所有 partial 仍需实际终态和清单判定。

## 计数、数学与执行合同

成功计划区分 7,830,000 P* 节点访问和 7,830,000 q+ 逻辑请求；分别有 19,200,000 P* 叶与 q+/P* 支持对。两臂两律的 120,000 指标行、60,000 审计行、939+1 次 NPZ 解码与先前口径一致。新增 required_Pstar_work 在 q+ 失败时仍要求完整；q+ 成功才检查全成功账，失败则恰一个首错事件。compile_attempt/return、完整节点及缓存计数没有混用。

P* 与 q+ 的 exact 支配/质量仍和 F64 指标分开；25/Q 依赖续 actor 固定非法零槽，26/Q 为不使用该条件的通用上界。CE 728/5 倍 TV 界仅针对同一固定叶回报表的理想指数矩，不覆盖浮点 exp/log、转换或模型差异。没有将已观察 MNIST 改称 holdout，也不改原 99 搜索 c_accept 或旧 96 条整批缺失。

每批新增 PSTAR 与 BATCH 分别保存，协议把 1878 文件、262,300,000 B 原数组总量及不含压缩/JSON/audit 的范围列清。RESULT 的 cost_at_result_snapshot 明确位于 seal 内、IDENTITIES 及可能 FIRST_FAILURE 之后；最终 stdout 才记录通过 seal 的账。实际 H 服务/传输成本另列。

固定源/计划/原输入/资格来源/运行时入口门未扩大。请求仍需 root 填入真实 publication/readback/ref 与最终 request SHA；模板占位不是执行结果。科学仍为 H 直接拥有的一个进程，1800 秒内部合作截止、1920 秒外部上限、1 GiB、CPU100%、nice10；原件首末核对及实际 H0/完整双 EOF 仍是交付条件。预输出失败与末次写盘失败的权威证据来自实际外层，不能只看早先 RESULT.passed。

## 单次人工故障回归的限定范围

已手工核对 1 场景/15 检查：实际 batch 协调器执行计划为 939 个合成单行批，首批编译回调恰抛一次 ValueError；数学归一、路径、质量和 metrics 都明确 mock。原 save_arrays 将写 939 对文件；后续代码计划回读 1878 个 NPZ。两臂旧 mask、未编译 -1、仅首批尝试、全部 P* 审计及全局 q+ 均值缺失均有检查。被替换函数在 finally 恢复。

这不是原数学核或 MNIST 评分资格，也不覆盖所有错误位置。该测试的外部真实退出、首末身份、完整流及文件清单仍须单独取得。本次审阅没有执行它，不预写通过。

## 原件与后续

本审阅不修改 V1、V2、输入、已完成研究结果或任何执行键。可以按 root 已审发布顺序推进这一个故障回归，再由 root 取得实际结果后推进正式评分；不需要扩大案例、容差或额外模型运行。

