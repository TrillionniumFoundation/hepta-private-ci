# 适用规则与正常构建边界

固定根 AGENTS.md：Git `faa57cc0db48123e1011f1eb47692cd3bbbcfc3a`，已完整读取 322 行。固定全树中没有 qualification 或本 crate 的下级 AGENTS。源码路径在独立 reference workspace，非 codex-rs 主 workspace 成员；这里仍按根规则采用 just fmt / just test，不从旧 CI 的 cargo test 字符串推导新例外。

- 新 unit 模块放在 sibling `generation_delta_tests.rs`，显式 #[path] 接入，符合 AGENTS 120 与 169–178 行；原 14 个 inline tests 不搬动。
- 393 增、7 删共 400 changed lines；未增加 public API、权限、环境修改或外部依赖。新测试采用本 standalone crate 已有 std assert_eq/expect 方式；没有为 pretty_assertions 扩大依赖/锁范围。
- Cargo.toml 的 [workspace] 是独立工作区边界，edition=2024，lib path=src/lib.rs、doctest=false，依赖路径 ../../codex-rs/hepta-cognitive-types。完整 Cargo.lock 保持 `0bca7785bf1abdbf3f9011f8d7ab411a6119ee64`，不增加 Bazel lock 更新任务；若 ROOT 实际门引入依赖变化，必须按原 AGENTS 37–39 重新执行原锁门并归档。
- 固定清单不存在 qualification/hnmf-reference/BUILD.bazel，因此不能虚构本 crate 的 Bazel test target。lib 的 cfg(test) path 声明直接把新文件纳入该 standalone crate 的测试编译。
- justfile 的工作目录是 codex-rs；所以 GATE.json 中 just fix/clippy/test 的 manifest 为 ../qualification/hnmf-reference/Cargo.toml。不指定 manifest 的 just test -p hepta-hnmf-reference 会错误指向主 workspace。
- standalone workspace 自身没有本包新增的 nextest profile；GATE.json 显式读取原 codex-rs/.config/nextest.toml，继续 local profile、no-fail-fast、原重试与 deadline，仅把线程数对应到四 CPU 资源。任何原生配置准入失败都应保留，不能删除门禁以变成成功。
- scripts/format.py 262–343 按目标祖先 Cargo.toml 选择 edition 和工作目录；new sibling 要作为实际变更文件被原 formatter 枚举。实际 fmt/fix 可能调整排版，ROOT 需归档真实 postimage；本静态字节不宣称 rustfmt 已通过。

原 workflow Git `178e47acc1f35b21bda334345f71e95e784481d3` 全文保留。其 reference Clippy 已有三项 legacy exemptions；GATE.json 原样列出，没有新增。workflow 的 20 分钟上限只是原总门预算来源，不是本代理测得的编译时长。

本包未运行任何原 gate。只执行纯文本 patch 正反核验，原 metadata v1 的 whitespace parser 失败与修正后 v2 的 629 checks 同时保留。
