# 历史 adoption ACK 与独立原始来源撤销回归

## 实际失败与修复

CI11 固定源码 `1526946ea08eeb388925e570ac286d2c4ae7acb2`、run `52884739967`、job `163721927327` 的两个 adoption 顶层用例都在完整回执相等断言处失败。四条原始重试错误逐字符比较表明，唯一差异是 bundle receipt 的 `IdempotentReplay` 与 `Appended`；没有修改该断言或 `Eq`。

`CellParameterBundleOwnerV1::replay_receipt` 逐项核验真实 owner journal 中的 operation、sequence、bundle identity、bundle digest、predecessor head、head digest 和 authority，随后为本次读取返回 `IdempotentReplay`。上层 `acknowledged_receipt` 的契约是查询原始 adoption 的历史回执。此次修复在真实 owner 核验成功后，仅恢复私有 prepared 原回执的 disposition，保留 owner 返回的全部已核验历史字段；未调用 publish、state commit 或重新激活接口。单侧记录和冲突仍返回错误，未发生 adoption 时仍返回 None。实时使用仍须经过当前 owner、来源权限、CURRENT、generation 和撤销检查。

原始来源撤销测试在一个进程中依次创建两个不同 Codex home；现有不可变进程 home override 不允许这样替换。现将 training source 与 next-input source 分为两个独立 nextest 顶层进程，共三个 adoption 顶层用例、仍为三个原始 paired-turn fixture。两个方向的撤销、另一来源仍获授权、attempt=None、真实 artifact withdrawal、历史 ACK 和原始请求次数断言全部保留。

## 验证状态

本提交是针对实际失败的候选修复，尚未取得新源码的 Rust 执行结果。独立静态复核已逐行检查真实 journal 核验、无写入的历史查询和三个 fixture 的隔离；它不替代 `just test`。同源新一轮测试与成功后的 scoped `just fix` → `just fmt` 仍待执行。CI11 的 1,082 pass、5 fail、13 Python controls、未执行 fix/fmt 等原结果保留；MCP 的另外三项原失败另行处理。

## 固定原始对象

- adoption source blob: `8f6017966e689f9fb400bf576b943f6f17f25e59`。
- bundle owner blob: `3d1386a8eeacd7580a955bf365c3e01b5df90792`。
- 原严格 adoption controls blob: `9651314e72038aed72c83ea0bc355b1a1fdc0483`，本提交未修改。
- 原 adoption tests blob: `8801b4933cfc990ed836d3644b836d39494499a5`。

该变更只涉及实际进程内 owner 的回执与回归隔离。持久化跨 owner 事务、外部工具执行授权和模型质量不是本修复的通过项。
