# 共享账户与 HIA 接口：正常 Rust 门槛 343 PASS

## 当前实际结果

同一私有 checkout 的 V1 编译产生四个 E0433，未执行测试断言。保留原失败。
V2 只给两个图测试模块各增加一条 CountedPortfolioActionMapV1 导入，
重新完成 APPLY、CALLER、正常 TEST，三者真实退出码均为 0。

正常 nextest：343 项通过，343 项运行，1 项跳过。跳过项是需独立宿主的
HIA 原生接口测试，不记为通过。测试日志完整持久、双 EOF，无丢失截断、
自动重试、超时或取消。Root 从原始 bytes_hex 分页重新构造全部日志，并
逐一核对 38 源码前后摘要、13 固定文件、343 唯一 PASS 序号及实际 ELF
witness，211 项检查通过。这里的 343 是 Rust 测试数量，211 是日志与源码
核验数量，不相加为算法实验样本量。

|阶段|实际 job|结果|
|---|---|---|
|V1 TEST|1a2bbbcfcbe-49c7-5a98|101；四个缺少导入的编译错误；0 测试断言|
|V2 APPLY|1a2bbc8c29a-49c7-5c9d|0；仅两次源码替换|
|V2 CALLER|1a2bbc9da0f-49c7-5cd2|0；6694 Rust 文件入口扫描通过|
|V2 TEST|1a2bbcea9fa-49c7-5ddc|0；343 PASS，1 skipped|

## 实际 ELF 与后续原生验证的绑定

正常 TEST 内通过的 witness 测试记录真实 current_exe：
57,547,592 字节，SHA256
`b6c9b91b75c2330cc8b7757ea6b0af587e994214755f9607de730b613bd7a3e3`。
witness 原件 502 字节，SHA256
`30ce716e30a8fe5508518d471c0818a538136db27a4dcff3fcc7e03518534574`。
9 个源文件元数据值均按十进制字符串保存；H request fingerprint
`9387196488066828936` 直接从原始 JSON 数字恢复，未经过有损浮点数。

Root 已接受这一次正常测试与实际编译产物。下一阶段是把该 ELF 原样传到
ROG，检查目标端摘要与身份，再执行已冻结的六行 HIA 原生接入。
本目录不宣称已经完成运输、原生调用、FIX/FMT 或后继源码测试。

## 本次通过覆盖与仍在推进的工作

已通过的范围包括：私有共享工作量账户，独立消费者累加而不重置，
账户与图表的绑定，正常取消与预算拒绝，真实授权偏好更新，正费用
Committed Image → Emit 的账本路径，以及 HIA 数值端口的完整行、
原始 frame、错误保留和共享账户路径。编码输入仍为明确标注的四模态
合成 F32 fixture；这些测试没有训练或生成自然四模态内容。

完整五动作菜单的 Adaptive 成功路径正在接入 counts quotient 后继；
新的 ledger 回调 unwind 修复另行独审。它们未混入本次 38 文件冻结，
也不被本次 343 个 PASS 覆盖。实际外部资源、自然模型校准、原生完整
生命周期和受保护 CI 仍须各自取得证据。

## 证据恢复

BUNDLE_INDEX.json 列出 V1 失败与 V2 实际包的完整分片和原始摘要。
按 part 顺序合并 files 后用 JSON.stringify({schema, files}, null, 2)
并加一个换行，可重建原始完整包。成员中的原始 H 文本、分页、
请求、stderr 和 witness 均未改写。ROOT_ACCEPTED_RUST_GATE.json
保留 Root 接受时的实际范围；ROOT_CHECKS.json 含 211 项逐项核验。
所有宿主/GitHub 时间戳保留为提供者原记录，不据此声称已连续运行 20 小时。
