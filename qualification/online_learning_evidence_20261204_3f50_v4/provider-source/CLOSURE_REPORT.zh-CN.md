# 全 workspace 原门输入补全：固定主干正文与已存在增量分开

状态：**SOURCE PLAN / 未物化到候选、未运行 Cargo、未运行任何测试**。

## 可执行补集

以固定 main `494689d10dde0883f9140b9ed6c42f1c97833fac`（tree `33e293f02f9cceb339ffeb8aea77832d1cd924f5`）补 16 个原 workspace 包的 **183 路径、1,880,938 字节**。另带完整 `codex-rs/vendor/bubblewrap` **50 路径、389,656 字节**，总计 **233 路径、2,270,594 字节**。这些路径全部不在准备时观察到的 10034 表内；若该父源重新核定不变，组合应为 **10267 路径**。

`FINAL_SOURCE_ADDITIONS.json` 逐路径列固定 mode / Git blob / size / SHA256 / 可复用实体或固定 API 原件。它允许独立新阶段复制时再次核验，**不允许覆盖既有 10034 或把整树称作 main494**。

| 原包根 | 缺失路径 | 缺失字节 |
|---|---:|---:|
| `codex-rs/build-info` | 2 | 4434 |
| `codex-rs/bwrap` | 2 | 1655 |
| `codex-rs/core-api` | 1 | 119 |
| `codex-rs/hepta-authbus-p1-3-qualification` | 2 | 1408 |
| `codex-rs/hepta-bao-adapter` | 15 | 144482 |
| `codex-rs/hepta-compact-engine` | 4 | 31073 |
| `codex-rs/hepta-compiled-use` | 4 | 22653 |
| `codex-rs/hepta-inferd` | 3 | 3191 |
| `codex-rs/hepta-matrix-sdk` | 26 | 232947 |
| `codex-rs/hepta-matrix-store` | 26 | 423694 |
| `codex-rs/hepta-matrixd` | 20 | 372675 |
| `codex-rs/hepta-operator-acceptance` | 29 | 325380 |
| `codex-rs/hepta-shadow-qualification` | 44 | 315957 |
| `codex-rs/thread-manager-sample` | 2 | 657 |
| `codex-rs/utils/readiness` | 1 | 127 |
| `codex-rs/v8-poc` | 2 | 486 |

183 路径中的 179 已在旧 publication 源读回为精确 fixed-main body；4 个不同版本已从固定 Git commit 取回并重算 Git blob，保存在 `fixed-four/`。旧源码不替代主干，仅匹配的真实字节可复用。237 个所选包内路径共读取 2,587,507 字节；233 匹配，4 不同。4 个新正确 body 合计 68,056 字节。扫描没有执行或导入项目代码。

## 跨目录嵌入与实际构建

原 `codex-rs/bwrap/build.rs` 的 Linux 路径编译 `../vendor/bubblewrap/{bubblewrap,bind-mount,network,utils}.c`。四 C 文件的引号 include 闭包为 `utils.h`、`network.h`、`bind-mount.h`，共 **7 文件、169,224 字节**；`config.h` 仍由原 build.rs 在 OUT_DIR 生成，不造替代 fixture。完整 vendor50 是小而明确的保守输入上界，不能说全部 50 都参与当前 C 编译。原 libcap/pkg-config、C 编译器与环境覆盖门仍须由原构建验证，不设 CODEX_SKIP_BWRAP_BUILD。

vendor50 已实际逐 mode/blob 匹配。**唯一 symlink** 是 `LICENSE`：Git mode `120000`，目标字节 `COPYING`（7 字节）；`COPYING` 的真实 regular body 单独绑定。复制或校验必须读链接字节并约束它到该同目录文件，不能跟随后冒称 regular，也不能忽略任意链接。

16 包中的 `include!` / `include_str!` / `include_bytes!` 发现 14 个字面调用、11 个不同目标，全部在原已存在范围或本次完整包根：Matrix 的真实 SQL 迁移、SDK 实现、shadow oracle fixture 都在清单。`LITERAL_INCLUDE_CLOSURE.json` 列每个源位置与精确目标。其余文件 I/O 是原 temporary owner、显式 runtime 参数或带 feature 的 real_synapse 环境；没有把这些动态输入伪称静态证明。

重新核对前次动态项：TUI 的 10 个 `frames_for!` 参数 × 36 帧共 360 个固定文件，skills include_dir 对应 59 个样例文件，都已在观察表且与 fixed-main OID 一致；Fleet 的 `docs/modules/MODULES.json` 也已在当前表。CLI hepta 源中两处旧 regex 命中是测试字符串里的 `include!`，真正 `main_impl.rs` 包内目标已存在。

## 成员、依赖与未选 4 包

**190 是显式 members 数，不是实测 Cargo workspace 成员数。** 219 TOML 中 218 有 package，按声明的 path 边继续展开，静态得到 196 个成员路径，新增的 6 个隐式包均已有完整实现。依据是 Cargo `rust-1.96.0` 官方 `src/cargo/core/workspace.rs` 的 `find_members` / `find_path_deps`（Git blob `357381cf82263a9762083c90edb296c94d121f3e`）；其遍历 manifest 的 path dependencies，patch 的解析另在 root_patch。这仍不冒充一次实际 `cargo metadata`。

全 target / optional / normal-build-dev 声明及锁图的保守 source union 为 **213 个 local roots**；已有 198 个完整根保留，本次补 16 个，所得物理上界 214 还含未被此锁图选中的 imbl，不删除它。原 191-local 三根实测图仅是之前 scope，不替代全 workspace。

三 fuzz 包有各自 workspace，无其他 219 manifest 入边，原锁无相应包，原 workspace test 不新增这些独立 fuzz 执行。旧 `matrix-sdk-sqlite-0.18.0` 无入边且不在当前锁；真正主干 Cargo.toml 本来就 patch **0.19.1**，其 77 个路径已完整存在，因此不补旧 0.18。两个当前 manifest 增量仅增加现有 Contracts/Paths/Memory 边，按实际候选锁重算得到相同额外16根；其 body 身份单独保全于 `candidate-manifests/`。

zip/starlark patch 的自有单元测试不是声明的 workspace path 成员。前次扫描记录的 vendor 自有缺失 test assets 不据此擅自创造或下载；原 workspace 解析/测试选择仍由唯一 runner 执行并保留真实结果。

## 身份与失败界限

完整主干 tree（13096 条含树节点，11575 blob）从原保全元数据读回，与本地真实 Git `ls-tree` 的全部 blob mode/OID 逐项一致；219 manifest mode/OID/size 均与同一 tree 一致。`METADATA_INPUTS.json.gz` 为原 tree 与 manifest model 的无损包，SHA256 `ddaa34265c88c432dd5189e24534d3a1c4fbe640732580ee2ae41507babcd507`。完整 main 元数据可读不等于所有 main 源码已语义审计。

保留一次只读 process_read 的 SSH255、一次辅助引用提取 regex 编写错误及更正后 V2 原件；它们不是 Rust 或项目测试失败。试图逐 e3b 整树枚举遇本地缺失 tree `fb704980cd44f75d0add841e68aee1002bf43633`，未补 fetch、未据此伪称 e3b 全部对象可读。当前表的 157 个非 main 路径一律原样保留；e3b 与 provider 的既有源资格由先前各自凭据承担。

本阶段未改源、未复制 target、未执行 Cargo/format/tests/native/model。下一步为原授权的独立 source preparation，重新核原父输入和新233路径，再交唯一 runner 原全门；本文件不豁免任何 gate。
