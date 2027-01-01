# Saved88 原生路由微基准的准备结果：独立 CPython 3.14.4 合同

本次已实际完成源码暂存、AST 检查和保存输入的字节准备，状态为 source_AST_and_byte_inputs_ready。它没有运行微基准：ELF、原生路由、模型、F32 数值解码及 RNE 调用均为 0。原 CPython 3.13.18 版本仍保留，本次使用单独冻结的 CPython 3.14.4 运行合同。

## 已完成的实际检查

公共源树为 f73acbd7917ddc358f72115550051f396953956e，前缀 research/pft_stable_transport_20261230_9712/native_saved88_runtime314_v1/。SOURCE_FREEZE_V1.json 的 SHA256 为 0c6504ca25c674717ce760549c447261a1762662a5eddaa99276ea7c63fe633e。

21 个顶层文件和 339 个固定 Hepta 源文件全部匹配长度及 SHA；339 次固定来源下载总计 5,242,035 B，无自动重试。342 个 Python 文件只做 AST 解析，未 import 或执行这些模块。前后源冻结核对通过。系统解释器采用独立的 root ownership 门，业务源和输入仍使用原 current-UID 门。

字节准备子进程只读取已保存原归档，核对 body 和 88 对 pending/done 共 177 个成员的 SHA 与 CRC，得到以下输入。

| 文件 | 字节数 | SHA256 |
| --- | ---: | --- |
| SAVED88_INPUT.json | 150421 | 8b90c36f6200f88d00eb75a3153436a6006b9a59537da506e119a5ea87d66095 |
| PACKED_BODY_6272.bin | 6272 | ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac |
| ROUTER.so | 22224 | 4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2 |
| HEPTA_SOURCE_CLOSURE_V1.json | 76439 | 50c838f40619204279a84537caf6a73395bb6547007681d0bb4b1e7deedda7f7 |

原始 stage stdout 为 202262 B / 0b77b2c2dec800ed0d99c1cfe0e96be5dce2f9f0604e24d6d078da722bfca2d4，13 页连续完整收至 EOF，stderr 为 0 B。服务记录确认 exit 0、日志完整与持久终态。独立文件元数据核对确认 stage 文件与 stdout 的完整 SHA/长度相同。原字节准备回执为 32363 B / 74deab3fa942916ea4f791631252f988abc85e4bf9b580ff68d7545222677fbe，单次完整字节读回已验证，且与 stage 内嵌回执对象一致。

## 费用边界

stage 自身 CPU 截止值为 1.374546711 s，wall 为 77.9164080959963 s，包含源码网络获取、身份核对和 AST。唯一字节准备子进程的 RUSAGE_CHILDREN 增量为 user 0.054300 s、system 0.030282 s，peak RSS 100192 KiB。该子进程内部另记 wall 0.2273451080036466 s、CPU 0.05351503899999999 s；这是嵌套的截止观测，不能重复相加。最终编码、写回及后续工具收取不在上述内部截止内。

这些数据不包含尚未执行的 A/B 原生路由成本。后续候选保持 88 次单 query helper 与一次 88-query helper 的固定比较，共 176 route / 89 helper 上限。输入是已保存的全部 query，不能据此推断带递归依赖的真实模型可以提前批量；也不构成端到端加速证据。真正原生执行仍由 Root 单独准入。

本公开投影不含主机身份、账户、SSH 目标、本机绝对路径或下载配置。完整原工具请求、日志页面、原始回执及传输观察保存在私有证据树；本结果没有把缺失的独立 native CPU/RSS 补为零。
