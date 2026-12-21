# F53-01：Agentd 服务接受真实 BrowserProfileHost 类实例

## 结论与交付边界

本候选只修复本地 host 接口的构造准入。生产改动为 `apps/hepta-browser/src/agentd-service.js` 一个 hunk、4 行增加/1 行删除；回归追加到既有 `test/agentd-service.test.js`，原三个测试正文保持原字，增加两个通过真实 BrowserProfileHost 的普通生命周期场景。没有新增依赖或公开 API。

这是作者 T 的完整静态审阅与源码候选，**不是独立 peer，也没有 Node 解析、import、项目测试或实际 Browser/Agentd 部署结果**。ROOT 负责隔离应用、原门禁、后像和最终发布。P 的独立审阅另行提交，不预填通过。

固定来源为提交 `9b849ab60cb26677831b3fcac409317093e9585e`、树 `87bc796d1993c52fb13ebd1a45edd7b0cc446af2`。本包不把该快照的身份或覆盖自动转移到 current main；应用前须独立比较两个完整前像。

## 1. 实际构造链与错误位置

固定 `agentd-service-main.js` 全文（Git `afd3babfafa4f7ff38fa9c2702f5675a186cb2a1`）创建 AgentdBrowserChannel、ParentFinalUseAuthority、SubprocessBrowserDriver 和 FileBrowserOperationJournal，再构造 BrowserProfileHost，最后把该实例交给 BrowserAgentdService。这里真实的 authority 类名是 **ParentFinalUseAuthority**；旧 F53 跟进文字的 ParentAuthorityFenceAdapter 名称不适用于这段源。原审计件保持不改，本报告按实际源命名。

`runtime.js`（Git `fc532344cce5ef96afb2272fd320f42659b8ed1c`）是继承 `runtime-host.js` 的类 facade，没有把构造结果改成 plain object。`runtime-host.js`（Git `02af3824c63158480b820edef84cc728b8acdecf`）保留私有状态、原 driver/authority/journal 方法检查和 profile/operation 生命周期。

旧 service 的私有 `requireRecord` 同时要求非 null、object、非数组及 `Object.getPrototypeOf(value) === Object.prototype`。对 wire/payload record，这仍是原合同。对上述真实 host 类实例，prototype 条件不成立。因此在其余初始化成功的前提下，旧 BrowserAgentdService 构造器会在进入 run/分派之前拒绝这个本地 host。这里是源码推论，作者没有运行旧故障，也没有把它描述成已经观测的部署失败。

既有 service 测试的 fakeHost 返回对象字面量，能满足旧 plain-object 要求，所以未覆盖真实 facade 的这项接线。

## 2. 最小生产修复

只把构造器的 `requireRecord(host, "browser host")` 替换为非 null、非数组 object 检查，随后仍执行原七个 callable 检查：

- openProfile、admitEffectGrant、observePage；
- navigateOrAct、reconcileOperation、reconcilePersistedOperation、closeProfile。

这是一个已有结构化 host port 的正确准入，不限定为新的具体运行时子类，不引入包循环，也不改各方法的调用方式。后续分派仍通过 `this.#host.method(...)` 调用，因此类方法的接收者及其私有字段绑定得到保留。

完整反向替换严格恢复旧 8,879 B 生产文本。下列部分逐字未变：wire/payload requireRecord；AgentdBrowserChannel 与协议；ParentFinalUseAuthority 全类；channel/authority 的原 instanceof 要求；七个 host 方法检查；run/serve/逐方法分派；所有权限、见证、epoch、digest、deadline、journal 与 indeterminate 语义。

未修改通用 requireRecord，避免把本地 class 适配扩散到外部消息。没有删除 FinalUse，也没有以测试中的 driver 替换生产 driver。

## 3. 两条正常回归及真实作用范围

两例都用现有 pairedChannels 的 PassThrough 管道和真实 AgentdBrowserChannel；使用导出的 BrowserProfileHost facade、ParentFinalUseAuthority、MemoryBrowserOperationJournal。只有 driver 是受控的普通异步 fixture。时钟固定为 1,000，合法 expiry/deadline 分别在其后，保留运行时默认 driver timeout；不增加 sleep、轮询、工作进程、外部连接或真实浏览器启动。

### A. open → observe → close

