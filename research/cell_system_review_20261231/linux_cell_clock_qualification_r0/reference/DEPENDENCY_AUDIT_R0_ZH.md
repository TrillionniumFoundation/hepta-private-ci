# clock4 依赖与构建入口审计 R0

本记录限定于 dcf5832b31b24b0d8463a5d5b29901f5515d0f44 的完整保存源和四候选，0 Cargo/Rust/build-script/HIA 执行。两个已完成 Python 读取器只解析保存的 TOML/lock。

1. 201 manifest fixed-point：152本地、169外部直接名、1750边、缺失0；锁上近似1534→1091包/3809边，无V8/deno/hia-native标记。两个实际原结果保留source_commit=f935，另外的逐字迁移记录证明新dcf的同输入关系，不改写原结果。
2. dcf完整codex tree 13,562项未截断，225个Cargo.toml。额外24份全部Git blob读回；其中3 fuzz不在该root，第三方patch原件另纳清单。旧fixed-point未解析这些patch为local crate，因此不能将152冒称全部本地patched crate；锁图按全部锁边覆盖其包依赖，实际Cargo图仍为执行前准入。
3. 20个树内build.rs全部逐字读取并pin；不能把manifest没有codex-utils-hia-native等同没有HIA源码。九个可达普通build脚本include共享cargo_build.rs，完整link_native在CARGO_FEATURE_HIA_NATIVE缺失时先返回。该特性不在保存闭包；实际环境必须排除注入，解析输出仍须复核。
4. code-mode-protocol的build.rs实际生成protoc Rust；third_party/starlark会调用rustc --version，rmcp的build.rs对.git/.githooks存在有条件git config。应保存其源并在隔离checkout/环境下运行，不将这些普通构建子进程计为应用model/owner调用。bwrap不在静态root闭包；若实际解析带入，必须对libcap/编译源做新准入，不能设置CODEX_SKIP_BWRAP_BUILD掩盖。
5. host no-default+linux-cell-clock只添加rustix/time。host默认额外Agentd production-cognitive-write为空feature，这与普通库的编译资格可以分层，不启动owner。HIA/gaussian features一概不选。
6. Cargo.lock、AGENTS、Rust1.96、justfile均逐字核对。根与codex-rs/.cargo/config固定，Linux没有隐藏RUSTFLAGS；根配置只给SQLite FDATASYNC编译flag。完整环境仍需保留实际外部变量。
7. scripts/run-nextest.py是正式justtest原入口，会在条件允许时使用graph-free metadata；该优化不证明完整依赖闭包。计划先独立cargo tree实际图，再将完整原nextestlist与ELF关联。
8. Bazel9.2.0由.bazelversion固定，Cargo.toml feature变化仍要求bazel mod deps update/error。只检查锁，不等于Bazel feature编译；新的两个Rust文件由原BUILDglob接入。

实际已执行静态脚本的本地文件各比原构造字符串多一个尾LF；本交付以读取执行文件后的9631B/0ac8dec195a412a37abf7a1ac2ad06ca9ee1bbbd059f8e788cb84a723562eca5与3095B/910fef861a5217985ddfe651da77db49bd14588612c5ee15006c41f8fc4a01ac为准确源身份。没有改写源或重跑；原构造字符串和原tool回执保留，不能把未带尾LF的预测hash称执行hash。

下一步是主审方案和冻结有界控制，不是靠这份静态上近似跳过真实Cargo/OS测试。