# B2 V2：可迁移的原容量资格与五个外部门

这是独立的新源码投影，原 B2 V1 的 77 个成员、原 A2 build、6 CLI / 17 Reader 容量资格均保持不变。修订只解决两项元数据接线：原 q 的 parent_qualification 指向 Pocket 绝对路径；原 wrapper 可以先写 PASS 而其末端 OBSERVED 或 h 终态仍失败。

## 原件与两个新资产

config.a2_parent_qualification 指向同字节的本地原 V9 资格副本。storage_contract.portable_parent 先比较其 bytes/SHA 与未改写 q.parent_qualification，固定原 660c74…，再从明确本地路径读取。原 q 内 Pocket path 不替换、不伪造。

config.a2_capacity_admission 指向 root 已实际产生的 144615 B 外部门 receipt（a05d99c4…）。新 capacity_admission.py 逐一校验其中 13 个 main_originals 的 raw_utf8 与原 bytes/SHA，连接原 h launch/request/terminal、build terminal、W/R/T/O、INPUT、COMMAND、GO、BUILD。嵌入的原 Pocket 路径只作来源标签，不尝试在 ROG 打开。原 W 全字节必须等于实际本地 config.a2_qualification；H/W/R/T/O、job/digest/nonce、原 180s、6/17/unknown0 逐字段相连。

root receipt 对总计 89 份原件的逐文件审查、17 个原 CALL 与 Python 原返回的重新核对有独立来源；新 gate 复核主要原件及链接，不声称再执行模型或重新做完整数值资格。来源信任仍来自原 h 和 root 固定的正式输入/GO；SHA 是身份连接，不是额外的来源签发权限。

两个新角色进入原 _roles 与明确 MATERIALIZABLE。160 MiB 总复制、128 MiB 单资产、56 分母、1200 s、2 GiB、512 MiB 每单元、131072 项和所有算法/E 门都不改变。新增约 250 KiB 元数据的每次核验、载入及一次 materialization 在下一次正式 B2 的原前瞻 shared/阶段计时范围内，不是免费外围处理；此前转移和审阅属于历史工程费用，仍保留未知尾部。

## 范围及验证

runtime_measure、ledger_schema、cost_ledger、bindings、runtime_owner 五个已实际容量资格模块逐字不变。A2 18 源、binary616fe5a9…和原 qualification 69b32b8c…也不受本修订影响，不需要重建或重跑原 6 CLI。新元数据 gate 本身当前仅静态源码；另列固定 7 次纯元数据准入（1 正向、6 单点拒绝），原20/gross2/原30-133均不重复。

正常正式运行仍必须另外取得完整 input/asset/history/source 固定和 root study GO；此目录、原容量 root receipt 及任何人工变异均不授予研究执行。原 B1 的 1921 native / 4517 Reader 失败和已知成本继续进入新历史清单，历史总额保持 null。此目录没有导入候选或执行模型。
