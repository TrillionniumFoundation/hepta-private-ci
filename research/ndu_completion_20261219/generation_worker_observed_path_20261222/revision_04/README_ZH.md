# Worker v4 不可变源交付

本包保持 v3 和三次真实失败。唯一 Rust 改动是 Root 已发表的 positive owner fixture +5/−1；
worker_checks、八条命令/十七项、两 memory 源、四 borrow 源、observed-path wrapper/测试及原 owner 均逐字不改。
新 Python 只接独立 v4 路径、固定 v3 失败身份/前后读、第三 retained root/unit 和第五根磁盘计量。
时间600/540/580秒、4GiB/CPU200、磁盘旧2/新6/总8GiB、8GiB读与8MiB metadata各原帽不增。

完整物化表是45 payload+SOURCE_FREEZE，共46件 1616956 B；
Root可复用原 v3正常路径34件，修正owner_tests另直接复用101d10a正常生产路径，其余10件为本后继。
新入口固定/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v4/source_v1/run_stage.py，只有build，不含下载或重跑proc6/finish5/copy3。
Root填 BUILD_AUTH.template 的当前freeze，核真实authority整SHA后，按 REQUESTS 一次运行。
任何失败保持原首错/部分日志/实际case数；原v3 native五项通过不能计入新17。

SOURCE_FREEZE给24个完整外部身份；v3失败RESULT/MF/receipt与v3 freeze原字节另首末核。
本轮作者从Git八分片完整重组v3 RESULT并核3964518B/33fd97d5…，独立读取MF/receipt/Root review。
确认framework0、首Cargo101、profile不完整、后续全not_run；v3command group_absent=true，
且所有v1历史group_absent=false字段不改。新源码没有任何passed/actual填充。

FIXED_CASE_PLAN继续复用原2a8025e61a849fd23dd6fabd55884cb866d8b926的17名/8命令；
它的v3 schema标记原计划版本，不是说本v4已经执行。计划中的所有目标、预期与字节绑定仍同值。
NORMAL_REF_REUSE逐件给真实旧ref路径与新增完整正常读回；Root负责最终normal-ref完整验证。
原文件所在最新分支可能增加其他修改；本包从已实际built v5原父逐字叠加固定overlay，不能换成未绑定head。

所有新blob已全文回读；STATIC_BYTE_CHECKS记录零fuzz差分与完整原身份，作者0 AST/import/H/Cargo/模型/host/ref。
新执行结果仍null，不能把任何有限fixture称完整物理后端、MAC测量或decoder/law闭合。
