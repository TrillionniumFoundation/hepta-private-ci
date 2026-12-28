# Hepta 与 Runtime 最新相关来源刷新

本次固定 Hepta main `ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61` 与 hepta-runtime main `f5ce8c804df681c18acb9dda39935d6480d788c5`。Hepta 相对此前 e38e998 前进118个提交，compare只返回300文件；本轮读完4份相关文档，完整取得并逐字节核对3份实现文件的Git blob，对其中与资格范围和输出路径有关的实现段落进行复核。未执行这些仓库的新测试或编译，不把当前来源阅读计为新原生运行。

## Hepta 的新接口推进及实际边界

完整 pipeline 的 Agent route 是明确选择的源码导出/对象构建路线。当前代码实际要求保留的 Core-admission 结果，调用所选 producer 构建，并核对原 object 与 workspace receipt 的身份。其 profile 明确只接受 canonical object；evaluate、adopt、rollback、slot invocation、whole-worker selfhost、完整 native delivery 与通用机器精化证明均为 false。这使编译结果可追溯，但不等于模型训练内核或完整 MCP 已在当前源上投入运行。

来源：[完整 pipeline 文档](https://github.com/TrillionniumFoundation/Hepta/blob/ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61/docs/HIA_COMPLETE_PIPELINE_AGENT_SOURCE_V1.md)、[实际 Agent 实现](https://github.com/TrillionniumFoundation/Hepta/blob/ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61/hepta/hia_complete_pipeline_agent.py)。文档另定义 source/native 两种测试入口；本轮没有取得它们在该 head 上的新执行原件，因此不由入口存在推断通过。

HCL1 文档给出以 HIA 编写的 Linux x86-64 静态 linker：32函数、588 blocks、2704 operations，类型化标量/readbuf/mutbuf 边界，最多64个对象、禁止模块导入环。它保留原128函数/1536 blocks/8192 operations编译限制，依靠模块组合扩大应用，而非取消单模块限制。文档中的开发验证为16方法、209 native admission/emission、292 linked-image调用和14直接ELF执行，明确由旧29ce编译器承载；这些是被读文档中的既有记录，本轮未重新获取对应全量原始产物，也不转移成当前完整source-cold资格。

来源：[HCL1 文档](https://github.com/TrillionniumFoundation/Hepta/blob/ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61/docs/HIA_CORE_LOAN_MODULE_LINKER.md)。这条路线对于将较大 Cell 校验/归约程序拆成接口明确的模块有工程用途；它还没有证明当前 CE/HVP 的浮点数值、GPU/NPU支持或分布式训练收益。

v4 worker artifact capsule 将原生 artifact byte store 的 store-hash、store-put、store-get 接入既有worker。实现核对完整Python产品源域、原build/source/image和scope owner，不允许v3调度capsule被悄悄当作v4 base。其文档明确 payload hash、文件发布/fsync及读取由HIA程序承担，SQLite仍管理引用、请求历史和恢复事务；独立Rust MCP/SSH交付与服务激活仍需自己的实际观察。本次完整读了此binding实现，未运行安装/服务操作。

来源：[artifact custody 文档](https://github.com/TrillionniumFoundation/Hepta/blob/ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61/docs/HIA_WORKER_ARTIFACT_CUSTODY.md)、[实际binding](https://github.com/TrillionniumFoundation/Hepta/blob/ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61/hepta/hia_worker_artifact_bundle.py)。

当前 MCP author 文档记录217源成员、64 canonical roles/62完整HIA source，另一个HTTP session不混入这两个计数。实际author函数检查完整role集合并重建相应源码。文档同时给出input/output schema超过8192 operations的完整源；它要求单独完整module workspace及其native资格。源码重放不代表已通过原生compiler或MCP运行。Runtime侧sealed adapters仍是明确外部依赖。

来源：[current authors 文档](https://github.com/TrillionniumFoundation/Hepta/blob/ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61/docs/HIA_MCP_CURRENT_AUTHORS_V1.md)、[author实现](https://github.com/TrillionniumFoundation/Hepta/blob/ca0bb93afd1cfd03ecfb7c5f442a89c9e25e5a61/tools/hia_mcp_author_closure.py)。

## Runtime 的两个提交：完整7文件差异

Runtime由85d2d7347d953fddc0fa287110a31780a69fc857到f5ce8c8前进2提交，完整compare列出7个变更文件，本轮读取全部patch。

`ef6656bd7b10f86974546f65c382bde3eea98d20` 为Popen失败增加有界启动诊断，在关闭capture前保留原失败信息；Rust错误路径即使诊断失败仍保留最初错误。它不执行诊断性重试、不修改权限，也不从这些元数据得出实际kernel故障原因。所提交测试说明不是本轮执行日志。

`f5ce8c804df681c18acb9dda39935d6480d788c5` 增加可复用的明确Hepta source-pair CI入口，要求40位小写SHA并保留原完整gates。源码明确配对03b2e88等候选，但本轮没有读取其实际成功CI run，且不能由workflow文件推断当前运行端部署版本。

来源：[两提交完整比较](https://github.com/TrillionniumFoundation/hepta-runtime/compare/85d2d7347d953fddc0fa287110a31780a69fc857...f5ce8c804df681c18acb9dda39935d6480d788c5)。原始返回保存在同目录 hepta-runtime_85d2_to_f5ce.json。

## 对本研究的更新

HIA适合先承担限定的源/对象接口、确定归约和生命周期/产物管理，其当前新增工程路径是实在可读的。完整论文反演理论、真实CE优化、浮点误差、同质量成本和开放网络贡献真实性仍须各自论证。当前ROG未知校准任务的官方栅栏及替代计划也不归因为上述Runtime改动已经解决了SSH问题。

本次没有更改Hepta或Runtime源及refs，没有重跑HIA原始整数kernel，也没有把旧有限native记录升级为完整语言/整套训练平台完成。已完成的研究分支实际科学实验仍以各自冻结源码与原始回执为准。
