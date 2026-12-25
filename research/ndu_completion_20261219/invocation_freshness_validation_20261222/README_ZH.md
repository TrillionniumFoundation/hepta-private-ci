# Invocation deadline / freshness I/O：实际验证仍未闭合

本组记录三个原门禁身份。前一次测试接线编译失败已修复；后两次均在编译期间收到取消，当前没有这些新增生产变更的完整包测试通过结论。

| 固定源 | 原任务 | 实际终态 | 已观察测试启动 |
|---|---|---|---|
| 933d704 | 1a2a094abc8-d253-e2c1 | failed / 101；3×E0659、1×E0061 | 未观察到 |
| d9ff624 | 1a2a0a06097-d253-e42d | cancelled / 143；timed_out=false | 未观察到 |
| 981c815 | 1a2a0aa2e20-d253-e530 | cancelled / 143；timed_out=false | 未观察到 |

三项均有权威 H 终态、完整且持久的 stdout/stderr。第一项是实际测试源码接线错误，不归类为环境失败；后两项不能改写为 Rust 测试失败或通过。源码提交分别为 [933d704](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/933d704a0748af9e2e4bf32faf95b3c06c045ade)、[d9ff624](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/d9ff62440ead04d5a7cb468f2b9d8ead296cb152)、[981c815](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/981c81526e4d90fcb875896c36c4fcd432042898)。

## 执行口径

命令是 `just test --locked -p codex-hepta-agentd --test-threads 1 --retries 0`。1/0 为本任务显式控制，不是 just 默认值。请求限制为 3,600 秒、CPU 200%、24 GiB、nice=10；没有另行测量实际进程 nice。源码基线固定 2bc9037，叠加各次已发布文件，不能称作最新 main 的测试。d9ff 的 12 文件与 981 的 13 文件在取消后分别逐 SHA 复核未变。

更早 d987 evaluation-provider 的 336/336、6 skipped 只覆盖那一版，不能转移到本组新增 deadline / freshness 变更。当前未启动本组 scoped just fix，也未发起第三次同条件 ROG 编译。

## 取消来源的有限证据

两个原任务目录都存在与原身份匹配的 cancel-request 记录，但只有时间和身份，没有 caller。原 runner 对 SIGTERM/SIGINT 设置同一取消标记；完整 stderr 记录 recipe 收到 signal 15。一次精确 unit journal 读取只给出退出 143 和资源统计。记录不足以归因给用户、某个 API 调用者、宿主服务或 OOM，取消触发机制继续为 unknown。

`CANCELLATION_OBSERVATIONS.json` 保留这两个观察及原私有收据 SHA；不发布 nonce、连接参数或原工具请求全文。本代理没有调用取消、kill 或修改服务接口。

## 本目录与原件关系

六个 gzip 文件包含三个任务的完整双流和全部原行；公开版仅将操作员 home 路径前缀规范化为 `$OPERATOR_HOME/`。每流列出原字节数/SHA、公开解压字节数/SHA及替换次数，因此不将路径规范化版冒充原字节。原字节 gzip、权威工具回包、取消请求和完整原始 manifest 另留私有证据目录，供归档。

本次保存记录核验只重建已有日志、比对 SHA 和终态，没有编译、运行测试、重新求值或改变源文件。两个取消记录和第一次编译错误均完整保留。
