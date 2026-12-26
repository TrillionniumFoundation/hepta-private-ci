# 2026-12-26 13:28 UTC 预填充与权重编辑复核

[上次主线](UPDATE27.md) · [本次主线](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/f18f3635228b79e35f3406f5dd4fa98581dc9a39) · [根树](main28.json) · [数值核验](wsp28_review.py) · [重放结果](wsp28_review.json) · [并行记录检查](shift28_review.py) · [分折核对](shift28_review.json)

Hepta 主线增加 38 个研究文件。逐个取回固定内容、检查 Git 对象号、重建目录树。共有 20,305 个文件路径，19,347 个文件对象，含根共 2,772 个目录。根树为 0958260582a2ea39d98fa35fc97ba001ba71773d。Chain 主线仍为 660e56ddb933c9a30740599d86ea932d07dc6f5e。

## 重新实际运行的部分

[主线固定实验](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/f18f3635228b79e35f3406f5dd4fa98581dc9a39/research/wsp_continuation_20261226_e044/literature/looped_prefill)比较 [LoopedWSP](https://arxiv.org/abs/2612.41432) 新旧前向和一份双轴分块实现。另从[官方提交](https://github.com/mbzuai-oryx/LoopedWSP/tree/8b97f86fd85db7d6cb9da4a80ef93d75098a9b17/weights/networks)按 Git 对象身份取回 parity、hanoi、checker 的三个 NPZ。核验 31 项发布清单与 25 项冻结输入。从新目录用原入口执行。40 次生成和 11 个注意力辅助案例通过。排除运行信息与回执两项，功能和数值字段全部与发布版本一致。没有重新分发外部模型或更改原权重。

| 四个官方输入的合计 | 前向次数 | 层调用次数 | 层查询行数 | 实算分数元素 |
|---|---:|---:|---:|---:|
| 原版 | 81 | 1,552 | 1,552 | 28,539 |
| 新版默认 | 19 | 87 | 1,552 | 55,000 |
| 双轴分块默认 | 19 | 87 | 1,552 | 55,000 |
| 新版单块上限缩为 8 | 19 | 87 | 1,552 | 28,539 |
| 双轴分块上限缩为 8 | 19 | 87 | 1,552 | 55,000 |

一次批量前向可包括多行。原版逐步生成时无需计算后来才出现的键。批量处理可能计算再遮盖这些键。双轴实现也会访问整块被遮盖的键。因此调用次数下降本身不能推出总算量或训练时间改善。这里没有重跑百万步 Hanoi，不能对实际峰值内存作推断。[论文](https://arxiv.org/abs/2612.41432)的思路是在可重复模块里写入已知算法的一步，如何从陌生示范推断出这一步仍需实测。

[平方 hinge 与球约束](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f18f3635228b79e35f3406f5dd4fa98581dc9a39/research/wsp_continuation_20261226_e044/root_theory/HINGE_QP_DUAL.zh.md)原脚本的 3,328 组有理数检查重跑一致。内点、边界、相反约束三个紧例的最优值为 1/4、5/16、1/2。另把已保存的 21 条目标超额与上界按精确分数比较，均满足不等式。没有从原始权重重跑这 21 个求解器实例。该对偶界限制编译误差，不能保证最优参数满足硬性安全条件或原能力保持。

## 另行核对的证据

- 根据运行时两份发布记录读取对应 Git 树。[双亲兼容提交](https://github.com/TrillionniumFoundation/hepta-runtime/commit/de0e162aa12c91594e2787aa73bb74a6eceb3eec)的 42 个文件与[预注册提交](https://github.com/TrillionniumFoundation/hepta-runtime/commit/fe07e799a34d6af1c3c4f9414c079ad546c3685c)的 37 个文件均与对象号匹配。13:30 UTC [PR 734](https://github.com/TrillionniumFoundation/hepta-runtime/pull/734)仍是未合并草稿。没有把预注册算作已执行的正式结果。
- Hepta 并行研究线在两个固定观察点之间有 70 次提交、184 个变更位置。其[内部秩一位移](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b4ace1e1dadc96cbbd1ad4c7ffa4f368a29c235/research/cell_utility/budget159/stopping/nonlinear/folds/projection/shift/README.md)和[原生结果](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b4ace1e1dadc96cbbd1ad4c7ffa4f368a29c235/research/cell_utility/budget159/stopping/nonlinear/folds/projection/shift/native/README.md)在 2 域 × 5 折 × 2 种方法上逐个复核公开记录。直接解航空 2,229/4,421、零售 8,206/16,611。BP 分别为 2,213 和 8,106。两者全链均为航空 0/431、零售 2/1,324。两组原故事前 64 个位置不变，后 136 个改变 88 至 99 个。此处比对汇总，没有重跑并行线 C 训练。固定方向能恢复受限词表动作，未获得充分的原能力保留。与本线[明确路由的适配器](FACE.md)不能按数目直接合并。
- 并行线的[中断恢复](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/0b4ace1e1dadc96cbbd1ad4c7ffa4f368a29c235/research/cell_utility/generation/lexical/repair/handoff/cell/sdk/corrections/bounded/live/agreement/restart/README.md)报告 18 份短流共 618 项，四次在提交后、确认前中断，重启后没有重复计入。范围是同一主机的单写者和指定断点。未取得多写者、故障后实际服务或独立用户的证据。
- [Chain 容量复查](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/bcd4f92526612470cf4a22d5d94054924ca94140/qualification/trajectory-useful-learning/public_fit_next.md)在 432 个引用、430 个提交、428 个不同根树与 225 个 crate 树上共检查 305,020 个路径与内容组合。乐观匹配仍为 31/60。元数据数量增长无法弥补已曝光的评估位置。

## 重放

W28 指向本次主线的 research/wsp_continuation_20261226_e044。NETS 为 LoopedWSP 官方固定提交的 weights/networks。SHIFT 为上面并行提交的 projection/shift 目录。当前工作目录为本文件所在目录。

~~~sh
set -eu
tmp=$(mktemp -d)
cp -r "$W28/literature/looped_prefill" "$tmp/replay"
for n in parity checker hanoi
do
  cp "$NETS/$n.npz" "$tmp/replay/upstream/new/weights/networks/"
done
(cd "$tmp/replay" && timeout --signal=TERM --kill-after=2s 55s python3 -I -B run_qualification.py)
python3 -I -B "$W28/root_theory/verify_hinge_dual.py" > "$tmp/hinge.json"
python3 -B wsp28_review.py "$W28" "$tmp/replay" "$tmp/hinge.json" | cmp - wsp28_review.json
python3 -B shift28_review.py "$SHIFT" | cmp - shift28_review.json
~~~
