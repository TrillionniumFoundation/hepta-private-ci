# 唯一资格入口补充

此文件补全既有 PROTOCOL_ZH.md 的执行记录与最终准入规则；不改目标、原小域、18+2 个新 solve 的上限或 F64/F32 误差门。科学仍未执行。

qualify.py 在资源握手和全输入/源码摘要确认后才导入 editor.py。输入为原 FIELD 与固定旧有限域原件；不读取更大后续域，不重新执行 R11 或 finite_inverse。原核心源码通过固定路径/SHA 复用，独立 EditBudget 不修改其全局 LIMITS。

资格固定以下 14 项：

1. 源、资源、固定输入的事前准入。
2. 唯一目标严格在原小域内。
3. 10 个算术/输入控制均通过且自定义 Real 未转换，0 oracle。
4. 有界二分残差通过，实际候选仍在域内。
5. 末尾两个点是两种实际存储 c 的独立新 solve/query。
6. F64 的两个联合目标误差门。
7. F32 的两个联合目标误差门。
8. 两份提案与合格副本的实际字节及完成前缀。
9. 写入尝试和 fsync/读回完成分开计数。
10. runtime_adopted=false。
11. 精确成本恒等式，而非仅检查最大值。
12. 前后源身份相等。
13. 输入原件身份不变。
14. 科学阶段及最终检查总时长 ≤180 s。

若实际二分点数为 b，成功结果必须满足 1≤b≤18、solve=query=b+2、step=157(b+2)、recurrence_products=2904 step、residual_products=4950 step、coefficient_rounds=128 step、field_transform_terms=36267、observables=2。文件尝试/验证完成均为4，控制为10。失败时保留实际前缀与错误，不把最大预算写成实际成本。资格检查直接写入已挂载外层检查表；异常时已完成/失败布尔仍保留，未运行门不冒充通过。

每个核心步的完整系数/残差和操作数保存到 STEP_EVENTS.jsonl.gz；每个编辑点与写入操作在调用前记录。LAST_PROGRESS 保留最近已持久事件，硬杀时未写入内存不得被宣称为已归档。editor 的嵌套目录保留原 EDIT_RESULTS 和所有参数字节；外层 RESULTS 是本请求最终准入。

内层函数可能先完成，后续源检查、日志关闭或资源门仍可能失败。故下游必须同时要求外层 RESULTS.accepted 和所属 wrapper 的 science_accepted；内部 eligibility 或 QUALIFIED 文件名不能单独授权使用。外层失败时 whole_request_file_admission 对全部字段为 false。任何情形都不部署运行网络。

本次 AST 仅检查语法。冻结 e1fbc 源的 H AST 请求曾为 UNKNOWN，沿原身份恢复；修订 fdabb 源的独立本地 AST 已通过，0 import、0科学。两者不得混作同一次执行。
