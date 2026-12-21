# B62 普通功能与证据后续

本批没有新增已确认生产缺陷。未决条件不以假设补齐。

## 进程启动责任窗口

[process_exec_processor.rs:295–360](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/app-server/src/request_processors/process_exec_processor.rs#L295-L360)，原 blob `9057e25e482dda7fbc56df77ffd96c2c00854754`：先 map 登记，再 await PTY/pipe spawn；显式 Err 移除；成功后 await 创建响应，随后建立后台 run owner 和最终移除。427–452 的连接关闭只移除并发送 Kill；487–608 的 owner 持有 ProcessHandle、等退出并有限 drain。

这确定了责任交接位置，但没有证明真实 caller 在中间取消、Drop 不回收或 OS 进程泄漏。下一批完整读 PTY/ProcessHandle 和正常调用者取消合同，证据充分后才决定最小 owner/reservation guard。本批不提供生产 postimage、不构造复现。Kill 请求、map 删除或响应发送都不是单独的终态回执。

## 重试注释

[stream_error_allows_next_turn.rs:35–79](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/stream_error_allows_next_turn.rs#L35-L79)，blob `39d80bbddd8e63a04dae37adf3c5ead90dea13ad`：注释说 retry 0，真实 request/stream retry 各 1，mock 允许 2 请求。应按实际配置理解覆盖。只记录文档跟进，不改 retry、断言或门限。

## 测试等待证据

[resume_warning.rs:141–144](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9b849ab60cb26677831b3fcac409317093e9585e/codex-rs/core/tests/suite/resume_warning.rs#L141-L144)，blob `a02519282260ed9d6bdd05e09f0eb8b16cf7db9e`：固定 sleep 50 ms 不是 shutdown 回执。该测试是模型 slug 警告测试，不应扩成资源完全终止证据。未据此确认生产缺陷或改变测试。

## 修复范围

F60 的正文 byte cap 确认见独立补充，新增缺陷计数为零。F61 错误传播 design `46f1969634c9bd06aa3506787d35d7d73992a197` 保持独立；ROOT 已要求本批封存后准备最小生产改动，本文不预填完成或测试成功。
