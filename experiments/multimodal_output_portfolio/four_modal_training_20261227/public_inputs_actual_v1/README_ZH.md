# 四模态公开输入的实际恢复

固定开发行 original ordinal 2/3（P18_08/P31_06）的 8 份观察原件和 8 份既存 F32 raw/unit pair 已经恢复到元数据计划指定的 ROG 路径。总量 144,846 B。根 `review_transfer.py` 在所有完整工具原件上通过 243 项检查，源与目的原字逐一相同。没有重新编码、选择新行、修改旧失败或访问保留参与者。

只有一个建立专有目录的正常作业：`1a2b6a03dc7-d253-3bf27`，退出 0，完整持久 stdout/stderr 为 149/0 B；无科学或数值工作。16 次写入均用 create-only 的 `expected_version=absent`。源端先以 file_info 的版本固定完整读取；目的端独立 file_info 后以保存版本完整读回。

首次目的 32 路并发只读核验有 7 个 SSH session open refused 错误。错误原件保留；仅这 7 个相同只读请求降为两路一批重读后通过。没有重复科学执行、重写目标或修改运行时连接配置。`OPERATOR_REQUEST_BINDING.json` 是从本次精确计划和完整工具返回重建的实际请求绑定，写入 payload 以无损字段引用避免复制；它明确标注为执行后构建。

本包的私有 descriptor/target 读取为零，encoder/model 调用为零，科学 START 为零。ObservedPacket 的实际 identity 仍须由冻结原 `admit_packet` 在阶段 A 内产生。这个恢复包不代表训练已经执行；初始 192 个 payload 封口并独立 typed 读回后，才允许下一阶段单次受控释放 2 份 descriptor 和 8 份 target。
