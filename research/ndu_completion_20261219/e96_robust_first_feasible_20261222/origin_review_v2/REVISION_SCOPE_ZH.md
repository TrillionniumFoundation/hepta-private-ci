# Origin v2：清单包装与成员表的最小修订

原 origin_review_v1 保持不动。独审 F1 是确定的源码格式错误：diagnostic_files 保存完整 {schema, files} 包装，而旧 saved/admit 按扁平表索引；原版没有执行，也不能称为实际失败。

本版只改 closed_history.py：member_tables 显式核旧扁平表、诊断完整包装的精确 schema/两键及 files 成员表；__init__ 在首个 saved 之前建立成员表。saved 与 admit 的诊断成员 pin 改用该表。两份实际 MANIFEST 的完整 JSON 等值和原完整字节 SHA 门保持原样；HISTORY_INPUTS 原 69979 B 不改，包装不会被投影后冒充原清单。

SOURCE_BINDINGS 的 effective_origin_files 是完整生效映射：一件新 Python、三件原 Python、原 HISTORY_INPUTS 和两个历史说明。其余源码仅通过原路径/完整 pin 复用。caller/parent 的新 metadata 修订只更新这一显式依赖；所有 caller/parent Python 不因 F1 改动。全闭包组装必须消费本版 effective map，不能混用 v1 的 closed_history。

RNG 文档文字勘误：旧 key 顶层为完整 9 字段，其中 semantic_state 对每个 seed 包含完整 14 字段。原代码从未截断为 14 个 key 字段；三个 RNG 字段及全部旧 key 字节继续保存。此处纠正说明，不修改历史 key 或原冻结文稿。

独审已核 caller 在 History.__new__ 后显式调用 __init__，构造失败时保留 Reads 并通过 history_report 保存部分费用。该路径未执行。新增有限资格中的 diagnostic_manifest_wrapper / forged_manifest_schema 分别检查完整包装保持与错误 schema 拒绝；这两个是预定源码案例，不是已运行资格。

F1 修复不改变十槽历史、十四新槽上限、九门语义、旧五门、CE=None、原预算或 RNG 非干扰条件。仍需完整 caller/parent/资格/装配源审与 Root 的实际授权和结果；本目录 execution_ready=false。0 import、0 AST、0 H、0 模型、0 Git。
