# 保留主线 typed update 的后继复核

**在 c2ac0ba 的三份上游源文件保持原字节的条件下，隔离试验树通过 355 项 Rust 库测。** 上游三项新增测试和原 92 条流回放也逐项执行通过。全部测试从同一可执行文件运行，定向复跑不增加总数。前一版独立的[第 1–16 条工作流证据](../hcsn_learn_real_20261229/README_ZH.md)保留。输入、信用、后继读出和六臂平方误差总和全部复现，配对信用未降低后继损失的判断不变。

## 变更与边界

- [上游 cell_update.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2ac0ba882a14cf3fff6d838cba6daa81ebee54b/codex-rs/hepta-neuron/src/cell_update.rs)给 propose_cell_update 加入 K 的 CellKernelV1 约束，definition 和 owner 由原先默认 Sparse 改成共享 K。其余函数体未改。将该文件中的 use 形式规范为显式 crate 路径后，和旧版试验树里的对应文件逐字节相同。旧局部补丁因此删除了对这个文件的改动。
- [新三测](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c2ac0ba882a14cf3fff6d838cba6daa81ebee54b/codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs)依次覆盖裸 V2、带 Predictor 角色的 V2、混合分区。固定的 RecordingLearner 返回预设结果或权限注入分支。它检查提案及非法输入、越界预算、旧作用域、请求或候选失配、错误的授权位、拒绝后状态保持和重开一致性。候选摘要来自固定字符串，未计算实际学习信用，也不检出新代。
- [本地回放](../../tools/hcsn/learn_real_20261229/real.rs)经相同提案入口提交由冻结信用计算得出的 4,100 字节候选，在独立目录下同步、重读、以实际行生成新代，再调用已有的 CJ03 和 Q61 核。原生重算以量化后 1,024 维隐藏值为界，主干由 NumPy 执行。原研究宿主路径和新上游测试互补。该试验没有证明线上信用授权、通用后继采用、全部混合分区的学习、真实执行效果或自主持续收益。

## 数字核对

|对象|结果|
|---|---|
|三包来源|184 项，ff567ad89391cabb8213d4c6196be3e5613b685df1a99a8c92571edbbe4815c1|
|研究增量|9 个路径，全部保持上次同内容，未覆盖三个上游文件|
|实际测试树|189 项，043b3d9c3fac0894ac33086724e27e87d48ad498896906878af5677a37d215cb|
|脚本|115,827 字节，4d2e214e3e5d4c98e853d151197f24cda2e9b9e61a95a811b3e23b7be60aabf8|
|编译与整次耗时|42.359 秒及 361.952 秒，包含全库测和定向复跑|
|最大子进程占用|605,596 KiB，编译未报警告|
|生产能力|发布、线上宿主和外部效果权限均关闭|

[原生结果](native.json)和[独立核验](CHECK.json)分别记录可执行文件的实际定向结果、全库测状态和复核结论。[身份清单](JOB.json)单列三个上游 Git 对象和每个实际增量摘要。独立脚本还拒绝了 7 项证据字段改动。独立复核初版错误选择了同名 Python 辅助模块，已经改成直接比较固定的两个清单，未更改已运行的 Rust 或离线启动程序。

## 离线重建

先依照[上一项方法](../hcsn_learn_real_20261229/REPLAY.md)生成同一个临时 replay.bin 和同一组分片，并使用其中定义的 REPO、OLD、V2、HISTORY、work 环境变量。新增 LATEST 为 c2ac0ba882a14cf3fff6d838cba6daa81ebee54b 公开检出根。它只需提供上述三份 Rust 源。用本机安装的 Rust 与离线缓存。

~~~bash
cd "$REPO"
set -euo pipefail
T=tools/hcsn/learn_update_20261229
D=research/hcsn_learn_update_20261229
sha256sum -c "$D/SHA256SUMS"
python3 -BS "$T/check_update.py" | cmp - "$D/CHECK.json"
python3 -BS "$T/rebase.py" "$REPO" "$OLD" "$V2" "$HISTORY" "$LATEST" "$work/replay.bin" "$work/update.py" | cmp - "$D/JOB.json"
python3 -I -B - "$work/job" --all "$HISTORY/codex-rs" "$OLD/codex-rs" < "$work/update.py" > "$work/updated.json"
python3 -BS "$T/check_update.py" "$work/updated.json"
~~~

不指定 --all 时只跑四项定向测试，复核脚本会将全库通过计数保留为空。运行的检出是内容固定的三包副本，不能把 355 项写成上游原始仓库的全量测试数。
