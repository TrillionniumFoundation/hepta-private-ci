# F32 正式 MCP 路由的独立档案核对

本次仅读取已经保存的私有证据 ZIP 与不可变 SQLite 副本，新增 native、模型、训练或交易调用均为零。审计绑定 Runtime `42f0acd040eaf28a955191a08ad109d1625fe28c` 的原资格，不覆盖后续源码提交，也不把数据库副本视为正在运行的租约管理器。

## 独立核对通过的内容

- 261 个原文件逐个通过 manifest 字节数与 SHA256 校验；SQLite 原快照与归档一致，`integrity_check` 通过，审计后原档案与副本均不变。
- 数据库记录恰好 2 个 complete owned calls、3 个 released leases、0 个 active leases、1 个 closed owner；实际请求均为 patch 角色。
- 从两个控制器的原 MCP JSONL 独立连接请求与响应。重启复用原 worker 和 stage job；两次同内容重试返回同一个作业；同 request identity 换内容返回拒绝，没有第三个 native 调用。
- 5 个 native/buffer artifact 的 id、URI、SHA、实际文件、角色、lease、generation 一一相符。8 次 binary_read 的原 base64、分块 SHA、偏移、EOF 与 source_identity 全部匹配归档字节。
- 独立按两个 P321 补丁逐字检查旧值并计算新值。每次仅改 64、65 两个 F32 字，其他 2,377 字保持；第二次输入正是第一次实际返回的 payload。
- 472 字节 safetensors header 始终不变。两次产生的 9,988 字节完整文件均与独立计算相同，inverse 最终与原始文件逐字相同，全部 F32 值有限。
- 原 close 响应和 worker terminal 与原日志一致：cleanup 与 termination 两项确认、exit 0、输出完整并持久化。

只读审计内部墙钟 0.057436 秒、CPU 0.057438 秒。它提高了原执行记录的可核查性，不构成新的模型质量结果或现网生产资格。

## 保留的审计过程

准备阶段曾尝试内存反序列化 WAL 快照，SQLite 拒绝打开；随后使用原字节副本，以 `mode=ro&immutable=1` 成功读取。日志结构探查还遇到一条正常的纯文本错误响应，未将其当作 JSON。正式审计第一版把 request 中的完整 lease 对象直接与 artifact 中的 lease id 比较而失败；保存原源码与失败记录后，修正为同时比较 id、artifact、generation 和 slot，随后通过。没有放宽内容断言、修改原档案或重跑 native 效果。

公开的 ROOT_F32_READONLY_AUDIT.py 只处理这些明确身份的原档案。私有原始权重、字缓冲区、控制器日志与数据库仍在 Library 证据包中，不随公开分析发布。
