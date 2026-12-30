# 重放直接赋权、HIA 前向和任务

在该分支的完整 Git 检出中操作。保留锁定基线 b5b4cf1fe2305c1c620dc2a8c77754936e439fae 的历史对象。这里不需要任何预训练模型。实验使用 Linux x86-64，Python 3.12.16，NumPy 2.3.5，SciPy 1.17.0，scikit-learn 1.8.0。界面需要 /usr/bin/python3 可导入 PyQt5 及 Qt 离屏插件，媒体往返需要 FFmpeg。原生读出另需 GNU ld 和 [Hepta 的固定源码](https://github.com/TrillionniumFoundation/Hepta/tree/632c7a928a762b2de842fed56f4d658ad07ff675)。

## 快速检查

在仓库根目录启动同一个 Bash 会话。OUT 应位于源码树外的工作盘，完整重建建议至少预留 10 GB，避免把全部矩阵写到内存盘。

```bash
set -eu
ROOT=$PWD
D="$ROOT/tools/hcsn/renewal_organ_20261229"
OUT=$(mktemp -d "$HOME/hcsn-run.XXXXXXXX")
STEM_ROOT="$OUT/weights"
FIELD_ROOT="$OUT/field"
export PYTHONPATH="$ROOT"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$D"
python check_release.py
python -m unittest test_hepta_q24 verify_body
python hia_check.py > "$OUT/interpreter.json"
python theta_edit.py > "$OUT/theta.json"
(cd "$ROOT" && python "$D/audit_sources.py") > "$OUT/coverage.json"
```

[核验器](check_release.py)检查本目录锁定的文件、JSON 重复键、父子代身份、部分关键数值、必要负例及相对链接。它依赖当前 Git 提交作为可信起点，只检查现有回执的内部一致性。要独立验证运算需重跑下面的实验。源码清点按固定基线树读取 Git 对象，无需联网搜索，无法重建历史检索服务的返回次序。

## 逐张量写入、展开和消融

```bash
python forge.py "$STEM_ROOT" smoke 0.1B 0.5B 1B
for size in smoke 0.1B 0.5B 1B
do
    cmp "weights/$size.json" "$STEM_ROOT/$size/manifest.json"
    python pack.py "$OUT/$size.npz" --encode "$STEM_ROOT/$size"
done
python fast.py "$STEM_ROOT" "$OUT/fast" smoke 0.1B 0.5B 1B
python batched.py "$STEM_ROOT" "$OUT/dense" 0.1B 0.5B 1B
python field_edit.py "$STEM_ROOT" "$FIELD_ROOT" 0.1B 0.5B 1B
python pft_child.py "$STEM_ROOT" "$FIELD_ROOT" "$OUT/shards" > "$OUT/pft.json"
```

单独解压时可用 `python pack.py "$OUT/0.1B.npz" --restore "$OUT/restored" --manifest-sha256 "$(sha256sum weights/0.1B.json | cut -d' ' -f1)"`。完整 NPY、压缩包、解码器和方向场是不同对象。不同数学库、舍入路径、机器或 NumPy 版本可能改变最低有效位和文件摘要。遇到身份不符应单列环境与差异，不能直接复用已发布分数。

| 档位 | 父代清单 | 稠密读出 | DCT 路径 | 直接分化及对照 |
|---|---|---|---|---|
| 0.1B | [清单](weights/0.1B.json) | [结果](results/dense-0.1B.json) | [结果](results/fast-0.1B.json) | [结果](results/edit-0.1B.json) |
| 0.5B | [清单](weights/0.5B.json) | [结果](results/dense-0.5B.json) | [结果](results/fast-0.5B.json) | [结果](results/edit-0.5B.json) |
| 1B | [清单](weights/1B.json) | [结果](results/dense-1B.json) | [结果](results/fast-1B.json) | [结果](results/edit-1B.json) |

## 原生 HIA

获取研究分支上的固定 Q38 构件。第一次运行使用该构件，对其文件身份作校验。若没有此 Git 对象，可先从相应仓库取得下列分支的历史。

```bash
git fetch origin research/hcsn-stem-field-20261229-85cbbb
NATIVE=tools/hcsn/stem_cell_continuation_20261229/knowledge_compiler/precision_v2/native_v1
export HEPTA_Q38_ELF="$OUT/hcsn_positive_affine_carry_q38.so"
git show "4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0:$NATIVE/hcsn_positive_affine_carry_q38.so" > "$HEPTA_Q38_ELF"
python hia_check.py --native > "$OUT/native.json"
python hia_split.py --root "$STEM_ROOT" --native > "$OUT/split.json"
python hia_forward.py --root "$STEM_ROOT" --samples 10 --native > "$OUT/forward.json"
python hia_bound.py > "$OUT/bound.json"
python sequence.py "$FIELD_ROOT/0.1B.scores.npz" --native > "$OUT/sequence.json"
python panel_trial.py "$STEM_ROOT" --native > "$OUT/parent-ui.json"
python panel_trial.py "$STEM_ROOT" --native --child "$FIELD_ROOT/0.1B.field.npz" > "$OUT/child-ui.json"
python instrument.py > "$OUT/instrument.json"
```

按[有符号读出说明](hia_readout_ZH.md)另行编译 HIA Q24 与 R50。其示例从仓库根目录运行。仪表回放读取此目录下已提交的 [60 题两种点击结果](panel_edited.json)，未擅自改用新一轮输出。

## 控制、反馈和真实资料

```bash
for prog in evolve_hia meta_hia meta_hia_guard meta_hia_reuse
do
    python "$prog.py" > "$OUT/$prog.json"
done
python switch.py --native > "$OUT/switch.json"
```

校准模拟器按固定种子重建，策略压力测试读取已发布的 [meta_hia.json](meta_hia.json)。不能将模拟观察或训练预算混入实际用户的评测。第二组图像需在同一 UCI 目录放置 [optdigits.tra 和 optdigits.tes](https://github.com/barisesmer/C4.5/tree/23a384703ade654794c16d9f56a39223d8caa281/data/optdigits)。出处为 Alpaydin 与 Kaynak 的 [UCI Optical Recognition of Handwritten Digits](https://archive.ics.uci.edu/dataset/80/optical+recognition+of+handwritten+digits)，仅使用这两份数据作评测。周、月文件身份见[时序研究](event_alt.md)。UCI、WEEK、MONTH 分别传入目录和两个 CSV 的绝对路径。新实验输出路径需不存在。

```bash
python unseen.py "$STEM_ROOT" "$FIELD_ROOT/0.1B.field.npz" "$UCI" "$OUT/transfer"
python event_alt.py "$WEEK" "$OUT/weekly.json"
python event_alt_affine.py "$WEEK" "$OUT/weekly-revised.json"
python event_alt_global.py "$MONTH" "$OUT/monthly.json"
python delayed_port.py "$WEEK" "$MONTH" --native > "$OUT/delayed.json"
```

所有执行动作止于本机测试进程。本目录未给出生产端调度、手机操作授权、外部模型发布或自动合并的步骤。
