# Agentd 27 项后继的编排控制与源身份

冻结 CI-only source: 19c13aa380ad337943be7a5924effd766420032a，tree 9f3329fbd0198e4968abe551876d750880ed8b89，唯一 production parent 6b2307479b6213e1b64a1da1e2cd11a25d4557c6。5/5新增文件远端全文读回相同；只创建 draft 分支，activation 未创建，实际 source push 查询为 0 runs。

本地先冻结5新文件及2原 helper共7个身份，完成 Python AST 检查，并逐 AST 确认 named_cases 与固定65518源函数完全一致。随后只运行一次14个 Python orchestration 控制，实际14/14 passed，unittest0.163s，有界子进程0.999490916s，exit0；完整12568B raw log SHA256 4bdcfda450706cbb5321b160cd9fb0baf27873321dfb47c9ef8ae750792dcf1d，前后7源完全相同。

所有 Python 控制使用明确的模拟进程/合成runner日志，不是Rust或CLI执行。本批27个Rust测试、同源CLI构建仍0执行。请求/driver只记录715原parser4的历史source/run，不把它们重标为本对象通过或拼成同一31测试run。

另保留原1c8与修复6b230的两级Git tree API原件及比较：codex-rs仅hepta-agentd subtree变化，其他项与删除集均相同。原715 workflow/driver全文对齐既有blob。此对照仅限定受影响的重测范围。

完整INTENT/RESULT/CONTROLS.log/SOURCE_IDENTITIES均为本次原件。源和执行对象仍须根独立审查后才能激活。无scope放宽、无旧失败改写、无Rust/科学任务重跑。
