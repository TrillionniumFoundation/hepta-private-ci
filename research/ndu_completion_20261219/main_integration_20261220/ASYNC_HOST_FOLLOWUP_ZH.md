# Async Sequence Reader host：主线增量审阅

## 固定范围与结论

本记录为 2026-12-20 的只读功能审阅，不是执行回执。审阅通过 GitHub API 比较
[e833fb60650dc4c79dd7c9b68e11ccc27fa62494](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/e833fb60650dc4c79dd7c9b68e11ccc27fa62494)
至 [a7c6c37848ffaddba8f4addd808c4a97945b3975](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a7c6c37848ffaddba8f4addd808c4a97945b3975)，确认 ahead 2、7 个变更文件，并读取固定版本及相关 control/provider/runtime 契约。

整合目标为正常双亲合并
[1cf39ef572ec7566698754a333c91690277c19f4](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/1cf39ef572ec7566698754a333c91690277c19f4)，
tree `303d13d3978e584cd3037f9523f3c809c06f5dd9`；主代理报告七个文件逐字节保留主线版本。
本审阅未修改运行代码、启动模型或主机任务、运行测试或发表 GitHub 评论。

结论：新增 helper 实际连接了异步 Unix acquisition 与原 Reader 执行链；在已读增量及依赖契约中，未确认新的功能契约错误。
普通 Agentd、encoder 和完整成本结算仍需各自的集成证据，不能由本批接口测试替代。

## 七个文件

以下路径均相对于 `codex-rs/hepta-infer-worker-host/`：

| 文件 | 增量职责 |
|---|---|
| `SEQUENCE_READER_HOST_V2.md` | 宿主依赖、状态机及恢复范围说明 |
| `src/lib.rs` | 导出新 host API |
| `src/neuron_feature_acquisition_fence_v2.rs` | 持久 acquisition 尝试记录与独立文件打开的互斥 |
| `src/neuron_microbatch.rs` | 引入并导出新 host 模块 |
| `src/sequence_reader_host_v2.rs` | 组合既有 authorizer、provider、control 与 worker |
| `src/sequence_reader_host_v2_tests.rs` | 五个 async 功能测试 |
| `src/sequence_reader_provider_integration_tests.rs` | 挂接新测试模块 |

## 实际推进与保留边界

`run_existing` 冻结计划、核对原 owner/worker 与既有结果，在首次 issuer 请求前写入并同步 acquisition fence；取得响应后重建计划，再调用原 `provider.run_authorized`。
匹配的双 WAL 结果走原恢复函数；已有不完整尝试、等待期间取消或 acquisition 失败保留尝试记录，后续进入 `ReconcileOnly`。
这与原 control 的“不凭不完整回执再次执行”契约一致。

该 helper 消费外部已经 Assigned 的普通 control 记录，没有新增 Agentd/Cell 调用端，也不负责源准入、reservation/assignment 或 token settlement。
既有 runtime ABI 仍为 `scalar,score-only,no-encoder,no-gpu;vector-cap=512`，provider 每请求输出宽度仍为 1。
NDU snapshot、已准入的 immutable sequence 和作用域由宿主提供；本批不证明多模态 encoder 或 portfolio generation 已接通。

返回值沿用 model receipt。资源样本在异步等待之前传入，不代表整个 host 调用的 CPU、峰值内存或 issuer/队列耗时。
宿主须保留同一请求的原 acquisition 文件及其目录项；正常恢复不能通过重建文件重新尝试。
恢复计划还绑定原 provider/runtime 身份，重新编译后的 executable 身份不能直接继承旧二进制的恢复资格。

## 五个新测试与证据层级

静态读取的五个 async 测试覆盖：执行一次并恢复完整结果；issuer 收到请求后取消且执行 WAL 不变；已有 control 或 worker intent；issuer 拒绝、不支持、断开与撤销；独立打开文件的竞争、损坏记录及绑定不一致。
测试调用真实 Unix 传输和既有 CPU Q24 Reader，issuer、源准入及 ordinary reservation/assignment 仍为本地 fixture。
drop/open 恢复在同一测试进程、同一 runtime 身份中完成，不构成独立 OS 进程重启、跨版本恢复或生产部署资格。

| 证据 | 本记录所能确认的状态 |
|---|---|
| 固定增量与五个新测试源码 | 已静态审阅 |
| `a7c6c378` 提交说明中的 172/172、零重试 | 作者声明；本次未独立执行或核验其对应原日志 |
| 最终合并树的实际全 crate 执行 | 本记录写入时待主线补充；应以最终源码、二进制身份及原始日志为准 |

建议最终资格按“本地 Unix + Q24 异步 host 功能验证”记录，保留此前 C/D 原始源码与 executable 身份，再追加最终组合版本的执行证据。
生产 issuer、普通 Agentd 调用、encoder 产出、跨进程恢复和完整成本结算应保持独立状态，避免用 helper 的局部资格覆盖尚未执行的集成。
