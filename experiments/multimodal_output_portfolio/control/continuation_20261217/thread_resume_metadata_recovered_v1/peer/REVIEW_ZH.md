# F61-01 独立静态审阅：冷恢复元数据读取错误传播

## 结论与身份

在本报告限定的源码与原测试接线范围内，未发现新增功能阻断。可以交由 ROOT 按原 GATE 做精确前像应用、格式化、Clippy 和完整 codex-app-server 测试。此结论不是编译、SQLite 或公共 JSON-RPC 运行通过。

本审阅独立于作者 P。绑定作者 DELIVERY `305e03fd1627deeb0ce8f0a8c955353f5956a8ff`；生产后像 `9c1abbf5c5c1c5ebe50f12c3989641a50c41e642`；新增测试 `e5b50a5e184f403b0b685c1926e7ec56e35d6699`；完整补丁 `4506009b500b16daa5a0af3d84e46d292eca330d`。原件、作者 pending 历史及全部冻结字节不改。

完整读取补丁 7 hunks 和新增测试 162 行，另读完整受改私有函数、冷恢复调用链及必要的原有分支/API/构建上下文。生产文件共有 6552 行；本报告不把完整 Git 取回与哈希核对称为整文件语义审阅。精确读取范围和各原件身份见 READSET.json。

## 1. 四种读取结果保持可区分

| 条件 | 新行为 | 代码依据 |
|---|---|---|
| 未配置可选 StateDbHandle | Ok(None)，不调用数据库 | 新生产 358–370 |
| 数据库可用、正常缺行 | 原 get_thread 的 Ok(None) 原样返回 | threads.rs 8–62；新生产 365 |
| 数据库可用、有记录 | 原 ThreadMetadata 原样返回；沿原 merge | 新生产 4476–4488 |
| get_thread 返回 Err | 现有 internal_error，code -32603，data None；消息含 thread_id 与原错误 Display | 新生产 365–369；error_code.rs 22–32 |

原 get_thread 同时可能在查询和行转换时返回错误；新 map_err 覆盖整个 Result，没有只截获某一数据库错误分支。新代码不再经 .ok().flatten() 吞掉错误，也没有重试、创建缺失数据库或修改读权限。

非 InitialHistory::Resumed 仍返回正常空 tuple。对于成功记录，模型、provider、reasoning 的显式覆盖判据与 merge 函数全文不变。显式覆盖并不会绕开数据库错误；原路径原本也执行该读取，本次只把错误保留下来。JSON-RPC 保存的是 Display 文本，不是 anyhow 对象、错误类型或完整 cause 链。

StateDbHandle 是 Arc<StateRuntime>（rollout/state_db.rs 27）。新 helper 借用 Option<&StateDbHandle>，外层异步方法仍借用 self；没有移交关闭权、改变句柄所有权或引入额外池生命周期。

## 2. 提前返回的精确范围

新生产 4113–4119 对 load_and_apply_persisted_resume_metadata 使用 .await?；之后 4122 起才 load_for_cwd，4186–4188 起才调用 resume_thread_with_history_and_environments。该私有函数在 4476–4480 将 read 的错误向上传递，因此此读取出错会阻止随后这次冷恢复的配置加载及 Core 创建。公共 thread_resume 的 704–720 保持原 Result 返回通道；新 helper 本身不发送 JSON-RPC 响应，没有新增第二次 send_error。

读取前的 persisted settings 合并只修改本次请求持有的 overrides 和局部 persisted_runtime_environment；Err 返回后这些局部值被丢弃，没有本补丁新增的持久写或外部 rollback 责任。

必须保留三条范围边界：

1. 原 hard-delete fence 在 3832–3864、3875–3909 已先执行；共享 list permit 和重新检查原字保留。本次不是重设计该门。
2. 已运行线程的 3914–3929 路径可直接 Handled；parent-owned V2 子线程在 3990–4033 仍通过既有 owner 分支处理。这些路径没有被改成强制调用新 helper。
3. 原 resume_running_thread 的 idle mismatch 分支在 4585–4591 可以先正常 shutdown、remove 和 finalize，再转冷恢复。因此“新错误阻止后续冷 Core 创建”不能扩大为“公共 resume 在报错前绝无生命周期动作、旧运行实例必定不变”。完整 running-thread 函数与前像逐字相同；该既有行为不是本次新增缺陷。

