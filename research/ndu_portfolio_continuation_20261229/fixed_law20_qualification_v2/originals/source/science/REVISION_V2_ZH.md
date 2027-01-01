# 固定 20 案资格 V2：保留拒绝之后的完整诊断

状态：SOURCE_ONLY；尚未导入、构造 fixture、调用候选或参考、执行 AST、测试或 provider。V1 全部 50 件原文完整保存于 history_v1/COMPLETE_SOURCE_PACKET_V1.json；原 map 另存，不覆盖旧包。

## 唯一必修 R1

ROOT 全文审阅 V1 后指出：当候选产生预期拒绝，局部 Failure 将它保为 primary；随后 check_work 或 CHECK 写入失败会成为 case_observation secondary。raise_first 正确保留原 primary 与 traceback，但 RETURNED 已先写出，外层原来只有 primary 的 stage 注记，局部 secondary 的 type/message/traceback 没有进入可收取原件。本问题是源码取证缺口，不是已发生的科学失败。

V2 仅修改 q_candidate.py 的末尾异常边界。每次实际观察失败都先保留原 primary；随后以 Failure.attempt 包裹一次 state 快照，写入 candidate_observation_failure={name,ordinal,record,record_unavailable}。record 使用现有 Failure.record，包含完整的有界 primary、secondary、stage、secondary_seen 和 secondary_record_failed。

快照首先写 record=null、record_unavailable=true，然后才生成记录并将其替换为完整 record、record_unavailable=false。若生成失败，原 primary 不被覆盖；已设置的 unavailable 状态保留，快照错误由原 Failure 机制记为 secondary。内存完全不可用等外部故障不承诺仍能生成完整新记录。

## 外层实际接线

现有 q_entry 将 dict(state) 写入 SECONDARY_ERRORS.json 与 FAILURE.json；其中一件写入失败仍通过原首错保留和另一件/最终注记路径报告。正常成功没有新增状态字段，也没有新增输出名。RETURNED 仍是原观察时点的不可变记录，不回写它。

原来 observation 就是 primary 的早期分支也经过同一个快照后 raise_first，因此已有 capture/library/postcall secondary 同样可以进入外层 state。预期拒绝之后的真实 checker/IO 失败不会被当成一次成功拒绝继续执行。

## 有界性与费用

state 只保留导致本次 collect 退出的单个 case 快照，不追加无界列表。固定控制流在失败快照前至多 primary 加 6 个 capture/postcall secondary；若在后续关系核查首次失败则只有该失败与原候选异常。使用保守 8 个 error_record 上界，每个沿用 message 1024 字符、traceback 8192 字符和固定类型名。ensure_ascii 对非 BMP 字符可能输出两个转义，按每字符 12 B 留量，该局部快照保守小于 1 MiB，短固定 case/ordinal 字段包含在内。此处明确细化 V1 容量稿的 6 B 字符简化；不把任意外部错误串的 32 项全部保留断言为必小于 2 MiB。

该字段只在失败路径进入两份现有收尾原件。原单件 writer 2 MiB、FSIZE 4 MiB、总 8 MiB、192 文件硬门不变。若外层本身已有大量错误导致组合记录超过既定帽，保存失败必须如实保留，不能扩大帽或宣称任意外部故障下都能保存全部诊断。正常固定计划原件容量和原工作上界完全不变。

原 20 案、17 optimize+3 evaluate_at、完成点/backup/reference 上界、全部输入/容差/库计数、240/270/300 秒、源码准入、封存后参考、首错与无重试语义均不变。没有新增测试或候选分支。

## V2 控制文件与兼容名称

独立 source root 为 fixed_law_probability_qualification_source_v2。未改 q_admission 的固定文件入口，因此活动 SOURCE_FREEZE_V1.json 继续使用该兼容文件名，但内容 schema/root/status 明确为 V2；它不等于旧 V1 freeze。新 locations/candidate/author readback 用 V2 文件名。原 V1 freeze、candidate、readback 仍逐字封在 history packet 中，不能把原审阅当实际成功。

本修订为作者源变更，等待 ROOT 独立 delta 接受；Runtime 仍须绑定新 freeze 与一次具体 RUN。旧 V1 源和任何先前结果不被替换。
