# learned_strict 已有直接资格的源码闭包复用

本次为只读证据接合，没有新 H、Rust/Python 候选入口、编译、测试或 ref 修改。

## 结论

无需再次应用修复，也无需因新研究文档提交而重跑这两项同语义回归。f607 原树已含 learned_strict.rs 的 Git blob c47fac7254716803f5da2f74bae8b3e10199fb83（7362 B / SHA256 14b2e8a07f09e52839ca3fa76f374c830aae98af7a1bc9f51e53aae8dc0868d8）。原 TEST 同时选择 codex-hepta-ndu 与 codex-hepta-bellman-operator，完整原 stderr 中直接出现两项 PASS：cancelled_duplicate_plan 0.008 s、oversized_duplicate_plan 0.071 s。不是以依赖编译代替单元测试。

原 TEST 为 desktop/1a2bcece93a-49c7-91bc，454 passed、1 skipped；16 页原 hex 从 0 连续覆盖到 258547 B，与完整 stderr 精确相等，原 H0、full、durable、无截断、双 EOF。--success-output final 再输出的相同 PASS 行不计成第二次运行。

原 source 15b1f651c176aaae4da6250fc742ee91a2ca953c 的 52 Rust overlay 只改 Bellman 的 joint_world_model.rs、lib.rs、新 borrowed_tests；strict 模块及其回归从 f607 完整原树继承。source 原 TEST/FIX request 分别与实际 H 原件逐字相同。后继 FIX H0，仅报告一处 NDU 测试 autofix。首次 FMT 因 Ruff 缺失 H1，原失败保留；最终独立工具 payload 核验后 FMT v3 H0，显式 UV_NO_SYNC=1/UV_OFFLINE=1，依赖核验来自独立 PRECHECK，不冒称 frozen 又同步成功。最终 FMT 无新源码变化，先前 17 件格式变化照实保留。没有 FIX/FMT 后 TEST。

## 当前闭包身份

合格 52 发布头 33253e4cf8b514ec2971be195dee1586e09a8f14 与当前研究头 c494bc20b96e678a66015c10c4e71e762337fe31 的整个 Bellman crate tree 都是 178eabb7c91f29794bef2131f515d2a60ceed714，src 都是 3ca4acf0ed6fd2ad4dbc430b40d4b9c09cdf30b2。六个本地包 Bellman→learning-ledger→intuition/memory-retrieval→cognitive-types/types 的完整目录身份相同；manifest 已逐件读出依赖。可选 utils 路径亦同。Cargo.toml/lock、rust-toolchain、.cargo/.config、third_party 均同。

codex-rs 166 个直接成员仅 NDU、neuron、v8-poc 三子树不同；它们不在这个 Bellman 本地依赖闭包内。本结论不把原 454 用例转记为当前已扩展 NDU、neuron 或整个 workspace 的新资格，也不宣称相同运行机器现仍可用。

原发布 journal 8e316da6a724941be852e8fd55764c3aa0c8cdcd 记录 f607 + 55 个最终文件、36 次小提交和末尾 ref 回读；最终 tree 5ff42af09d42f1782e186685f272ae8df40e22a7。其 Root 原最终 capture/正反 patch 审阅作为既有接纳引用，不伪称本次又重新执行捕获。当前 API 目录/树原响应保留。

## 边界

本次 233 项是保存字节、请求、分页、终态和 Git 闭包检查，不是新增科学测试。完整旧 TEST、FIX/FMT 失败、最终 PRECHECK/FMT 与 source bundle 均保留 immutable 原身份；附件给出原始源码 freeze、实际日志、终态、所有来源 pin。之前 52 qualification 中的历史失败不改判。AGENTS 与正常门条件沿 076b279d6b82c9dd6c9c9fecaf8c48cc99805561 原全文审阅材料；此处不提出新的执行门。
