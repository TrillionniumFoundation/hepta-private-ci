# 18 次原始更新与 8 项读出的运行封装

本目录保存已审查的执行前封版和原始准入授权，科学协议仍为 `858cd3ef...`，源码 manifest 为 `38fcd59c...`，固定科学 archive 来自 commit `1c018f414ebe11d6f227ef5d06c9a7f72ed73791`。所有26个逻辑任务、三臂、完整数据法则及资源界保持该协议定义。实际运行结果由各原任务回执另行记录；本目录的静态封版不能替代结果。

运行端优先使用 HeptaRuntime Kaggle qiqian CPU。六条独立链各3步，每个原任务只做一次 optimizer update；计算同时最多2项，提交逐个核原ACK。同链下一步必须等待原前驱完整回收、科学/资源/官方账本准入，以及原 admission job 成功终态。全部18步及完整 cohort 门通过后，才可执行8项固定读出。

六份 initial source/CONFIG/原 PLAN、EXECUTE、首个只读 COLLECT 请求及上传原回执按初始 SHA 保存。`paired_diagnostic_operations_draft_v1/CURRENT_LEDGER.json` 是 staging 时的原始快照，SHA `0d7427a76b062cc988872e2cbe554b56c3e20aad58de97d8b56c85cbcf8112dc`；发布时从已保留的 `CURRENT_LEDGER_pre_ENOSPC_recovery.json` 逐 byte 找回，没有用随后更新的 current ledger 替换它。`PAIRED_DIAGNOSTIC_ORIGINAL_EXECUTION_GO.json` 是主审随后给出的具体原任务运行授权。

Cold 输入使用明确原 private `owner/slug/1`，并对全部30件原 working artifacts、26个归档片、完整 archive/raw index和实际消费 checkpoint逐 byte 验证。小 controller receipt 通过下一份原源码 CONFIG 的完整 bytes+SHA 传递。原前驱完整大树独立保留，后继记录其完整输入索引和实际消费文件；所有实际挂载、复制、归档和导出分别计量。无法完整观察的成本保持未知。

完整回收复用既有 transport primitives `8a64e05f...` 与原 execute ledger primitives `1fbd0773...`；其全文已保存在上一项 paired qualification 的 original_qualified 证据目录。新 common、retainer、admitter分别约束当前诊断科学身份，不复用旧研究的成功判定。

可消费的唯一成功入口是 retained root 的 `ADMITTED_TASK.json`，且必须结合原 admission job 成功终态。它在完整 pending copy、fsync、SHA、长度与预算检查后原子发布；失败保留 pending/错误记录。原始旧稿和修复差异都随封版保留。

文件检查共9项原检查及3项原子发布故障检查：前者覆盖六原source、旧真实cache metadata和两个人工失败前缀；后者覆盖成功、半写入失败、rename后fsync失败。全部是纯文件检查，0 Torch、0神经、0provider。`file_checks/COMPLETE_ORIGINAL_FILE_ONLY_FIXTURES.tar.gz` 包含这些检查的全部原始文件与结果；人工回执有明确synthetic标记，不能进入真实科学账本。

原 producer/cold 的不可读目录与未知输入字节问题、builder前驱身份绑定、最后 provider metadata字节结算、原子回执发布的执行前修改及独立审查均完整保留。传输读取可只读恢复，原科学 UNKNOWN/失败不得换key或改变数值profile后冒充同一次完成。
