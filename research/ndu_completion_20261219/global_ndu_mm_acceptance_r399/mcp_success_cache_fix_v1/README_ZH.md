# Executor 插件元数据：失败加载保持可重读

SOURCE_ONLY，固定生产父5425929c115f710c4e4b8f2662a6fb856a4b10a6。两件Rust：executor_plugin.rs的成功发布条件、新tests/executor_plugin_metadata_retry.rs四个真实contributor/文件回归。211 additions + 4 deletions = 215 changed lines。AST、Cargo/Rust、测试、fix/fmt、H、CI、普通ref均0。

## 问题与最小语义

manifest成功后，两个load的Err原本被日志后转空Vec，仍缓存Some(metadata)直到thread_store销毁。resolve Err原本不缓存，问题仅在组件失败。真实appserver注册此contributor；Session有完整磁盘读权限且ExecutorCapabilityDiscovery关闭时走fallback；手动refresh仍复用同一thread_store。

两Result被消费之前记录cacheable=servers.is_ok() && connector_declarations.is_ok()；仅最终cache.push由此控制。日志与本次成功siblings贡献均保留。原Mutex内doublecheck不动：并发已有成功项优先；没有锁跨await、新task、retryloop、timeout、权限或费用变化。
None解析结果、两个Ok的空配置、default .mcp.json NotFound的成功空都仍冻结。个别server错误伴合法siblings的成功parse outcome不改变。

失败组合下次正常贡献会重新读取，成功siblings也会在完整冻结前重新观察；不声明多文件事务或共同磁盘generation。完整成功后按原thread生命周期冻结。snapshot分支及其recovered_discovery不变。

## 四个辨别性集成回归（UNRUN）

1. 显式servers.json首次NotFound、apps成功：原完整Snapshot保apps；补正常MCP文件，同一registry/thread_store第二次得到MCP+apps。旧代码仍无MCP。
2. apps.json首次真实坏JSON、MCP成功：恢复文件后同一store得到connector id。旧代码仍无apps。
3. 未声明MCP且默认文件不存在是成功空；后来写入.mcp.json仍回原空Snapshot，保护合法负cache。
4. 两组件首次均成功，再替换两个合法文件仍回完整原Snapshot，保护原冻结语义。

Fixture调用生产install_executor_plugins和真实McpServerContributor/provider/parser；用原EnvironmentManager::default_for_tests及真实temp目录，不造cache算法替身。每个fixture复用同一thread_init/store/root，前一次await完毕再写文件，无sleep或交错假设。Snapshot对全部selected贡献的server名/command与package id/connector id作deep equality。
不启动MCP进程、模型或HTTP；这是实际contributor+文件边界回归，不是外部服务执行证明。无全局环境变量修改。

## 源与构建合同

before、原356行integration回归、Cargo/AGENTS/锁/工具链/justfile/nextest/defs完整保留。原集成文件不改；新测试当前ref404。包名codex-mcp-extension。没有新依赖/schema/protocol/compile_data。
Cargo自动发现tests/*.rs；原ext/mcp BUILD调用codex_rust_crate，defs.bzl:605–714建立对应integration目标。
最初误查codex-rs/extension-api/src/lib.rs返回404；workspace Cargo明确实际ext/extension-api后读取正确registry/lib，保原404而不称编译失败。真实build返回ExtensionRegistry<Config>，新Fixture据此使用。

root最终普通提交后固定完整tree/锁，在正常just test --locked -p codex-mcp-extension运行。组合core等变更则保原全套TEST义务，全部必要TEST后scopedFIX/FMT；不借旧PASS、不改filters/retry/features/安全设置。执行请求与物理资格由root统一。未运行的四fixture不称通过。
