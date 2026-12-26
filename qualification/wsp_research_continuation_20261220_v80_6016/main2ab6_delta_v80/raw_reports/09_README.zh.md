# Fixed-C 剩余 33 世界资源接续 v5：审阅索引

本目录只准备资源与回执身份的修订，尚未调用新的 Colab plan/execute。原科学协议、六个科学模块、Entry、CODE.zip、305 个世界、风险预算、额外价格 0、候选与质量门完全不变。0 Actor、0 LP、0 DP、0 新世界、0 独立评价数据解码。

## 原请求的正式终态

原 `wsp0b80-fixedc-305-r4-c17` 已由正式 `hepta-compute inspect` 退休为 `REJECTED / allocation_absent`。两次 observation 同 scope，均为 3 次 provider reads、assignment/consumption 为 0；runtime 提交 1 次、kernel 提交 0 次，没有 adapter job。历史 allocation outcome 仍 unknown，未来不再出现的可能性未证明。该原请求永不回放。

完整原字 `C17_FINAL_ROUTER_RECORD.json`：7,334 B，SHA256 `148f58a1e3266c9f50e824a4992fda338df28d4b5b6b6f614b7ef92207aec49f`。`C17_FIRST_ABSENCE_ROUTER_RECORD.json` 保留前一次 scoped observation。所有 H inspect 原请求、stdout/stderr、durable 终态在 `/tmp/wsp0b80-fixedc-resource-v4-delivery/C17_*`，不得用 v5 覆盖。

## 新资源轴的最小变化

| 科学批次 | 已有或未来实际请求 | 行为 |
|---|---|---|
| c00–c09 | 原 v2 请求 | 复用原 160 世界与全部原字 |
| c10–c16 | 原 r4 请求 | 复用原 112 世界与全部原字 |
| c17 | 新 `wsp0b80-fixedc-305-r5-c17` | 仅资源替代；原 r4-c17 退休永久保留 |
| c18、c19 | 原 r4-c18、r4-c19 | 保留尚未启动的原请求和 prepared rows；不改 ID |
| a00–a19 | 原 v2-a00 至 v2-a19 | 全 305 构造完整封存后才准许派发 |

c18/c19 的 BATCH、private manifest、plan argv 保持 v4 原字，因此仍引用已经验证存在的 v4 输入路径。新控制日志位于独立 v5 目录。该跨目录绑定有意保留，不伪称这些输入是 v5 生成的新科学材料。

## 精确冻结身份

- `frozen_review/PROTOCOL_FROZEN.json`：3,576 B，SHA256 `91659c369ae0f8c42fd4de8349b6b58e8de12461b1e3ef6dd926b5a37abd543a`。
- `frozen_review/source/RESOURCE_BATCH_MAP.json`：19,702 B，SHA256 `5f2c87d1004f21de1b58ccb267e624cae31a4be5c6e53c71c850500721f9de3b`。
- `frozen_review/source/SOURCE_MANIFEST_FROZEN.json`：9,283 B，SHA256 `37e2ff4ec03d86f81f29230f83af2e8819dc77d73ca5e3add4f9ea1cca76ae78`。
- `frozen_review/construct/PREPARED_INDEX.json`：44,174 B，SHA256 `e196de3c6ae7c4aa579f6716918b684d37a9779b6e5b40ba029d343113971122`。
- `PREFIX272_REUSE_MANIFEST.json`：70,770 B，SHA256 `488479ff6054be7c2db7ecc233c01d6d7f9a2e331d506b27e614e64a3e436d6b`。17 批次、272 世界、942 个原 η 子问题；九类正式回执、每个原结果 ZIP 成员均已按保存字节重新哈希，0 科学执行。前 10 批的完整 manifest rows 与 v4 的 160 世界复用清单逐项相同。

## 审阅入口

先读 `CHANGESET_V5.json` 和 `diffs/` 中七份 diff，再读资源 mapper、构造 driver、seal wrapper 与 source/seal 的历史信息段。真正科学核保持 v4 原字。已批准的 receipt exporter 原字保留，SHA256 `0a7b91580f63f17246211abbf8640c6ed71bf95caf61a0b3e7f1df7ea6255ab4`，仅接受已审的 adapter/runner 组合，不自动准入未来安装变化。

新 construct driver 开始前要重新核整个 source manifest、272 世界原工件及九类回执。每个批次先正式 plan，要求 sunfo 当前同 identity、CPU、ready、0 active、无旋转；每个 request 只有一次 execute。任何 unknown/失败都停止后续并恢复原身份，不自动换账户或新 key。每次科学子进程仍为 CPU 45/46 秒、wall 60 秒、AS 1 GiB、单核、4 MiB 单文件，其他原约束不变。

全局 seal 需完整 20 个选中科学批次的 durable success、进程组停止、输入前后原字未变；两条退休 allocation 的历史单独保留。之后才释放 independent law，完成原 20 audit 与有界 aggregate。当前 272 个 own-law 构造的 `OPTIMAL` 不能代替跨 law 的最终质量结论。

## 本次准备的实际成本

`prepare_v5.py` 只处理 metadata/opaque bytes、AST，不导入科学模块。实际 GNU timeout KILL 60 秒外层，CPU 60/61 秒、AS 256 MiB、单文件 4 MiB、nice 15、单 CPU。一次执行 exit 0；准备 CPU 快照 0.723900457 秒，wall 快照 1.271676411 秒，均在最后 FREEZE_RECEIPT 序列化/落盘前。执行工具 elapsed 1.611551237 秒单列，不冒称整条云预算。

`PREPARE_START.json`、`FREEZE_RECEIPT.json` 和 opaque-prefix export 原 H 记录完整保留。此准备不是实际剩余 33 个科学任务的执行；需根节点与同行审阅后，再按正式 plan 当前准入结果进入资源链。