通过 service wire 顺序请求真实 host。对 open/session、page observation、close 的完整返回对象做 deepEqual，包含原三个 authority=false 字段；验证 driver 顺序恰为 start、observe、stop。它覆盖类实例构造、继承方法/私有状态接收者，以及普通生命周期回复。

### B. 合法 effect → indeterminate → reconcile → close

建立合法 effect grant 和规范化 navigate digest；完成 open、observe 后请求 navigate。读取真实 authority challenge，按同 requestId、requestDigest、epoch 发送合法 authorized witness，检查 dispatch-boundary 回复在最终 response 之前。driver dispatch 正常返回未观察终态，真实 journal 保留该 operation 的 semanticDigest。

随后 close 请求得到原有“需要 reconciliation”错误，且尚未调用 stop。通过 service 的 reconcile_operation 得到 succeeded/terminalObserved，真实 journal 对同 semanticDigest 更新；最后 close 正常返回，driver 顺序恰为 start、observe、dispatch、reconcile、stop。这覆盖普通未决生命周期，不构造越权、签名或攻击复现。

两例在 finally 结束两个管道并等待已启动的 service.run；若真实 service 构造本身失败，也会结束管道。既有三例不挪动、不删除、不改断言。

本包不声称这两例覆盖真实 Servo/Bubblewrap、SubprocessBrowserDriver、FileBrowserOperationJournal 崩溃持久性，或 authority 迟到后的其他边界；它们也不是 F53-02/F53-03 修复。新测试源码合计 477 行，新增部分 303 行，实际 test 数和完成性仍由 ROOT 原包门禁报告。

## 4. 静态身份与检查

完整读取入口、service、facade、host、原 service/runtime tests、runtime-contract、runtime-boundary、协议、journal、action，以及 package.json 与根 AGENTS。READSET.json 列出每件完整 bytes/SHA/Git 和阅读范围。原 B53 DELIVERY 只用于固定源身份及本项来源，不把整个批次重新认定为本包语义审阅。

已完成 39 项纯 string/JSON/hash/diff 检查：固定前/后像；唯一构造器替换的完整反向等同；原 wire/authority/method/dispatch 段保持；原三测试全文还原；新增两例存在；原 package test 脚本；完整双文件正反 patch 等同。此计数不是 JavaScript 编译或运行证明。

一次较早的元数据检查器把 section 的 end marker 从文件起点查找，碰到较早的 channel 标记，导致七方法文本提取为空并失败。该失败与旧检查器完整保留在 metadata_history；修正只是让文本范围从匹配 start 之后搜索，候选生产/测试字节未改。成功的 39 检查结果与实际输入另存，不能把这次元数据工具失败描述成产品测试失败，也不能隐去它。

## 5. ROOT 实际门禁

原 package.json（Git `3831fef9e07c8263232f6e828be3af42051b64ee`）唯一 test script 为 `node --test`。按完整根 AGENTS（Git `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`），ROOT 在实际独立 checkout 比对前像并应用后：

1. 在 `codex-rs` 执行原 `just fmt`，保留实际 exit 与任何 formatter 后像，不预宣告 no-op。
2. 在 `apps/hepta-browser` 执行原 `npm test`，完整发现该包测试，不加 name filter、不改 skip/timeout/retry/concurrency。
3. 保留完整原日志、实际 test 数和两个目标最终后像；失败就保留失败，不通过改断言或门设置制造通过。

没有 Rust 文件或依赖变化，故本包不另造 Cargo/Bazel/Clippy 范围。任何执行环境、tool version 或 formatter 差异由 ROOT 实际观察，本文不猜。GATE.json 是静态待执行计划，不是一次已完成门禁。

## 6. 冻结身份

| 对象 | Git blob | 字节 |
|---|---|---:|
| 生产后像 | c490f0b921fcafb92d0072f7c396b75ab998fff4 | 9054 |
| 测试后像 | 04d5b4fc44b01a28af545ec420406e07ac5b39d9 | 14416 |
| 完整两目标 patch | c885f93b84fba2cb3f88eb998deb1f72d97e38bd | 10522 |

每件正常 immutable create 后均全文 fetch 比较。作者没有本地工作树或 ref 写入；计划目录只是 ROOT 后续接收用途，不声称已经创建该本地目录或提交可达 ref。
