# C1 三包同树复验 · 571 通过、37 跳过

**[已验证]** 受控私仓联合树 92e944589ce1ff2162bd81bc3e4f4a70a2972697 上，一次 `just test` 实际执行 571 项，全部通过，另跳过 37 项。原生命令和外层作业均退出 0。571 条 PASS 的序号从 1 连续到 571，以“测试二进制 + 完整测试名”为键，无重复。分支回读提交为 99b1e9ea3e9a7730b310d6b9faa12e34166064a9，父提交为冻结主线 26b5b860643ba82f8ce475b364257d4a92e355b2。

| 包 | 库测试 PASS | 其他 PASS | 合计 |
|---|---:|---:|---:|
| codex-hepta-agentd | 286 | 61 | 347 |
| codex-hepta-bellman-operator | 65 | 0 | 65 |
| codex-hepta-ndu | 159 | 0 | 159 |
| 合计 | 510 | 61 | 571 |

Nextest 报告 32 个二进制，实际 PASS 行覆盖 27 个二进制。测试阶段 182.071 秒，前面的 test profile 构建显示 7 分 35 秒。这些时间不能代表训练、推理或链吞吐量。日志仍有 99 行以 `warning:` 开头，其中含 16 条 crate 汇总与 40 条弃用警告，不按 99 个独立问题统计。此证据不证明 lint、Bazel、整库、真实用户采用或模型有效性。

## 1. 提交与命令

s197current 读取 193 已知树和 22,708 项跟踪输入。此次增加或修改的 133 项来自 experiments、research、tools。独立从 26b5b860 应用发布清单的 97 个叶对象，其中 49 个为新增，也能重建同一棵 22,838 项联合树。与 193 相同的 codex-rs 子树为 f78f51839ef09909ea9c406102a9081386d32ed5。原 C1 发布的九份文件与联合树中的八份完全相同，hepta-agentd/src/lib.rs 合入了已有 retained_selection 导出。目录见证可复算提交所列树与 25 项输入的 Git 标识。外层预检负责逐个检验 22,838 项工作区内容，包内没有全部源码或完整提交对象。

先按真实命令构建 codex 夹具，再在 codex-rs 执行三包命令。下列命令仅说明复现条件，离线核验程序不会调用它们。

```sh
cargo +1.96.0 build --locked --offline -j 2 -p codex-cli --bin codex
just test --locked -p codex-hepta-ndu -p codex-hepta-bellman-operator -p codex-hepta-agentd
```

- 记录为 Cargo 1.96.0、just 1.58.0、cargo-nextest 0.9.154。使用同一离线 CARGO_HOME 和独立 target，2 个编译作业，Nextest 并发 2。实际配方是 local profile 和 RUST_MIN_STACK=8388608。codex 为 563,915,296 字节，SHA-256 为 9a91a0bf0a1963bc5ae9405faa93769c33ac854acaeafaa433ea4f5dda700da3。记录证明预装与前后身份一致，不能单凭这个摘要证明每个子进程如何选择可执行文件。
- s198full 的前后预检均为 6,216 字节，SHA-256 为 53b62aded32314c64c149b6b25c996ef1fbbaf98414e4cec322ca4ae2e3504a9。预检报告内的 executed_tests=0 仅说明预检没有运行 Rust。测试终态另由原生返回码及 Nextest 逐条记录核对。三项 Chain 依赖解析到 878b8f9bbdd03b642ff9745283126232fa83210e。本轮没有执行 Chain 共识验证。
- s205collect 在本地核对原始 143,233 字节日志和 SHA-256 8f639027435817f396a9d212054be2b9397cb65bf8ccbd53c864d9a868c7ea3a 后，替换 152 处家目录为 `<HOME>`。包内可独立核对 142,169 字节脱敏原文，SHA-256 为 3e435dd9907ed1b41d82b4b1cedb08d20ee6b89f67093b8e02acbcc5f6d667b3。原始字节数与摘要以运行器、采集器回执交叉核对，未还原私人路径。

## 2. 与既有记录的对应

