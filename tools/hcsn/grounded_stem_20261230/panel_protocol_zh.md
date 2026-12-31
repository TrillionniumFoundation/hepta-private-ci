# 第四次主线增量和四个程序细胞的执行约定

审计起点 [45441a24](route_program.json)，截止 [f7b7fde8](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f7b7fde8da1ef3c96ef904e51eeef686faf538b6)。无分叉，37 个提交，81 个新增、6 个修改，无移除或重命名。通过 GitHub 在同一截止点以 Base64 读取[全部 87 项](route_cross.tsv)，本地逐一还原 1,382,555 个字节，核对长度、SHA-256 和 Git blob。另一主机按[程序](route_cross.py)重建先前路径树再应用本段变化，[结果](route_cross.json)为 36,535 个路径、793,782,591 字节。tools/hcsn 中有 2,071 个文件，分属 124 个子目录和三个直接文件。全路径身份不表示所有代码已按行审查。

主要新增内容包括[窗口与边界研究进度](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/research/hcsn_free_boundary_audit_20261230/R2_BLOCKER_LEDGER.json)、[48 维重解](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/hcsn/task_margin_edit_20261230_r3/POSTERIOR_REACHABILITY_RESULTS_ZH.md)、[离散程序任务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f7b7fde8da1ef3c96ef904e51eeef686faf538b6/tools/hcsn/program_cell_20261231/PROTOCOL_ZH.md)，以及重启、分段和联合观察的数值档案。主线静态后验从 90 到 114 / 128，HCSN 和 EWMA 都在预算内。独立[新长度复核](route_novel_ZH.md)仍然没有胜过各自先验。

## 已执行的 Python 基线

在桌面 Python 3.12.3 原样运行固定快照的 program_cell_20261231.qualify，84 条构造轨迹和每个候选 3,840 个状态事件对。用时 42.25 秒，实际数字前向入口 57,646 次，独立规格入口 28,808 次。不含 HIA 和 Rust。[验收报告](panel_python.json)保留全部分组与失败计数。子代 A、B 各修复一个任务的取消位，从父代各改一个 U，合并前后保持其他列。[原提案](panel_edits.json)与[采用界限](panel_adoption.json)均保留。python 所有规格逐步检查通过。

* 父体在 256 个状态事件对的下一状态偏离正确版本，两个单任务修复版各 128 个，合并版零个。这些同一步的输出差全部为零，所以单步动作正确不足以部署。
* 64 段组合测试中，父体完整正确 0 段，两子各 32 段，合并 64 段。16 段长循环分别为 4、8、8、16。独立构造规格不证明外部任务分布。
* 此处合并成功与[三步失效反例](guard_product_zh.md)相容，是否保留行为取决于可达状态和具体约束。

## 首次 HIA 联合运行前固定

[专用图](panel_graph.py)只读四个封存数值矩阵，按每个守卫的稀疏非零项编为带检查的 i64 加减。竞争使用前缀和。以状态、输出、守卫、活动四个整数返回各位，最大 14 位。每个图都从纯数字权重生成，不使用题号、事件序列、参考输出或前代正确性。

[测试入口](panel_run.py)固定原 26 件 HIA V9 虚拟机、4 个权重文件与场景摘要、数字解码和独立规格文件身份。将对全部 4×3,840 个状态转换分别启动一步 VM，再从每条轨迹的零状态起只回传上一 VM 返回的状态，每一步重做真实调用。每幅图另测 18 个非法事件或状态边界。每步的完整状态、输出和活动位都需与该候选规格相同。此程序中每个事件只有一个守卫，所有原始守卫位必须等于活动位。另比对正确版本的状态、动作偏差以及各分段成绩。任一错误停止，保留失败。限定为 V9 虚拟机，不计作原生发射或 Rust 执行。

## 复现

TRACKED 为[首清单](route_delta.json)引用的 gzip。OLD 和 DELTA 两棵目录按 route_program.tsv 及 route_cross.tsv 填入同名文件。MODULES 指向固定快照的 tools/hcsn，OUT 为不存在的临时目录。执行前保留固定的工作目录和 VM。

```sh
sha256sum -c panel_protocol.sha256
python3 -IB route_cross.py "$TRACKED" "$OLD" "$DELTA" | cmp - route_cross.json
(cd "$MODULES" && python3 -B -m program_cell_20261231.qualify --source-commit f7b7fde8da1ef3c96ef904e51eeef686faf538b6 --output "$OUT")
python3 -IB panel_run.py "$MODULES/program_cell_20261231" "$OUT"
```
