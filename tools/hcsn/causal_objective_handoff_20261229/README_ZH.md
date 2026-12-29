# INT-02 的 ObjectiveStart 原件交接

## 结论与边界

**固定 robust 快照已经能把已认证、已发布的 ObjectiveSourceEnvelopeV1 对象交给规范调用提供方。** 传递的是宿主解码得到的结构化对象，随后在同一流程内复制到有预算限制的工作线程。没有从摘要重建对象。没有证据表明保留了原始 JSON 字节排列、重启后可从旧记录恢复原件或已在生产中接通所有权威输入。此次未改签名、准入、观察接口或生产路径。

| 快照 | hepta-agentd 树前缀 | 观察 |
|---|---|---|
| [旧离线来源 f49b329c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f49b329c57c5ac812d5a6dbf1a5c3675b64e538c/codex-rs/hepta-agentd) | adf289f0 | 交接时只传 RunStart 记录 |
| [主线 9198f5af](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9198f5afa9c35bb820e5c515b35ebae1a8277c2a/codex-rs/hepta-agentd) | adf289f0 | 与旧离线来源的整个 hepta-agentd 子树相同 |
| [robust f564ad39](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd) | fd6d8e4d | 有独立的借用对象与线程持有副本 |

三版的 Cargo.toml、Cargo.lock 字节相同。相对旧离线版，robust 的 codex-rs 下有 13 个一级目录变化，共 268 个新增或修改文件、11 个删除文件，未修改子项目 Cargo 清单。单独把原件交接文件搬到主线会遗漏调用接口、运行预算及其他依赖变化。本次只测 [版本记录](VERSIONS.json) 中的 robust 完整代码树。

## 实际调用路径

1. [objective_runtime.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/objective_runtime.rs) 第 187 行解码 source，第 250 行把同一个对象借给编译与发布过程。第 301 至 329 行读回持久记录并重新检查当前信任关系。成功编译分支第 363 至 373 行将 &source、宿主 profile、context、publication、record 和原 Prompt owner 交给 start_canonical_intelligence。旧版在第 359 行只传 &record。
2. [objective_canonical_input.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/objective_canonical_input.rs) 私有字段、受限构造器和只读 getter 区分原件与观察记录。to_owned_work 克隆已接收的结构化对象，Prompt owner 沿用同一 Arc。传给线程的结构化值保持相等，不承诺它们与原对象同一内存地址。
3. [state.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/state.rs) 第 666 至 706 行先验证宿主组合、当下记录与发布关系，再核对提供方返回的 envelope、profile、context 完整值。未完成配置时不会得到该交接的准入成功。
4. [intelligence_invocation_budget.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/intelligence_invocation_budget.rs) 第 215 至 222 行保留预算、创建拥有副本、在有界线程中借出只读视图。[intelligence_run_binding.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/intelligence_run_binding.rs) 中 Provider 可调用 build_published，PublishedCommitted 要求有原件并复核入参。普通 Committed 入口仍只接收身份与记录，兼容提供方的默认实现也不自动消费原件。
5. 独立的 objective_input.rs 在三个快照中同为 b5034668，观察记录只持有运行记录与相关发布信息。启动时缺少完整交接须等待已认证的重试。不可把这条观察路径、摘要或兼容实现当作已经取得原件。

[静态调用清单](CALLS.json) 在已核对树的 6,843 个 Rust 文件内按精确字面量检索。构造点和运行入口各一处。with_published_committed_intelligence_v1 的点调用只在启动测试中出现，直接的 objective_envelope() 读取在测试或测试夹具中。没有发现可据以声称生产消费闭合的调用方。字面检索无法排除宏展开、其他拼写或树外调用方。这里没有启动产品服务、安装新的 provider 或声称得到其他 owner 的材料。

## 定向验证

独立目录按公开 Git 对象新建，不复制 .git、不共享可写硬链接，不把离线旧目录额外的本地实验文件混入。按上游原件恢复 hepta-neuron/src/lib.rs 和 vendor/bubblewrap 的 LICENSE 到 COPYING 相对链接。编译前递归按 Git 树规则重算 [全部 10,633 个文件](TREE.json)，根标识为 `ab87d5f02570dba8c1ce3901ff7e3648a93699dc`。

[首次构建](FIRST.json) 在执行测试前退出 101。hepta-fleet/src/module_catalog.rs 第 15 行通过 include_str! 读取树外的 docs/modules/MODULES.json。已用同一 robust 提交的 [原始登记表](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/docs/modules/MODULES.json) 还原原布局，核对 [60,117 字节和 Git 标识](DEPENDENCY.json)。未改 Rust、Cargo 配置、锁文件或登记表内容。

使用 Rust 和 Cargo 1.96.0，独立目标目录，单线程仅执行 [上游原有三项回归](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f564ad396e3142fa306b6a40305c6c24b33f539d/codex-rs/hepta-agentd/src/objective_canonical_input_tests.rs)。**复跑三项全部通过，退出码 0**。含依赖等待、构建与测试用时 602.64 秒。测试编译有未使用项等警告。[回执](TEST.json) 记录原命令、退出值、测试名及输出摘要。

- 在隔离测试环境走实际控制套接字、已认证请求、日志发布与读回，检查接收的 envelope 等于请求经解码的原件。相同请求重试保持日志不变，缺少其他所有方时仍然拒绝运行。
- 检查只安装半套组合及没有宿主的生产配置仍关闭。
- 对调用提供方返回的 envelope、profile、context 分别替换，三种情况均应在 runner 前拒绝。

三项使用上游隔离夹具。只有原件传递的代码和拒绝条件得到定向验证，没有新增生产身份、生产运行或完整主线联调。

## 复查

```bash
sha256sum -c SHA256SUMS
python3 -B verify.py
python3 -B verify.py --repository "$LOCAL_REPO" --tree "$CLEAN_ROBUST_CODEX_RS"
```

可选的仓库比对需要同时保有三次提交的完整 Git 对象。--tree 需要纯净的 robust codex-rs 目录，同级 docs/modules/MODULES.json 须来自同一提交，编译产物放在目录外。核验脚本不会启动 Cargo。重跑 Rust 测试需另行准备工具链和已有的离线依赖，保留同提交的 docs/modules/MODULES.json，在已核实的 robust codex-rs 内执行。

```bash
CARGO_TARGET_DIR="$NEW_TARGET" CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=4 \
CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0 \
cargo +1.96.0 test --offline --locked -p codex-hepta-agentd --lib canonical_objective_handoff_ -- --test-threads=1
```
