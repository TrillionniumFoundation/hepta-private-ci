# Numeric 工程门独立窄审

结论：PASS_STATIC_FOR_ROOT_SINGLE_ENGINEERING_EVENT。本范围未发现阻断；没有执行候选、AST、Rust、测试、区间计算或 H，也没有写 tree、commit、ref。

## 固定身份

| 原件 | Git blob | bytes | SHA256 |
|---|---|---:|---|
| run_owner_numeric_ci.py | 1c230e8b0834375f8c9a309b003b90e2ea329cf5 | 25186 | 0a1276628763b8492238ed7e7ad75bf1e3f93e23bb6ec55314572b267f23d33a |
| ndu-owner-numeric-engineering.yml | cc37b8854c586aa5d426f894b01f1f78f768a9f8 | 4608 | d76c6876b3aca49cfa0d45548bf80d50ff86ff0c963a4f8250a6bed2b6bfcdef |
| RUN_ACTIONS.json | 1f70e8bded68dddcb587cbb8f496a8fbfaa4cf51 | 9074 | b32fe41a2d910401ac6d4b5b9ffa1e8949dc8057e4d6c729bddf4c58a73f6710 |
| SOURCE_PIN_OBSERVATIONS.json | 95cf460fac061c0b4a0fad3b49628eac63f6e686 | 6872 | 6b9a716a9ffabcaa400912836b95f12282498bd5a6e662a84d7c9814f7301018 |

已全文读 helper 354 行、workflow 113 行、RUN 227 行、ROOT pin observation 199 行及旧成功 helper 的候选差分。
已另从 Git 读取原成功 owner helper ebc2f220ab1c1df7d21bfd4be126a7afc4a8a8a9。
最终 helper 对本地 draft 只增加两处真实 source/tree 绑定，以及 artifact scope 对 numeric 原件的明示；未改变候选算法。
上述所有本地文件均重新计算原 bytes、SHA256 和 Git blob identity；两工程 pin 与实际文件完全一致。

## 源与真实工程流程

SOURCE=2bc2d45fb1d138c76a51160e2e8d8b911242f66b；TREE=47eaea665f2917afa2353f642ddc8a6366f343d9；BASE=9f5538c6c9cde5299f5b08eb1cde040168e143a7。
32 个 source tuple 合计 635714 bytes；32 条 ROOT 原观察的 path/expected/actual 与 RUN 一一对应，8 个 changed_rust 唯一且均在 pin 集。
此项核对是读取 ROOT 已完成的实际 fetch 观察并比对；本 peer 没有另外冒称重新 fetch 全 32 件源。

workflow checkout 固定科学 SOURCE；engineering checkout 绑定实际 push event SHA，二者分离并分别保存。
保留全 codex-rs、scripts、根 .cargo 所需 workspace；运行时查真 HEAD/tree、BASE 祖先和距离 1，完整 tree NUL diff 精确核八 Rust 变更及 omitted-owner 门。
固定 Rust 1.96.0、CPython 3.12.16、just 1.51.0、nextest 0.9.143；工具实际路径/版本和环境原件保留，RUSTC 显式绑定。
只有一次 just test --locked -p codex-hepta-bellman-operator --success-output immediate。
随后真实 just fix -p codex-hepta-bellman-operator，再 just fmt --base 固定 BASE；没有 post-fix/post-fmt 重测。
before/after-test 必须真实 clean 与 pinned bytes 不变；fix/fmt 允许的脏源仍仅本 crate/src 的 Rust，全部原 source、阶段副本与 binary full-index patch 保存供另审。

## 数值原件收件门

JUnit 取 workspace/codex-rs/target/nextest/local/junit.xml，测试前拒绝旧 XML。
要求实际 64 testcase 且均无 failure/error/skipped；十个指定 leaf 各恰好一项，保留原 name/classname 等属性。
仓库 nextest retry 配置不变；最终通过不证明全部测试首次尝试通过。失败和重试必须按原日志/JUnit继续读。

numeric 收件只读本次 just_test 的两条原输出流，没有重跑 Rust 或重算区间。
要求恰好六条 marker 原 JSON，eta bits 三种 × action hex 两种唯一完整、schema/fixture_only 正确，原 input_json_hex 的 SHA256 一致。
每条保留原流路径、行号、marker 原 byte offset、完整原行与抽取 payload 身份，JSONL 保留 payload 原字节加换行；未重新序列化科学数值。
重复、缺行、坏 JSON、坏原输入 SHA 或额外 marker 都使门失败；原 stdout/stderr 仍在日志中。
strict_interval_checked=false 与 production_numeric_bound_modified=false 明示；此步骤只验收原件及工程测试，不替代独立区间 receiver 或总体研究接受。
最终 gate_passed 还要求测试/源不变/fix/fmt/最终快照/允许范围/numeric 收件/JUnit/无错误/组清空全部成立。

## 资源、原件与未执行边界

原 command deadline 2040 秒、test 1200、fix 600、fmt 120、cleanup 2、最终观察窗口 90 保留；外层 step 36 分钟、job 45 分钟。
这是命令准入窗口与正常最终记录的边界，不能改称物理 memory 或聚合 CPU 配额；源已明确不作此主张。
清组 finally 保留 unsafe_group；未确认清组就停止后续 Git 命令；权限/超时/错误保留原回执。
日志、五阶段源与 patch、JUnit、numeric JSONL/位置表进入 manifest；外层 outcomes 和失败仍由 always 上传。
平台硬取消仍可能阻止完整最终回执或 artifact 上传；只有实际收回且核验才能宣布完成。
production_authority=false、scientific_trial=false、postprocessed_content_tested=false 均保留。
本 peer 只准许 ROOT 按既定一次新工程事件验证，不继承旧 run 成功，也不宣称本次 test/fix/fmt 已发生。
