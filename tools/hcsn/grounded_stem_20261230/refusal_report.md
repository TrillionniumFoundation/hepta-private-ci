# 首选控件被禁用时是否应该改选

**独立新片有 1 次因首选不可用而转选弱项的错点。新判据让该题停手，前一版的 188 次正例命中全部保留。** 错点由 5 次降到 4 次，漏点由 68 次升到 69 次。总正确数仍为 255/328。已达成预定的局部目标，实际触发仅一次，仍有 4 次错点。

## 冻结后读取的新片 0008

按[冻结提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/a988f846cfe088659327905c05fbb1ea91f0e19f)，在 [Glance-GUI](https://huggingface.co/datasets/Vision-Decision/Glance-GUI/tree/189e3fe109549790c5eac5962b57d17593578dbd/shards/desktop) 的桌面分片 0008 排除与此前 0001、0003、0004、0006 的重复屏幕哈希和片内重复项。剩余 328 屏各取一题，全部纳入。按摘要去重不能消除题型与应用相似性。原始记录包括标签，程序先对可见观察推断、封存四组输出和分流记录，再在独立函数中读答案。评估基于辅助功能树和合成题目的静态坐标，未操作实际设备。

| 0008 策略 | 正例命中 / 261 | 错点 | 漏点 | 负例停手 / 67 | 总正确 / 328 |
|---|---:|---:|---:|---:|---:|
| Strict64 | 149 | 2 | 110 | 67 | 216 |
| Relation | 188 | 5 | 68 | 67 | 255 |
| NoStateVeto | 192 | 4 | 65 | 67 | 259 |
| PointerVeto | 188 | 4 | 69 | 67 | 255 |

- 261 个正例中有 257 个含可命中点。新候选有 69 题有可命中的点却没答对，另 4 题没有可命中的点。点中数与 Relation 持平。相对 Strict64 多命中 39 题，也增加 2 次错点。
- 61 道功能题中有 59 道可达。Relation 与 PointerVeto 均命中 37 题，错点从 3 题降至 2 题。16 道位置题仍有 2 次错点，与 Strict64 相同。图标题和名称题分别点中 26/34、115/150。67 个负例均未提案，包括 53 个难负例。如此小的样本不能证明真实误动率为零。
- 在原前缀直接提出的 151 题和完整同名而继续停手的 36 题以外，141 题进入语义备用路径。撤回的 1 题属于唯一原始首选不可用，没有因原始并列撤回的实例。与无状态否决方案相比少命中 4 题，均为功能描述题。
- 18,616 个候选按完整输入去重后实际执行 205 个密集事件，得到 820 项译码，最大误差约 2.53×10⁻⁷，无整数偏差。610 次 HIA 选择调用中有 487 次不同输入实际执行。预测与分流封存摘要为 `b35cdd2478ed7a18a8a8287e8c8cbb8081f4461f258b634032e89e6481597fbe`。

## 已见菜单错点

重放 0006 的 269 道已见题，抽样与观察摘要相同。三组旧对照的总表和各题型与原报告一致。唯一一次错点发生在功能描述题，原始最高 2944 分的菜单项落入目标框，但 enabled 与 sensitive 都为 0。原 Relation 对它减去 4096，转而选择另一个 2432 分的可用菜单项，超过 2368 门限但未落框。PointerVeto 因两个读出选择不同而停手。

| 0006 策略 | 正例命中 / 215 | 错点 | 漏点 | 负例停手 / 54 | 总正确 / 269 |
|---|---:|---:|---:|---:|---:|
| Strict64 | 135 | 0 | 80 | 54 | 189 |
| Relation | 157 | 1 | 57 | 54 | 211 |
| NoStateVeto | 161 | 0 | 54 | 54 | 215 |
| PointerVeto | 157 | 0 | 58 | 54 | 211 |

旧片的 157 次原命中全部保留，原来的一次错点变成一次漏点，总正确数不变。NoStateVeto 虽然在位置标签上多中 4 题，却允许对禁用目标作提案。坐标正确与是否可执行须分别验证。旧片促成了这条改进，只能用于确认已知故障。

## 判据及其边界

沿用物理子代 `57566dc943112b3779c10ebc36e986fba57cbd8ac3812ca82ba1420b8e352541`，不改动权重。每个不同 19 位观察执行一次 24 层 F32 CPU 前向，四项 ACT 码本译码逐项与整数点积核对。保留 Strict64 前缀及完整同名停手。其余题只在原始语义行和扣除禁用项分数的语义行均过门槛且唯一首选相同时提案。完整证明见 REFUSAL_PROTOCOL.md。

固定候选顺序与原始语义证据时，即使禁用一组对象，也只能维持原指向或停手。与 Relation 相比，新判据的提案始终是原提案的子集，所以不会补上漏点。若改变控件状态还引发候选截断、排序或前缀分流变化，则不得跨界面套用固定候选下的结论。该试验不判断界面树是否过期。

用 1 至 4 个候选、五个固定边界分值和全部可用状态组合做有限负控，共 11,110 个输入和 21,605 次单项禁用，未见违反单调性。旧规则在其中 1,434 次原始首选不可用时改投弱项，1,980 次原始并列时因状态改变选出一项。这是受控边界网格，不能估计用户界面中的发生率。有限网格使用整数参考实现，另有实际 HIA v9 边界调用、64 项上限和物理候选重放。

## 复验

按 desktop_expand.md 的方法准备原 HIA v9 与只读 0.1B 母体。使用完整仓库工作树，在根目录执行。

```bash
set -eu
base="$PWD/tools/hcsn/grounded_stem_20261230"
export PYTHONPATH="$PWD/.hia_checkout:$PWD"
export HCSN_WEIGHTS="$PWD/.scaled/weights"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
(cd "$base" && sha256sum -c REFUSAL_FROZEN.sha256)
(cd "$base" && python -B -m unittest -v test_semantic_refusal test_refusal_trial)
python -B "$base/refusal_verify.py"
python -B "$base/semantic_refusal_trial.py" --root .glance --vm .hia_checkout --weights "$HCSN_WEIGHTS" --download > refusal.dev.replay.json
python -B "$base/semantic_refusal_trial.py" --root .glance --vm .hia_checkout --weights "$HCSN_WEIGHTS" --fresh --download > refusal.new.replay.json
```

6 个测试通过，涵盖状态错配、非法数值、封存异常、静态误转移、并列、边界值、实际物理前向和 HIA。refusal_verify.py 仅用标准库检查分母、旧结果、子集约束与配对转移，拒绝命中数改动、撤回数改动、物理误码和权限变更四类负控。汇总检查本身不能重新证明输入来源或设备安全。
