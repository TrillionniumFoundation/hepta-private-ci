# CI10 原失败与 Native 错误类型最小修复

## 原件身份

实际 GitHub Actions run `52880171570` / job `163706689641` / attempt 1，
受测源为 `f8835a1b7e1d07cae491a54484ba62fa2eeba337`，tree
`446ae1c11736ccbf2cd8b71050ec30f3e26b2120`。原 artifact ID
`18295763985` 已完整下载并保留，95333 字节，
SHA256 `feaa928d75c9e4d037dc608607218fcc43223c794e4af46679eedcececed5139`。
下载原字节与 GitHub artifact 的长度/摘要完全相同；ZIP 内 7 个 stage 原日志的
长度和 SHA256 逐项与各自 JSON 回执核对一致。

此前运行中的 BlobNotFound 不作为失败；本结论依据已完成的 Execute step、
实际编译日志及上传原件。没有重跑原 job、修改它的失败结果或派发第二条 CI。

## 第一个实际错误

第一阶段 `01-semantic-publication` 于 2026-12-31 01:58:06 UTC 开始报告：

- `native_cell_head_adoption.rs:45`：`thiserror::Error` 无法解析，E0433。
- `native_cell_head_prediction.rs:29`：同样的未声明 crate 错误。

Worker 的固定 Cargo.toml（blob `d2a27c5b69dbb20e22fbcd266a2f4ca750a3b77b`）
没有直接 `thiserror` 依赖。这两处 derive 因而没有产生原本需要的
Display/Error/From 实现，继而出现属性不存在和 ?/into 转换失败。
编译器报告的 32 条错误包含这些级联诊断。后面受影响的 stage 再次遇到同一
库编译错误，不能把它们记作若干业务测试断言失败。

## 本次实际运行结果

| Stage | 实际结果 |
|---|---|
| 00 Python controls | 13 passed |
| 01 Semantic/publication | 编译 exit 101，0 个测试进入通过记录 |
| 02 Neuron | 476 passed，exit 0 |
| 03 Artifacts | 219 passed，exit 0 |
| 04 Agentd lib | 同一编译阻塞，exit 101，0 passed |
| 05 source-built CLI | 构建 exit 0 |
| 06 Native trajectory/replay | 同一编译阻塞，exit 101，0 passed |
| 07 Worker capture | 同一编译阻塞，exit 101，0 passed |

因此实际 Rust 通过数是 695；没有证据称计划的全部 1081 项执行完成。
fix/fmt 按门控未启动，受测 HEAD/tree 保持原值且 clean，两个锁文件前后摘要
一致，原 POSTPROCESS.patch 为空。完整原 stage 回执与诊断摘录保存在
FAILURE_AND_FIX_RECEIPT.json，原 ZIP 仍是最终依据。

## 最小修复

修复源码提交 `ad55b4addf095d744065cc46eebbf6273d5135cd`，
tree `1b55b84a97a5e2e772c1c65cf3bcca3131ca3028`，以当前独立 MCP 后继
`155b6bb65ec951d333b9a79cbe9aa07dcdf263e4` 为父。

只修改上述两个错误类型所在源文件：删除未声明的 derive/属性，按 Worker 已有
风格手写标准 Display、Error::source 和两个 From 转换。原错误文字、枚举字段、
AfterAdoption 持有的真实 ACK、AfterPrediction 保存的 attempt，以及所有
来源/当前 owner/时间/最终验收控制流不变。没有新增依赖、Cargo/Bazel 锁变更、
额外测试或权限入口。

独立 Chain 代理也只读核对了两份手写错误 trait，确认上述三个错误分支与两个
From 转换覆盖完整，Box 后置错误保留 source 链；未编译，未把静态结论写成通过。

这份修复尚未运行新的原生资格。原通过的 695 项仍属于 f883，不能转记为修复头
或新 MCP 行学习路径通过。后续由根代理冻结统一 source，按既定 just 队列进行
同源验证；不私自重跑原 CI。
