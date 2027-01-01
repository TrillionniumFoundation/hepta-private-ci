# 027 NPU Notes：真实 B1 回执的主机读取修复

同一次 B1 手机任务的 230 条原始记录已通过修订后的完整 `general_reconcile`。独立候选控制器使用真实文件的严格 pin 加载链，结果为 `goal_verified=true`、`tool_workflow_complete=true`、`cleanup_known=true`、`active=false`。清理专用路径仍返回 `goal_verified=false`，没有把资源释放混同为业务成功。

本子任务没有操作手机、再次 Start、改写任务记录、修改持久化 STATE 或延长原始期限。它读取的是主控先前已采集的实际手机字节；正式当前会话读取和正常释放由主控执行。此报告的成功范围是这次真实任务证据的完整主机核验，不替代正式会话释放回执。

## 两个实际缺陷及最小修改

第一处是 `validate_cleanup` 调用原始 `general_journal_identity` 后，错误地假设返回对象含 `raw_journal`。这个身份验证器只返回已验证的身份字段。普通完整业务分支另由 `_general_post_journal` 附加原始 journal 和原文件 SHA，原先就具有这两个字段。

修订只改三行：把 `validate_cleanup` 已通过 `_exact_record` 校验的同一个 `journal` 显式传入 `validate_cleanup_binding`，后者直接使用参数。没有注入 fixture 字段或改动原始身份验证器。字节读取仍依次检查原始 UTF-8、JSON 解析值、记录哈希和原身份，随后检查任务、owner、target、authorization、display、runtime 及 original deadline。

第二处在 runtime binding 的字段格式校验。实际 `background_generation` 为原 GeneralApp 的 UUID；task、worker 和 runtime generation 是各自的 32 位十六进制 ID。原代码错误地将四个字段放在同一 32hex 循环。修订保留后三种 ID 的严格检查，并对 `background_generation` 使用已有 UUID 检查函数。之前的 `equal_fields` 精确匹配没有放宽：该字段仍必须等于已经由原控制器验证的 `binding["generation"]`。

`validate()` 中的完整业务 `raw_journal` 读取保持原样，因为其调用者已经使用 `_general_post_journal` 的完整身份对象。本次完整链验证实际经过了这条路径，并验证了保存后的重新打开读回。

## 修订文件和 pin 链

| 文件 | 字节数 | SHA256 |
| --- | ---: | --- |
| `ordinary_htp316_note_workflow.py` | 61620 | `20a8a93e4708af0e09ac1ef846cdd187666b9c8b6b1cdddcccb8bb6aafb11553` |
| `htp316_receipt_contract.py` | 17192 | `2f15f87993edc615859189b48bb569480d99238f85acf777730fb62cda6a3323` |
| `htp316_route.py` | 3458 | `5fa51f4d908fcb1f966f04fe6910e8ac47a0c5c1acf2827eedb6cc79bf564d37` |
| `ordinary_task_driver027.py` | 422825 | `3e6dcfe725c3e5da80e9c1b5d509a899cf433a62cb9b3400cc32ceb19da781c2` |

route 只更新 workflow 和 contract 两个源码 pin；driver 只更新 route pin。JNI、native journal 验证器、模型文件、APK 构建绑定、controller 协议、输入授权和状态格式均保持原字节。

完整原件和 unified diff 均保留。修订部署前须逐项匹配旧文件的实际字节和 SHA；四个文件按依赖顺序作为一组更新。不能单独只改消费者而跳过 route 和 driver 的 pin。已存在会话继续使用原 STATE、原任务、原代际和原期限；该修订本身不许可重新 Start 或扩展租约。

## 实际验证

第一轮对原 027 模块与实际 B1 字节重放，准确复现 `KeyError: 'raw_journal'`。显式 journal 参数修复后，准确暴露 UUID/32hex 格式错误。第二轮两处修复后，完整业务与清理链通过。

最终另行建立独立的完整候选文件加载目录，由候选 driver 的原严格加载函数依次加载 route、contract、native journal 和 workflow。41 个源码文件的独立闭包有哈希清单；未替换内存中的验证函数或注入通过结果。原模型和安装身份绑定由同一加载器校验。它从留存命令的原 stdout 字节恢复原记录映射，逐条比对采集副本的原始字节，并检查两次 active journal 不存在的原始命令回执。留存命令 argv 仅作为读取来源证明，未被执行。

结果确认一个模型决策、五个接受的工具子步骤、保存并重新打开后的标题和正文精确读回、原控制器清理，以及 NPU 证据闭包。模型来源报告含 12 次候选前向、4 次独立回执前向，共 16 次 HTP 模型前向；195 条原生回执中包括 176 条已接受 dense 回执。计数来自实际原生记录核验，没有从前向数量代推硬件调用次数。

硬件数学精度、完整 316 维状态张量重放及通用语言理解能力不在该证据的已证明范围内。原生记录核验自身也明确不单独宣称业务成功；业务成功来自原始工具步骤、数值状态链接、独立编辑提交和最终重新打开读回的联合证明。

八个有针对性的内存负例全部拒绝：原始 journal 哈希不符、解析对象与字节不同、authorization 改动、原期限增加、跨代 runtime binding、缺失 native 回执、缺失重新打开观察、替换 owner 指令。负例没有写回原件。

最终资格文件 `PIN-LOADER-RESULT.private.json` 为 37116 字节，SHA256 `6f112a72b0246390912791590da9f87a9e54e7f8a4d642f4ff607af1c27f81f6`。真实任务原始指令 SHA256 为 `d1c2500f457104ab857758c730af46a7a3f2e66d17a483c85925e17248ae74e4`，使用 `hepta-leased-stem-htp-fp32-f64-state316-notally`、工作资料 user 10 的 NotallyX。主机资格不能外推为 NPU 商品、机票或所有 App 已完成；那些仍由各自请求绑定和业务结果验证约束。

## 后继构建来源与旧测试同步

独立后继生成器同时更新三个 route source pin、driver fragment 中的 route pin，以及生成器的 fragment pin。`generate_controller027.py` 为 30292 字节，SHA256 `80838f823b054ea254ad3610bc5a0935222b2a3e659df624b87e0ccfcb05ac31`；`driver_htp_block.py.inc` 为 4981 字节，SHA256 `323ddd64d8ffd9dd2d386c933177c8e3f20f1a86f279f4d785c0ef6a50001ca2`。

使用原 026 源码、原实际 product binding 和原 guard 常量，由该后继生成器重新派生出的 driver 与本次已验证候选完全相同，仍为 422825 字节、SHA256 `3e6dcfe725c3e5da80e9c1b5d509a899cf433a62cb9b3400cc32ceb19da781c2`。预期 runtime 也保持原 899 字节、SHA256 `9259afae6285dd48392b09524b4429f3282e48cf664b6c1071845632c4694f36`。`FACTORY-REPRODUCTION-RESULT.json` 保存派生与原函数保留审查；这项验证不重新安装或声称观察到新的设备运行。

旧 HOST fixture 将 background generation 错写成 32hex，并人为在清理身份对象中放入 `raw_journal`，因此掩盖了两处实际契约差异。后继测试改为 UUID、把 journal 单独传入，并增加“即使其余字段相等也拒绝 32hex background generation”的负例。该显式标注为 `HOST_FIXTURE_ONLY` 的套件 21/21 通过；它只负责维护契约测试，实际业务结论仍来自前面的 B1 原件核验。
