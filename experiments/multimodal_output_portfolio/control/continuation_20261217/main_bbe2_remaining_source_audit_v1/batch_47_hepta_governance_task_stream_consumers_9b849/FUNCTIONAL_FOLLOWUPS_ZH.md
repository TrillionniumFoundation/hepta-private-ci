# F47-01：只缓存成功的只读 evidence 连接

## 适用原件与修改范围

固定 main 9b849ab60cb26677831b3fcac409317093e9585e。
唯一生产目标 codex-rs/app-server/src/hepta_evidence_processor.rs，原 Git ae67d73220708f454a0ecb7d4a7a0071ce73bfe3，18298 B。原文件全文已读；本批只提出静态修改，不向共享工作树写入。

三处最小生产变化：

1. evidence 字段由 OnceCell<Result<Arc<HeptaEvidenceStore>, Arc<str>>> 变为 OnceCell<Arc<HeptaEvidenceStore>>。
2. evidence() 的 get_or_init 变为 get_or_try_init，继续调用原 open_existing_read_only 和原 Arc<str> 错误映射。
3. 原 evidence.clone().map_err 变为 evidence.cloned().map_err，取成功连接的 Arc，原日志与 JSONRPCError 原字保留。

失败没有初始化 OnceCell；下次显式请求可重试原只读打开。成功继续只初始化一次。诊断接口不创建 store；没有 background task、重复提交、权限更改、UNKNOWN 漂白或任何 lease/owner 松绑。未声称已打开连接会在文件被更换/删除时自动刷新，该行为不在本修复范围。

## 正常回归

保留原 disabled、missing runtime、missing store no-create、precomposed empty store 与 typed historical 全部回归。新增同实例生命周期：按原 fixture 初始化 StateRuntime；创建同一 enabled processor；首次 summary_read 返回既有 INTERNAL_ERROR_CODE 且 evidence 文件仍不存在；由明确 owner 调用既有 HeptaEvidenceStore::open；随后同一 processor 的 summary_read 得到空汇总，historical_read 查询合法缺失 provider selector 得到 record None。最后按原顺序 drop processor、drop owner store、close state runtime。

这是正常不可用→显式 owner 就绪→同实例读取恢复，不执行网络、攻击流程或生产故障复现。没有为测试增加权限、修改 store schema 或绕过只读边界。实际测试源码可直接按原模块 fixture 写在本文件 cfg(test) 内；本批尚不把设计计为编译或测试通过。

## 构建与运行门

沿仓根 AGENTS 原约束，Rust test 使用 just test，格式使用 just fmt，scoped Clippy 使用原 just fix。若 ROOT 选择实施：先核实际目标 preimage 与适用 AGENTS，再在隔离完整 checkout 运行 just fmt、just fix -p codex-app-server 和 just test -p codex-app-server；其原依赖、nextest deadlines/retry/selection 均保持。此次三行修复没有 Cargo 依赖变化，不新增 lockfile 修改理由。

本批并未核 app-server 的全部跨 crate 测试可执行依赖闭包；不要直接将另一个 F44 core 依赖包当成 app-server 全套闭包。ROOT 已有原 runner 或正常 build gate时以其实际 artifact identity 为准。这里只交静态回归方案，运行预算应由 ROOT 原资源合同决定，不预填 CPU、测试数量或成功终态。
