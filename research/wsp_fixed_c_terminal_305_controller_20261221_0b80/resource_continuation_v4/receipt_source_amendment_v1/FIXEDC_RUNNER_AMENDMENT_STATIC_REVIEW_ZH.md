# fixedC v4 回执来源增补：独立静态审查

结论：本次固定增补未见阻断。它准入已实际安装且已执行的指定 adapter/runner 版本，保留原 exporter 的正确拒绝；不把已成功 c10 重新派发，也不改变科学源码或评价规则。本审查不证明未来 provider 可用、剩余批成功或最终质量通过。

绑定协议为 `620d965db8f6d35d4cf8d1bd2322180a339a54aa14b9814f180005026a4f05f5`（3600 B）。11 个文件逐项 SHA/长度一致，见 `FIXEDC_RUNNER_AMENDMENT_FULL_INPUT_PINS.json`；基础来源与独立 AST 比较见 `FIXEDC_RUNNER_AMENDMENT_INPUT_PINS.json`。

## 来源与公式

- 实际 adapter 为 61273 B / `ec12ada34cd268bc501ff94ebe28d8f49cc50bd624cdb7c723b14ce77447507d`；runner 为 18783 B / `e4d0b7b95735c95ee621e5ff6f69918199dd24bb688cc7f939734fe5efb1d34f`。独立读取完整差异，且 `Ledger.submit`、`Engine.submit`、`Engine.run` 与原 6bad/4a235 版本的 AST 相等（排除位置属性）。request canonical 字段、private snapshot 资格、dispatch payload 构造和唯一 claim 规则不变。
- adapter 仅增加失败时的 HTTP 状态注记及 bounded upload diagnostic 调用；原异常仍重新抛出。`stage_upload_diagnostics.py`（7798 B / `16a44081f282c8ce38eb0a68d7c1c86cc850fea8aab1a668954b4eab5ac4edb5`）已静读：不调用 provider、重试、恢复或科学派发；限定 exception 类型/数值与身份、写独立 O_EXCL 私有记录，明确 remote effect unknown。既有 payload、phase history 与原异常不被重写。顶层仅导入、常量和函数定义，没有网络/派发入口。
- remote runner 差异仅为 capture adapter SHA 的指定替换。身份字节确实改变，不能称新旧请求身份相同；重建的 request hash 和阶段 binding 必须仍与各自实际 ledger 相等。

## 三份机械增补

新 exporter 逐字归一化两个 SHA 常数后，全文与旧 exporter 相同。新的构造 driver 从 11 开始，仍使用已冻结 r4 c11..c19 请求和原 payload；第一步要求 c10 的原 VERIFY 记录，不能跳过成功结果的来源验证。旧 driver 与 c10 的 exporter 拒绝保留，新日志目录避免覆写。审计 driver 只换 exporter 路径与 pin，a00..a19 请求和先 all305 seal 后 independent 的顺序不变；原 verify、seal、bounded aggregate 与科学 entry/六模块/CODE 没有变更。

本结论只准入上述固定来源；不允许自动接纳未来任意 runner 更新，也不允许用 source mismatch 为已执行 c10 另建科学请求。未导入任何被审模块；exporter、Actor、LP、DP、provider 和真实世界数值运行均为 0。
