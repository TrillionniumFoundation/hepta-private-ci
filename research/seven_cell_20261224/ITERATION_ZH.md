# 一次学习能否在每个阶段中断后继续

[事先约定](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/af406e7d8c3dbb814a1d3beab9a4d4b15213707d) · [Agentd 所有者](../../codex-rs/hepta-agentd/src/learning_owner.rs) · [重建格式](../../codex-rs/hepta-agentd/src/learning_owner_codec.rs) · [分进程接入](../../codex-rs/hepta-agentd/examples/cell_observed/handoff.rs) · [实际运行](iteration_live.json) · [独立重建](iteration_audit.json)

**首代采用和次代保留都在进程更换后走到了下一任务的实际使用。** 在 Agentd 库新增可选的 `AgentdLearningOwnerV1`，接入原有 HIA 图像任务示例。主机给定固定请求、角色、冻结更新范围、回执文件和独立确认文件。原来的 `LearningIterationCoordinatorV1` 判断顺序、预算、模型来源与状态分区。仍需可信主机验证阶段来源，对外部调用、采用、原子发布和回滚负责。默认 daemon 没有自动启用这个接口。

## 实际执行

| 世代 | 确认阶段 | 选择 | 原任务完整视图 | 评价付费读取 | 下一任务付费读取 | 下一任务样本 |
|---|---:|---|---:|---:|---:|---:|
| 一 | 7 | 采用 | 1,161 | 352 | 410 | 3,552 |
| 二 | 6 | 保留 | 248 | 1,808 | 426 | 3,552 |

两条路径分别重跑原图像任务、形成数据、训练、评价，第一代再产生提案。两者都需要选择和下一任务使用。每个阶段的产生进程在输出后、写入确认之前退出。另一个进程从原请求及日志恢复。只有产生进程可用实际 Python 和图像数据路径。确认进程用不存在的路径，重新核对已保留的产物，交付一次后再交付相同的回执并检查无推进。

* 共 26 个阶段进程，加四个终态封存与重读进程。11 次 Python 调用含首次初始化以及两轮各五次数据端口。未决时请求重复发起 13 次，均被拒绝，前后文件内容一致。另取六个独立副本截去指定文件的最后一字节，全部无法恢复为已完成。原连续入口也可只读复核。见[核对结果](iteration_review.json)。
* [独立程序](iteration_audit.py)从两次运行的真实产物重新构造初始请求、冻结范围、两个候选、13 份原格式回执、选择和下一任务绑定，逐字节比对 6,656 字节紧凑记录及 3,360 字节确认文件，并核对每次提交前缀。两个路径共享底层文件和判据。两个文件放在本机不同目录，没有测试独立物理故障域或双方同时回滚。
* 与[之前](OBSERVED_ZH.md)对比，除运行时间和含时间的历史摘要外，逐代汇总、选择和下一任务输出完全一致。同一批 7,104 个输入不增加独立评价样本。两代分别使用 67 和 82 毫秒的训练子进程测量值，完整训练与服务成本另计。

## 哪些条件保证不会重复发起

令 $k$ 是已确认回执数，$p$ 为当前阶段是否待定。已有 `FileAnchorWitnessStore` 确认序号 $s=1+2k+p$。初值 1。首次准备从 $p=0$ 前进到 1 并持久写入才可返回 `Start`。此后同一状态只返回 `ReadBack`。只有通过原协调器检验、写盘并逐字节读回、且新见证确认成功，才到 $k+1,p=0$。两个转移分别让序号恰好增加一。每一条历史摘要都绑定前驱、当前阶段的回执内容和角色，确认记录另绑定冻结范围和序号。故在主机独占所有者、可信确认文件保持最新、调用者仅凭首次 `Start` 发起的条件下，同一阶段不会被再次派发。

末尾未确认最多容许一条记录，只在待定时接受。部分写入必须与同一回执的前缀逐字节相同才允许补齐。确认结果不明时封闭当前句柄，重新恢复。已确认条目可以在过期后重读，新的阶段与迟到的首次确认仍服从原期限。若在持久准备之后、真正发起之前中断，或外部所有者永远没有给出结论，系统将保留待定。不能承诺外部效果必定发生、系统总会继续或进程外恰好一次。`selected()` 在完成选择前不给出模型包。保留同一模型时仍单独核对新任务发布。

## 验证范围

[四个状态测试](../../codex-rs/hepta-agentd/src/learning_owner_tests.rs)覆盖每一阶段的两侧重启、评价拒绝、无可采用提案、错误角色、过期、重复、半条和完整未确认记录、旧的更新范围、确认前缀缺失、单写入者。真实试验没有制造停电。Agentd 包运行 389 项全通过，12 项默认跳过。执行 `just fix -p codex-hepta-agentd` 和 `just fmt` 后核对 [7 份源码和运行日志摘要](iteration_source.json)。前后去掉空白、逗号和导入顺序的词元比较一致。Rust 运行对应格式化前的构建，未将格式化后的文件冒充再次运行的二进制。

沿用 [原构建和输入](OBSERVED_ZH.md)。`R` 是研究目录，`BIN` 是 `cell_observed` 的绝对路径，`FRESH` 是不存在的私有路径。单独复跑时应另存本次 JSON，时间与摘要会变化。`iteration_review.py`、`iteration_recheck.py` 用于核对已发布的这次记录。重跑 `iteration_audit.py` 时将同一次的 `iteration_live.json` 和两个脚本放在新的副本目录内。

```sh
cargo build --locked -p codex-hepta-agentd --example cell_observed
python3 -B "$R/iteration_live.py" "$BIN" "$R" "$LIBS" "$DATA" "$FRESH" > iteration_live.json
python3 -B "$R/iteration_review.py"
python3 -B "$R/iteration_recheck.py"
python3 -B iteration_audit.py "$FRESH" "$R" "$LIBS"
```
