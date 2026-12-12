# 固定 epoch：单 episode 执行与精确矩合并研究

**截至 2026-12-10 08:20:23 UTC 的原请求状态：V3 未取得调度器运行结果，分配未确认。** 旧 V1 Gram 严格验证失败、V2 参数差超过门槛的记录都保留。旧 V2 误差分解和门不相容性是已完成的独立算术验证，见 HISTORICAL_RESULTS.zh-CN.md；没有用旧行冒充 V3 的新前向。

- INPUTS.tar.xz 为 22 个完整输入成员，内含原 V2 代码、真实原 fixture、位串、两份新 Python 源和协议。INPUT_RECEIPT.json 钉住原计划与包装代码；两次新路由分别保留其冻结身份，未改载荷。INPUT_MANIFEST.json 排除自己。PROTOCOL.json 是运行前门；MOMENT_INVARIANCE.zh-CN.md 给出假设、证明和单次舍入校验器。
- 三个路由身份先后冻结；前两次 plan 返回 NO_READY_ACCOUNT，inspect 都是 REQUEST_NOT_FOUND，均未执行。唯一获准 PLANNED 的 hepta-hcsn-epoch-dyadic-4379-v3c 在受管 Colab CPU 空闲槽上发起一次 execute；原入口分配阶段返回 BOOTSTRAP_OPERATION_FAILED，后续两次对原请求的 inspect 都是 PROVISIONING_REQUEST_NOT_FOUND，分配效果仍为 unknown，未出现 submit_local、run、输出或释放凭证。不能把未知成本记成零，不能重放未知效果，未绑定其他运行实例。
- PROVIDER_EVIDENCE_PENDING.tar.xz 包含原始进程回执、完整包装源码、部分状态回读失败和所依赖的调度器只读源摘录。PROVIDER_EVIDENCE_INDEX.json 逐件索引。辅助只读源码探针的原始进程状态无法确认，后由同版本源文件直接读出控制条件。continuation_hook、retire_colab_contract、cleanup_contract 和 ownership_status 的原始行摘录显示：有未确认效果时不能推进执行，不能仅由未找到分配记录推定已回收。后续状态只能通过同一托管请求核对。
- 未取得实际输出前，PROTOCOL 的成本、检查项和结果字段均为**计划**。无新 V3 权重、无旧 consumer 的兼容结论、无跨主机实验证据、无用户样本、无生产权限。只读整数核 audit_moment_bits.py 留待实际 V3 数据，不记已执行。
- 历史独立计算只读 INPUTS.tar.xz 中 historical_v2，运行 attribute_parameters.py 的单参数模式；gate_separation.py 的参数为 ../ordered_rankone_analysis。结果、源散列和时间收据在 v2_attribution/。若将来有真正 V3 结果，应另立新增对照，不能把已算 V2 重算成新增证据。
