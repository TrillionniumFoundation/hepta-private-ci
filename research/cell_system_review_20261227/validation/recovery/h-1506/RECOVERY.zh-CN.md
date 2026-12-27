# H 只读恢复记录

## 已恢复并实际核验

ROG 旧 c8 job `1a2b7afeaf5-d253-3df2e` 的 authoritative status 为 `failed`，外层退出码 1；`terminal_publication_confirmed`、`output_durable`、`output_complete` 均为 true。stdout 全部 3,739 字节、stderr 0 字节，已根据 process_read 的原始 `bytes_hex` 重建并核对 EOF、size 与 next_offset。stdout SHA256 为 `efc5cc4f185cdcb7e381cafca9460456586816fd378c23d6e0529c14cd896be8`。

原日志实际记载 `just test -p codex-hepta-agentd --locked --retries 0 --cargo-profile dev-small` 退出 100，最后一条失败记录中的 57,709 字节归档大小及 SHA 与原 `THIRD_GATE_OBSERVATIONS.json` 一致。这是旧失败任务的状态/日志恢复，不能视为后续候选通过。

## 未恢复项和边界

父任务提供的同一 rog/128 pending cursor 续页返回 `INVALID_ARGUMENT: durable inventory source row bound exceeded`。随后两次新首轮均返回 `MCP -32603 Internal error`；没有收到可继续的 cursor，也没有终页 null，故未完成清单穷尽。未删除、修改控制器元数据或规避该限制。

三份 raw 的首段 `binary_read` 均返回内部错误；首份归档在改为串行后又一次返回相同错误。未取得版本号或任何归档字节，不能进行版本钉住或声称 raw/JUnit 已恢复。原始路径、预期大小及 SHA 全部保存在 `RECOVERY_SUMMARY.json`，已冻结的原观察文件未修改。

三个原请求 `cell222d-runtime-wrapper-presence-v1`、`cell222d-t8-freeze-transfer-v1`、`hepta-t8-independent-read-math-core-v1` 仍为终态未知。第三个请求的原 host 为 rog，已由负责的 peer 确认，但其会话未保留可核验 job ID。原 T8 transfer.json 的 file_info 同样返回内部错误，当前存在性未知；不能推导历史未执行。

## 本轮执行边界

所有远端调用均为只读：process_status、process_read、process_list_page、binary_read、file_info。未调用 process_start，未执行 Rust，未重放未知请求，未改变任何冻结候选。按父任务后续指示，当前停止 H 调用，等待统一只读 health 恢复；不能用当前部分恢复记录替代测试门禁。
