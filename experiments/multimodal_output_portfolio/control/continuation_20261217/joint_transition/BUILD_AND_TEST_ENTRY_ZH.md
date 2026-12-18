# 真实 crate 构建范围与既有测试入口

本页只读固定 research581d80327ae75eeaaa6fc7c5e738666303814c2e 的真实配置与脚本，没有执行 Cargo、nextest、rustfmt、Bazel 或新测试框架。
这些来源原字已保存在 build_sources/；本包不修改它们。构建成功与实际编译图仍以之后正常 CI 为准，不能由静态依赖列表推定。

## 1. just test 实际走 Cargo/nextest

根 justfile（a215a76cf407ace9715bca39c20497014e7dd4dc）设置 working-directory=codex-rs，并经 scripts/just-shell.py 转发原参数。
Unix test recipe 设置 RUST_MIN_STACK=8388608、NEXTEST_PROFILE=local，然后调用 ../scripts/run-nextest.py；它不是 Bazel test 别名。
run-nextest.py（1ed63abe84267b320cbfb0123a70aac5507f4595）最终执行 cargo nextest run --no-fail-fast，并完整转发请求的 -p/targets/features。
对普通 scoped -p 请求，脚本先做 cargo metadata --no-deps --format-version=1，再将新 metadata 交给 nextest；它只是缩小 metadata 策略，不删减 Cargo 编译或所选 crate 测试。
图依赖过滤、workspace/all-features 等请求或相关配置会回到标准 metadata 路径；不应为了此增量传 --workspace 或 --all-features。
scripts/just-shell.py（bb2db6ebc4312a301ee39d2793fde16289d046d8）全文确认 Unix 下原样经 sh -cu 与 positional arguments 转发。

完整仓库上沿用既有命令：

~~~sh
just test -p codex-hepta-bellman-operator
just fmt --base <the-exact-commit-before-this-code-change>
~~~

上面第二条的尖括号必须换成真实 code-change 前基线提交；不是直接可运行的字面参数。
纯净 CI checkout 上，裸 just fmt 默认相对 HEAD 找本地修改，可能选到空集合。因此此处用仓库已提供的 --base，覆盖已提交的新三份 Rust 文件。
测试门是整个受影响 crate，不只筛选新增六例；格式执行应保存真实差分与返回，不以预先排版或只读源码代替。

## 2. 工具链与格式入口

codex-rs/rust-toolchain.toml（917d2492264a35bc9c0feaef41878d8825870866）固定 Rust 1.96.0，组件 clippy、rustfmt、rust-src；workspace edition=2024。
除该工具链外，正常入口需要 just、Python 与 cargo-nextest。当前本地 PATH 中 rustc/cargo/rustfmt/just 不存在，故本轮没有任何 Rust 工程执行结论。
scripts/format.py（4daa7e471c5ccb8b80ec8c7ebc47ddd187e1afbb）实际支持 --base、--check、--all；本页读其入口、changed_paths 与 Rust command 完整相关块。
--base 先解析为真实 commit，再取该 commit 到工作树的 tracked diff 加 untracked 文件；不只检查未提交改动。
Rust 文件各自从 owning Cargo.toml 获取 edition，以 owning crate 为 cwd 调 rustfmt，并设置 imports_granularity=Item,skip_children=true。
这使新的 lib.rs、joint_world_model.rs、joint_world_model_tests.rs 各自成为检查对象，不需改写源文件或制作简化替身 crate。
根 AGENTS 要求测试之后做 just fmt，且不直接运行 cargo test；本增量依此准备门，不改测试框架。

## 3. 已确认的本地依赖闭包

下表来自各 Cargo.toml 全文；只列正常本地 path 依赖，不将未解析的可选平台依赖说成实际已编译。

| crate | 正常本地 path 依赖 | Cargo.toml Git blob |
| --- | --- | --- |
| codex-hepta-bellman-operator | learning-ledger、types；自身 dev 另有 ed25519-dalek | 5231fed894f15b6e5ba6255523709067ea656e3d |
| codex-hepta-learning-ledger | intuition、memory-retrieval、types | ffa6b061fda885aabe867895814c98ff1b3f4092 |
| codex-hepta-intuition | types | cfd484b6e5365dfe3bd2a257ddb1685f8739f191 |
| codex-hepta-memory-retrieval | types、cognitive-types | 913ad075e730da2b3bbff7fcfa153c457141a944 |
| codex-hepta-cognitive-types | types | 4f30b1de2c5c7b6233b708a3f0a9786c1c65e1a6 |
| codex-hepta-types | 无本地 path 依赖；外部 sha2 | 753e54835f933be4bf647417b2fb4c90a5e55181 |

normal 外部依赖包括 sha2、ed25519-dalek、serde/derive 与 serde_json；由原 workspace 配置及 Cargo.lock 解析其真实版本和传递依赖。
ledger default=[]；其 qualification-ack-only-recovery 的 rustix、utils-path、same-file 为可选平台项，本补丁不启用。intuition 的原 default legacy-intuition-api 保持不变。
完整目标 crate 还会编译原 authenticated/dataset_bound/owner_terminal/learned/loaded/reference/world_model/work_control 等模块及原测试；不能只把新模块与三个 stub 类型放进孤立 crate 就称正常工程通过。
正常运行应使用完整原仓库 checkout：根 workspace manifest、原 Cargo.lock、继承配置、workspace 成员 manifests 与已声明 third_party patch 路径仍需真实存在。
codex-rs/Cargo.toml（7dce4790c11fdbfdf8ab858e47c93ab71f06c9f8）确含本地 third_party 和固定 git revisions 的 patches；本页没有声称只拷六个 crate 就获得完整可离线构建环境。
因此上表是已核实的正常本地源码依赖集合，不是本轮已经运行 Cargo 得到的完整特征/平台/registry 编译 DAG。

## 4. Bazel 兼容边界

原 operator BUILD.bazel（4b3e7d8e9783e8e89689c2e93019c1ac9fc412c1）仍调用 codex_rust_crate，没有显式排除新文件。
defs.bzl（2192bc6d945bf42bf02393d4d196ab0817760226）的实际相关块使用 src/**/*.rs glob，并据此构建库与 unit-test library，新增 sibling 模块无需单独列 srcs。
Bazel 该 target 的 unit_test_dependency_replacements 指向 ledger qualification-lib；它与正常 Cargo 入口是两套真实配置，不能把一个的静态定义当另一个的运行成功。
此补丁没有 include_str/include_bytes、build script、额外数据文件或新依赖，不触发 Cargo/lock/Bazel 配置改动；它也没有运行 Bazel。
既有 format-only workflow 未具备这次 Rust 编译/nextest 门，不得借用其通过状态。真实新 CI 的源码头、工具链、整个 crate 测试与非空格式范围需分别留证。
