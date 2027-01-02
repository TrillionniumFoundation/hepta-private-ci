# F1 独立可运行 profile 与入口核验

## 已交付的实际结果

新增目录 `tools/hcsn/composite_research_store_retry_fsync_20270101/` 保存完整
28 件原已执行 candidate 字节，另含 README 与来源说明。总 30 文件，
147,212 字节；完整胶囊 162,496 字节，SHA256
`81f28bde0839116b0bd51e16e8490ef23e7f296a67c28647acda319475608f0e`。

原固定目录完全不覆盖。其 28 件 runtime/source/frozen 的 Git blob 在
`3bbac8992ff765e9b13e9871f9a4895c5028babf` 仍逐项等于原 9243；该次上游
只改 README 并新增 VALIDATION_STATUS。新增实际 qualified adoption/cold
rollback 的历史结果保留，不改写为本次 F1 或 F2 的资格。

旧目录中的默认 frozen_v1 因此继续对应旧 runtime；新目录同名子目录只在
它自己的 ROOT 下解析。新 CLI 不需要修改全局 sys.path、替换旧模块或删除
旧冻结协议。新 protocol `29979a1f…` 包含实际修复后的 research_store.py
`a8b3a4c7…`，两个 bundle、三份 test-only 引用也使用当时已冻结的新身份。

## 新入口已经实际检查

在冻结 CLI_ENTRY_PROTOCOL_R0 和 30 文件完整 capsule 后，唯一两阶段检查
分别启动真实 CLI 的 `create --mode test_only` 与 `snapshot`。
两个进程实际返回 0；整个检查外层返回 0，RESULT 为 passed，FAILURE 不存在。
两次 snapshot 完整字节相等，protocol 是原 candidate 的
`29979a1f0d4d8ec2541268bb3d4c567b816b67da38e2f5cdd52f9554e20e8eb9`，
revision 为 0，原 parent bundle 活动，历史回执为空。
30 个源文件前后完整相等。

这次新检查没有调用 freezer、replay、initial、observe、forecast、科学采用、
HIA、native 或 Rust。RESULT 内 1.003612 秒是写结果之前的 elapsed；
结果写入并 fsync、最终输出后仍保留 timer 并复核原 45 秒 deadline。
验收同时要求外层 0、完整 RESULT、没有 FAILURE，不能只读 RESULT 的 passed。

原目录 fsync 故障回归仍是先前单独一次执行：baseline 的两项预期断言失败，
candidate 两项通过。本轮没有重跑，也不把两批事实相加为一次科学资格。

## 源码与复现

- PROFILE_SOURCE_CAPSULE.json：每件完整 UTF-8 原文、大小、SHA256、Git blob。
- verify_profile.py：只读核全 capsule、当前实际 30 文件和所有协议内 source、
  frozen_inputs、bundle_source_pins，不导入 profile。
- verify_cli_entry.py：实际两步入口检查与完整保管，固定 45 秒 wall、
  10/15 秒 CPU、1 GiB address space、单子进程 15 秒。
- CLI_ENTRY_PROTOCOL_R0.json：执行前冻结的来源和预算。
- PUBLIC_RESULT_R0.json：无账户路径的原结果派生。
- PROFILE_PUBLISH_MANIFEST.json：根代理发布用逐路径 blob 清单。

按 capsule 原文恢复 30 个文件即可重建同一 profile；不要再次运行 freezer。
协议中的原冻结时间保持其保存字节，重新生成时间会产生另一身份。

## 本片没有关闭的事实

F2 的完整原件集合绑定仍开放。v1 FINAL 本身未绑定所有 scores/receipt/压缩
数据字节；后置发布索引不会自动补成原执行时的授权。此 profile 只修复
精确重试的目录同步确认，并提供完整可启动源码版本。

原 Linux 单机合作锁、自有目录、有限历史、回滚后迟到回执语义不变。
没有断电、恶意主机、多机事务、生产部署、Rust CellJournal 或新科学面板
的验证。所有测试夹具仍明确 test_only。
