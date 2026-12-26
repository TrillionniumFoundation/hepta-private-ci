# Native Observer embedding listener：边界与恢复协议

基线：`hepta-private-ci` `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`。这是新增产品候选的说明；编译和测试结果单独保留，不能从本文推断通过。

## 实际新增内容

`hepta-infer-worker-host` 增加一个 Unix embedding listener，复用已经存在的 v1 Observer request/payload/response 和现有客户端。调用者必须持有原进程内 `Arc<NativeTurnObservationOwnerV1>`、一个实际实现的 `NativeObservedOutcomeAuthorityV1`、已绑定的私有 Unix listener，以及原 journal 文件和独立 `AnchorWitnessStore`。模块不从任意 JSON 恢复私有 observation，不启动 teacher，不生成签名密钥，不安装新的 trust 或学习权限。

`NativeObservedOutcomeAuthorityV1` 接收到完整原请求、已解码捕获绑定以及真实私有 `NativeObservedTurnV1`。其实现仍须读取当前原 Ledger/Decision/source owner、核对原 native record、独立判断 Outcome 并签署现有 Outcome 和 relation。listener 只核对请求与私有捕获的物理关联、返回值的 episode/support/principal/relation 关联以及 wire 结构；当前 trust、签名真实性、Generator/Observer 独立性和最终 append 仍由原 Ledger owner 验证。传输成功和 native turn 完成不会自动产生 useful gain。

这是同进程捕获 owner 的服务端适配器。将 listener 放入进程并不等于部署了独立远端 Observer，更不证明不同用户或不同控制者。普通 CLI、daemon bootstrap、ModelUpdate、artifact adoption 和 FinalUse 没有被这个模块自动接通。

## 不可逆调用的顺序

1. 确认对端 uid、原 socket 身份、请求边界和原 attempt/body/endpoint digest。
2. 把原 Submit 的 `Begin` 写入原文件并 `sync_all`，然后对独立 witness 做 CAS。
3. 仅当上一步成功，查找 request id 对应的进程内真实 observation，逐项比较 generation、thread、App Server client id、request/source digest 和完整 settled output。
4. 查不到或关联不一致时保存 `Refused`，不调用 Outcome authority。否则只调用一次注入的原 authority。
5. 对正常关联的返回值，保存含原始签名字节的完整 response JSON，文件同步和 witness CAS 完成后才回复 socket。

`Unknown`、owner error、调用取消/超时、无关联的签名返回以及响应丢失均不能推导“原 owner 没执行”。原 attempt 保留 Pending，Query 只读原历史，重复 Submit 不再调用 owner。listener 当前不提供 Pending 到新签名的恢复接口；如未来增加，只能读取原 owner 中同一个 attempt 的原结果，不能重签或换新 attempt。

## 原文件和独立 witness

journal 是有边界的 JSONL，最多 256 attempts、32 MiB；为 Pending 保留最坏响应空间。原文件必须是当前有效 uid 所有的私有普通文件、单链接、持有排他锁。每次读写再次核对同一 fd 的 dev/ino、类型、uid、nlink、权限、长度以及独立 witness 当前 head；不确定写入或身份改变会使当前 owner poisoned。

每个事件行按原字节形成带 sequence 的 `JournalAnchor`。冷启动重放所有完整事件并要求重算 head 与独立 witness 精确相等。缺少已确认事件、完整边界回滚、尾部截断或 witness 领先都拒绝打开；模块不裁切、不自动补签、不新建文件来抹掉不确定性。

反例：若仅有 JSONL+文件锁，恢复到完整 header 或某个 Begin 之前，语法仍合法，服务会忘掉曾经调用 authority。当前候选要求独立 witness 正是为了拒绝该反例。若攻击者同时把 journal 和其独立 witness 恢复成相互匹配的旧快照，软件没有剩余证据识别丢失的历史；部署必须保护 witness custody，不能宣传抗整机联合回滚。

embedding host 负责新建文件与目录名字的 durable fsync、保护 witness scope/generation 和监听路径。listener 不改变全局 umask、不删除 socket、不尝试重建丢失的 owner。

## 验收范围

现有候选的定向测试覆盖：真实 Unix 客户端/服务端原字节响应及冷 Query；unknown/取消后的 Pending 和零额外 authority 调用；self-consistent 重标捕获被拒；原文件锁/端点/capacity/部分写入拒绝；活跃 hardlink 注入与完整 header 回滚被独立 witness 阻断。

测试中的签名 wire 是明确的零签名字节 fixture，只检验协议和恢复，不是 production trust 或有用性证明；原 Ledger 的 cryptographic admission 应拒绝这些 fixture。真实用户回合、真实 Observer signature、实际 Ledger append、跨进程 daemon composition 和 PoUW 需要各自后续证据。

首个 desktop attempt 仅 `just fmt` 成功。随后原共享 `runner.lock` 被已运行的 CLI 构建持有，记录 `blocked_on_original_runner_lock`、`test_started=false`，未开始 Rust 编译或测试。该阻塞 attempt 和之前一次本地文件写入异常均保留。

第二个原生 job `1a24b3aec1d-e37d-13cfe` 于 2026-12-06 12:01:23–12:02:04 UTC 实际执行并终态确认 exit0：5 个定向测试全部通过，117 个无关用例被过滤；nextest 执行 1.421 秒，包含编译的 `just test` 25.479 秒。随后 scoped `just fix` 14.549 秒和 `just fmt` 1.049 秒均 exit0，四个源文件 SHA256 没有变化；没有把 fixture 测试记为真实 provider 或用户运行。完整 stdout/stderr、源差异、wrapper receipts、第一次 blocked attempt 与 materialization 记录都包含在 native archive 中。

格式化后的新模块为 server 328 行、store 271 行、tests 546 行；另有原父模块的显式导出。整体超过仓库建议的单次 800 行审阅范围。可按两个相邻提交审阅同一受测组合：先 private store+listener+显式 API（约 610 行，二者互相依赖），再 fixture/recovery 验证模块（约 550 行）。最终验收针对包含全部测试的完整四文件组合；不声称未包含测试的中间提交单独执行过同一 suite。
