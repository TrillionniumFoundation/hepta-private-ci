# fc46 固定源码 whole-Agentd 工程门独立静审

结论：PASS_STATIC_WITH_ACTUAL_GATE_REQUIRED。本范围未发现阻断；实际编译、测试、fix、fmt、原件收回均尚未由本审执行。此门只覆盖固定 fc46，不覆盖未合入的 V3 rollover。

## 固定对象

| 对象 | Git blob |
|---|---|
| helper，379 行 | 9cd3193564d5051cbc02353dd595ca83ae5e4579 |
| workflow，114 行 | ebd7784c4830ee9dcd4af64244c0a177ed0f8761 |
| RUN | f1b7d516e71acd248ac9a440e22ee2c77da090bf |
| 协议，73 行 | 1ab9dc467a88f1b4d4affa62ee259578c7c36f36 |
| 相对未派发 3c 候选的增量 | 007198c5f39ed4eb78d220cfb15db2c5526ffd25 |
| 正常 Git 来源记录 | 9f246dbffe8329b2ff3430bd7462377fdb0b9e2c |

实际 source=fc46c116600bc1e40e1c3308d6c57624887a4213，tree=ad55c926951eb0d146e61ed5d800955a0f7c5e27，fmt base=856d7e28dbc5bc5a542535f05688f4f2808e360e。helper 27547 B，SHA256 e33ebc6085708a614ce8e291dcc8842044435d96e26835cda88581c508e0af66。

## 实读及独立核对

全文读最终 helper／workflow／协议，并核 RUN 全部字段与身份表。独立正常 compare 重取 base→fc46（ahead14、behind0、209 paths）及 3c→fc46（ahead5、84 paths），与交付原记录逐路径相同。24 个 Rust 变更全部在 RUN 中，没有漏入 helper 所定义的其它 formatter owner。

aeea 已审门→未派发 3c 的 helper12／workflow12 块、3c→fc46 的 helper6／workflow2／协议11 块均实际纯文本正逆重放，全字相等。14 个生命周期／哈希／snapshot／JUnit 函数自 aeea 至最终原字不变。旧未派发候选与旧真实事件不被覆盖或改写。

82 项唯一针共 1303090 B，旧 80 项 tuple 原样保留，两项新增为 prompt_runtime.rs／prompt_runtime_tests.rs。独立在 fc46 取得这两份实际全文并重算 bytes／SHA256，Git 分别为 369042468d8c3dfb96b74e8376504775a7dd2f47、82611aacf804db6a82cb8cf215550054a75f689f，均符合 RUN；新增必要测试函数定义唯一。本审没有重复把旧 80 份 Rust 全文作为一次新语义审计，已核其表与 3c→fc46 无交集变更的实际 compare。

原 14 个必要叶完全保留，新增 clear_turn_preserves_pending_nonfinal_and_final_history_across_reopen，合计 15。RUN helper／workflow 的自针、source／tree／base、完整 workspace／docs／scripts、CLI build 与 JUnit 接线相符；所有限额与前门相等。

## 命令、失败与验收

真实同源 cargo build --locked -p codex-cli --bin codex 先于 whole Agentd；真实 debug/codex 全字节哈希和 --version，再通过 CARGO_BIN_EXE_codex 供原 fixture 使用。完整 just test --locked -p codex-hepta-agentd --success-output immediate 无测试过滤；本门不另跑 Bellman unit suite或 numeric collector。

固定 push、仓库、研究分支、run_attempt=1、独立工程 event 和产品 source/tree 均由代码检查。ROOT 仍是唯一触发者；没有自动 rerun、取消其它事件、扩大 feature 或替换旧源码。

90 分钟 job、79 分钟 gate、4500 秒共同命令窗，CLI1800／test1800／fix600／fmt120／short30／cleanup2；finally 共用另一个90秒取证窗。三项线程变量为1；不冒称 cgroup MemoryMax 或 aggregate CPU 硬门。短私有 /tmp 仍由 mkdtemp 创建并核 mode／uid／长度。源码内 timeout 和进程组 TERM/KILL 保持，清组不确定禁止下一命令；外层强杀可能只保留已写前缀。

门必须读取完整原 JUnit，全部已报告 testcase 无 failure/error/skipped，Agentd binary 非空，15 必要叶各唯一且通过；总数只能从实际 JUnit 取得。nextest 的既有 retry 未改变，因此最终通过不等于每次尝试均通过。测试后检查固定源未改，fix/fmt 零退出及最终真实 snapshot／CLI 身份等共同决定 gate_passed。

fix 普通非零保原件并可继续 fmt，但最终失败；timeout／清理不确定不继续。fix/fmt 仅准许 Agentd src 下 Rust 差分，完整 patch 留 ROOT 再审。postprocessed_content_tested 始终 false，不能把前像测试通过套到未测后像。

## 边界

本轮只有 Git 读、文本／JSON／哈希／精确差分检查及 create_blob；0 候选 AST/import/编译/测试/fix/fmt、0 H、0 ref。尚无实际工程成功、训练收益、完整成本、全系统 legacy 迁移或 V3 生命周期接受声明。
