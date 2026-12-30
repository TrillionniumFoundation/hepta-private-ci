# 历史质量条件恢复 v1：原生 parser 准入失败

本包原唯一回放 **未通过**。原 job `1a2c564f431-49c7-1d745` 的终态是 failed、exit 1、output durable；source/protocol/科学输入和结果保留原字节，未自动重试。

| 项目 | 实际结果 |
| --- | --- |
| 私有暂存 | 21 文件，原 SHA 全匹配；单独 staging job 成功 |
| 同 config owner | 启动前、结束后均为空；未清除或终止其他 owner |
| native patch 请求 | 1 |
| 成功 patch 工件回执 | 0 |
| HIA ABI 调用 | 0 |
| native restore 调用 | 0 |
| 原 stdio 退出 | 正常 EOF，exit 0，无 TERM/KILL |
| 资源 | peak 51,060,736 / 536,870,912 字节，0 OOM |
| 原输入、五源、config、binary | 全部末次身份检查通过 |

实际收到完整 native 错误：model parser 无法建立其资源限额，底层 `Operation not permitted (os error 1)`。原返回没有标具体 resource kind，不能只凭这条错误声称第一个失败项已被识别。`NATIVE_REFUSAL.public.json` 保留完整错误文本及原私有 RPC 长度/SHA。

随后对同一固定旧源的只读审查发现：parser 会把 FSIZE soft/hard 都设为 64 MiB，而本 v1 harness 先将二者降为 16 MiB。这是明确的继承硬限额不兼容；原 parser 和生产 policy 没有被改动。其完整诊断由独立 `conditional_parser_limit_audit/` 保存。后续新版本若获审查，应独立计数并保留本失败，不覆盖这里的五源码、协议、RESULT 或 EVENTS。

本次失败发生在实际 HIA 决策前，因此没有证明“决策驱动恢复”链完成；也没有模型前向或新质量收益。已有 HIA 数值资格和更早的无条件 native patch/restore 工件实验仍是各自独立证据，不能替代本次失败的条件链。

关键原字节：`RESULT.public.json` 14,467 字节，SHA `458bd39b2b6d0e07aaa8f1b3d2b27e33204974b30522742d35fbd064816f67f8`；`EVENTS.public.ndjson` 1,800 字节，SHA `b2c2e690c7a4ae2fb00f7584598b34562643d3f3d74d9111f30438a98ec6d762`；协议 SHA `d51ce5086a9d0b8b04a1befab1567fefc96ac0a1695c242870fadedb0acb5e21`。公开执行回执保留原 job/digest/durable 终态，省略 launch nonce；完整原生命周期和初版投影保存在私有目录并由 SHA 绑定。原权重、768 条请求和私有 RPC 不进入公开包。
