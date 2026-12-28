# Q13 两项原分页恢复 V3

本包只恢复 batch 08 的 cost_ledger / PAGE011 与 batch 17 的 measurements / PAGE006。原两份 118 B MCP timeout 文本保留为 UNKNOWN，不能改写成已接受或未执行。基线为已审 V2 recovery.py 的 c1465b0861b5679d36ffdf811852b283018fab83554f17c90aa1c449015dd21c；原严格 bool 修复保留。

## 根的入口

读取 source/read_additional_pages_v3.js，仅定义 readQ13AdditionalPagesV3。根可分别调用 readQ13AdditionalPagesV3R1(8, "cost_ledger") 与 readQ13AdditionalPagesV3R1(17, "measurements")。函数与 Python helper 双重拒绝所有其它 batch/kind；不会重新进入正在运行的 batch00 或已恢复13/15。ROOT_REQUESTS.json 和 requests 中保留精确首次服务参数与原请求字节。函数定义本身不派发。

首步把冻结快照中的完整原前缀逐字复制到新的 /dev/shm/root_q13_page_transport_recovery_v3r1/batch_XX/kind，并保留原路径/大小/SHA和完整源 eval ref。旧目录零写入。两类 artifact 显式从原 EVALUATE result.full_cost_ledger / result.measurements 取身份，不以 cost 标签泛称 measurement。所有已完成页只复用，不重新 H 读取；失败页用原 artifact/cursor/catalog/max_bytes 原参数进行一次根授权只读尝试。没有新增科学请求、编译、Core、模型或训练。

## 保全与终态

每次请求先写完整 REQUEST_ARGUMENTS，再一次 hia_read；完整 MCP result 和全部原 text 在任何 JSON.parse 前保存。UTF-8 content 始终是字符串，在 Python 中按原字节拼接，不解析其中科学 JSON，也不把 u64 经 JS Number 重编码。若调用抛出，则保存异常和 UNKNOWN 并停止；若返回已知非JSON错误，保存完整工具结果/原文本并停止，本次不自动重发。任何已存请求参数却缺完整响应的前缀也停止，要求根明确恢复。官方 pending/UNKNOWN 只按原 operation 契约观察，显式 operation 若存在必须同一。不会合成 accepted。

原 source/request/response/poll 全部存本包 originals；新增每次工具返回、请求及分块保留新目录。normalize 仅输出 reader 合法的真实官方页选择，同时将非JSON历史与完整新 tool/request 作为独立 READ_ATTEMPT_HISTORY 进入最终归档。全部页必须 cursor 连续、page bytes<=65536、最终 cursor=null 且整 artifact SHA 与原官方 ref 相同，才写 COMPLETE_ARTIFACT/COMPLETE_READBACK；这里的完成仅是只读运输完成。

## 资源与后续

保持 V2 边界：64 pages、25 polls/page、128 observations/invocation、8 MiB 单原件/whole artifact 门；每个 Python helper30秒 wall/20秒CPU/512MiB，不修改服务参数或限额。JS文本运输<=1,048,576字符，每段<=16,000字符且不拆 surrogate pair。此为声明上界，不是未执行耗时保证。state/normalize/prepare/helper/reader/H 均未由作者执行。

全部24服务链与96artifact真实齐全后，根再唯一执行 /dev/shm/repo_audit_q13_final_binding_preparation_v5r1/ROOT_PREPARE_REQUEST.json。该包精确选择 V2 三项13/15/00和本版两项08cost/17measurements；其它91原选择字节不变，R6 reader不变。不能因本包源码冻结把 active00 写作成功。

## 本次存储修订

原 V3/V5 已 source-only 封包但未执行；共享 workspace ENOSPC 后保留原字，另建本 R1。全部本次源和新输出在 /dev/shm，不用 symlink 输出绕过原 no-symlink 写门。H 参数/原两个 UNKNOWN/既有 V2 13/15/00 源及目录保持不变。根随后报告并保存 batch00 PAGE014 的本地 ENOSPC/cache 补存说明（527 B / 40347d…）；这是 MCP 返回后的本地保存问题，不是新科学或未知服务重发。最终准备器将该原说明直接加入 history；本包不读或重发00，不声称其后页已经完成。根须仍等00完整SHA/EOF后准备最终绑定。