原 C1 资格记录第一次退出 101，无完整测试汇总。第二次退出 100，553 项中通过 550 项、3 项缺少 codex 夹具、6 项跳过。补齐夹具后定向 3/3，随后 fix 和 fmt，原批次没有重跑格式化后的全部代码。九份文件中有六份的原测试候选与最终发布字节不同。保留上述历史失败。此次 571 项属于后续明确标识的联合树。

| 旧 8838165a 的库测试筛选 | 按原包名、完整测试名确认 PASS | 说明 |
|---|---:|---|
| agentd / research_joint_portfolio | 7/7 | 组合研究模块 |
| agentd / retained_selection | 4/4 | 已保存选择的读取约束 |
| bellman-operator / joint_ | 22/22 | 含 dataset_bound 1、joint_action_table 7、joint_entropic 8 和 joint_world_model 6 |
| ndu / modality_portfolio | 6/6 | 组合 3 与协议 3 |

39 个测试身份均在 571 项内，不能再相加。八个对应的测试源码叶对象从 883 到本树保持相同。具体 PASS 序号、历史源码路径及行号见 verified.json 的 history_overlap。旧记录的三个 capture 测试目标在本树有 1、3、1 共 5 个 PASS。原资格摘要没有列出 3 个旧用例的完整名字，且两个测试目标文件相较原主线已变更，不能据此断定五项都是原三项的逐条重跑。B04 的两个普通和两个撤回集成用例在本次 PASS 序号 289、290、291、293。第 193 轮双重撤销专用场景另有独立回执，未列入本次 PASS。

## 3. 跳过项和后续清单

原日志报告 37 项跳过，没有逐一列名。s205collect 采集时，debug/deps 中按采集器条件计数的可执行文件为 0。s205roster 也记录 existing 0 True，即原 codex 仍在，deps 可执行文件为 0。随后在相同输入树上重新构建并执行 nextest list。此命令仅枚举，不新增通过次数。其 32 个二进制摘要属于列清单时的产物，不能替代实际测试轮二进制的摘要。

后续清单记录 608 项，571 项标注为匹配，均与先前 571 条 PASS 的“二进制 + 完整测试名”集合相等，双向差集为空。另有 37 项被标注为 ignored，均属 agentd。按此清单，agentd 总计 384 项，另外两包合计 224 项。32 个二进制中有 5 个 NDU bin 无用例，对应另外 27 个二进制的 PASS 范围。尤其是 ndu-modality-portfolio 二进制本身没有用例，6 个相关库测试通过不能替代该 CLI 的业务运行。

| 事后清单的 agentd 套件 | ignored |
|---|---:|
| b04_ordinary | 27 |
| cognitive_product_e2e | 4 |
| agentd 库内 PenDigits | 2 |
| b04_withdraw | 1 |
| native_terminal_capture_durable_driver | 1 |
| optional_module_restart | 1 |
| terminal_cell_owner | 1 |

名单详见 verified.json 的 later_inventory.ignored_names_in_later_list。第 193 轮专用双撤销测试在这里为 ignored。第 199 轮新测试当时尚未加入。以上分配来自事后重建清单，原日志本身无法直接证明跳过的 37 项各自是哪一项。

## 4. 离线复算

Python 3.10 及以上，仅标准库，无须项目检出、Rust、模型或网络。解开后直接在本目录运行以下命令。

```sh
sha256sum -c SHA256SUMS
python3 -IBO verify.py --check
python3 -IBO tests.py
python3 -IBO verify.py --list
```

- exact.zb64 保存预检及逐行脱敏日志，inventory.zb64 为事后清单，proof.zb64 取自原 c1scope197。scope.py 保留该包纯目录与历史回执校验函数。events.zb64 保存脱敏作业回执、源命令、独立发布清单与原资格摘要。均为 JSON 字节先 zlib 压缩再 Base64。原始作业编号只保留摘要。verify.py 只把采集脚本当作数据，不执行其命令。
- 使用相邻本地原件时，可额外执行 `python3 -IBO verify.py --check --source ..`。project.py 将重新比对既有日志、作业编号摘要、执行脚本与资格记录。该模式也不需要远端连接。
- 此处的验证范围是文件身份、实际成功条目和受控条件下的功能回归。没有评价未纳入本次调用的测试，也没有基于跳过项声称通过。生产激活、跨任务收益与第三方认可仍需各自的独立证据。
