# F7 revision 2：实际表示器失败

原资格作业 `1a2a973f058-d253-1f6b0` 实际退出 1，完整、持久、终态确认及双 EOF 283/0，无超时或取消。

首错为 `f7 DAG unsupported operator:if`，发生在第一个 f6 Core 公式的 DAG inventory 阶段。固定 Z3 的 ITE 声明内部名字为 `if`，SMT-LIB 语法使用 `ite`；该表示器未覆盖此映射。

实际只通过完整机身绑定；后续证明未完成。0 parser、0 Solver.check、0 query 文件，14 个后续案例未运行。记录的 unknown 是未完成报告状态，不能称为求解器返回 unknown。

三件原始 JSON 共 14,002 B，已全文读取、逐件 SHA 与原清单核同，直接保存于本目录。原来源、编译器、输入和保留叶子证据首末相同，cleanup 为空。独立保存了原 stdout 和 Root 实际 H 终态。

后继仅修正经固定 Z3 枚举确认的算子语法映射，保留逐断言结构相等、全部义务和原预算。原 v1/v2 源和失败均保持；F8 尚不能消费此失败为完整前件。