## 3. 四个真实临时数据库回归的能力与限度

新增 sibling 测试使用原 StateRuntime::init / upsert_thread / get_thread / close，没有伪造 store 返回值。SqliteConfig::new_for_testing 是公开普通构造；每个实际数据库位于独立 TempDir 内。StateRuntime::close 明确关闭 queue、memories、goals、logs 和主 pool。没有环境变量改写、删库、权限修改或网络故障注入。

四个声明测试分别检查：未配置 DB；正常缺行；真实持久记录及显式覆盖；正常 close 后错误。第三个测试遍历 Some(High) 和 None reasoning，先从真实库读出 expected，再与 helper 返回的完整 ThreadMetadata 比较；随后调用未修改的 merge，比较默认继承和显式 model/reasoning 优先级。第四个测试先取得同一已关闭库的直接 get_thread 错误，再核 helper 的 code/message/data 全部字段。

这是有意义的私有生产边界回归，并非“完整公共 resume 的同一数据库故障窗口”集成测试：公共入口可能先在原 hard-delete fence 读库时失败。测试也没有动态观测 config_manager 或 ThreadManager 从未被调用。上述停止顺序来自本次静态控制流阅读；实际 public API 回归范围仍由 ROOT 原 crate 门决定。正常成功路径显式 close；如测试中断/断言失败，本文不额外声称异步池关闭的完整保证。

## 4. 模块、依赖与原门

新测试采用根 AGENTS 要求的 #[cfg(test)] + 显式 #[path] sibling 私有模块。原 1583 行 thread_processor_tests.rs 全文身份不变，补丁未触碰它；其中 891–1055 的既有默认继承、模型/provider/reasoning 显式覆盖和缺值测试仍保留。生产 helper 是实际调用边界，同时供四个测试使用，没有新增公开测试 API。作者已说明在原大模块只净增 17 行是为避免无关移动恢复/owner 控制流。

Cargo.toml 已含全部使用的依赖与 Tokio 测试宏，BUILD.bazel 沿原 codex_rust_crate；defs.bzl 331 的 src/**/*.rs 与其原 unit-test 规则接入新 sibling。未新增 include_str!/include_bytes!/migrate 资源，没有依赖、features、Cargo.lock、MODULE.bazel.lock 或协议 schema 变更。本次不单独触发依赖变更的 bazel-lock-update 要求。固定 9b849 的前像身份不自动证明当前 main 相同。

GATE `255ed17aead6a0abfb04a3bea67fb9cd64741418` 保持：

- just fmt；
- just fix -p codex-app-server；
- just clippy -p codex-app-server；
- just test -p codex-app-server --test-threads=4。

原 justfile 88–93 经 NEXTEST_PROFILE=local 调用原 scripts/run-nextest.py；脚本最后仍执行 cargo nextest run --no-fail-fast 并传入原参数。没有改 deadline、retry、skip、测试分组。四测试的选择性命令只能诊断具体失败，不能代替完整 crate 门。ROOT 既有多变更 workspace 门不被此独立修复解除。

应用仍要求生产前像精确匹配且新路径不存在；若 fmt/fix 产生后像，ROOT 需保存并审读实际后像，再绑定实际门结果。本审阅没有发现需要先修改冻结候选才能进入这些原门的原因。

## 5. 普通文本验算与执行界限

独立普通文本验算共 669 项：作者 16 payload 的 bytes/SHA256/Git 身份；两目标全部 7 hunks 的逐字前向和反向重建；生产 31 增/14 删与新增测试 162 行；未改 merge、显式覆盖判据、hard-delete fence 和完整 running-thread 分支；唯一私有读定义与唯一 load-and-apply 调用；测试模块、目标清单及原门顺序。作者 verifier 未运行。一次元数据调用被新消息在 dispatch 前中断，随后分段正常完成，未产生失败项目执行。

T 的 Rust、SQLite、import、AST、编译、测试、H、process、模型、solver、工作树写入和 Git ref 操作均为 0；只正常取回/创建不可变 Git 文本及做文字/身份元数据检查。没有 F61 实际门通过声明，没有新增全仓覆盖信用。最终运行与发布仅由 ROOT 完成。
