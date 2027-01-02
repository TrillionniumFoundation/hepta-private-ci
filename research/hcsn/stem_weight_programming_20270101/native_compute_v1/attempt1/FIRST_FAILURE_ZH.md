# Native Workflow + compute：首次实际运行原件

固定源 `703718b8808df99c9e36f888d806ea12d1e6aa20`；run `53268591017`，attempt 1，job `164963681201`。本轮真实结果是 **2 项运行、1 项通过、1 项失败、0 error、0 skip**，不是两项通过。

正常交接项在第一次点位断言处停止。资格源码把冻结 head 错当作中心点，断言 `(50.5, 56.5)`；原 PARENT 的四个非零 F32 系数实际对应约 0.1／0.3 的位置。该案此前实际返回 2 次 Program 和 2 次 Point 轴，预约 4、两次操作，剩余额度 16；未完成阶段交接。

故障闭锁项完整通过：真实返回 3 次 Program 和 2 次 Point 轴，另一次未来 start 的 FFI 前注入；预约 6、三次操作，剩余 14；原公开 pending 保留、completed 为空，后续两次显式调用在闭锁处拒绝而无新 FFI。正常项的外部测试断言失败不是生产 consumer 的执行异常，不应把两者混同。

合计真实原生返回 **5P+4Q=9**，预约 **10**，五次账本操作，一次注入，两次闭锁拒绝。不得以原计划 9P+6Q=15 或预约 17 替代这些实际数值。已通过的故障项后续不人工重跑；只修错误期望，复验未完成的正常项。新的验证实例不会恢复旧 Workflow、重绑定旧 pending 或退还本轮预约。

`original_artifact.zip` 是 API 下载的原 ZIP：103285 字节、46 成员，SHA256 `238d828c439eecb68c26703427b90168df278bb12fd7daddaa91f53f4498e22c`，与 GitHub artifact 18453543981 的 digest 相同。它包含两份原 SQLite、完整 TRACE、CASE、stdout/stderr、PROCESS、实际运行镜像和所有前后身份。

`READBACK.json` 来自一次只读原件复核：43 项产物 manifest 全匹配，25 仓内来源、17 运行镜像、23 旧输入、22 Point 输入前后不变。两个实际 SQLite 的 run/process/operation/event 表均与原 CASE 相等；19 条 trace 的原生入口/返回配对和数据库事件前缀一致。复核没有执行模型、原生函数或任何资格测试。

`api_and_job_log.tar.gz` 保存完整 connector job 日志、run 原响应、artifact 元数据、job 状态投影和首次排队记录。日志为 connector 返回的完整解码文本；job JSON 是工具提供的字段投影，未冒称原始 HTTP 字节。临时签名下载地址不发布。读回源码、命令和完整输出在后继归档阶段保存。
