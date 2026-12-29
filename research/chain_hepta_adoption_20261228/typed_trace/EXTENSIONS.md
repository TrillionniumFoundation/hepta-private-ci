# 追加复核 · 当前原库单测、冻结集成夹具与逐坐标扩展

本页沿用同目录已发布的 `REPORT.md`、`pre.py`、`driver.py`、`plan.json`、`verify.py` 以及原始回执。保留其原始运行范围。本轮重建的两个源树引用同一 Hepta 提交 `39a992754acf646c66c76aba0215ec368e2a2b29`。

**[已验证]** 原库两次编译生成的 libtest 都是 16,333,144 B，输入清单和执行文件摘要相同。第一次运行 7 项，第二次运行 88 个不同的正向单测，涉及的模块合计 23 个。另在 4 个原生集成目标上通过 6 项。主线投影共 101 项通过，按上游 329 个库单元加 19 个集成的总分母，仍有 234 个单元和 13 个集成未运行。P367、P370 和逐坐标研究模块均单独登记。

| 记录 | 复核结果 |
|---|---|
| `integration.json` | 旧投影未包含完整夹具，树标识不符，止于集成测试编译之前。保留这次失败的来源检查。 |
| `restored.json` | 使用原 Git 目录标识和逐文件 blob 恢复编译输入。临时副本共 4 份测试源码及 20 个不同的内嵌文件，22 次引用。有 9 项源于原目录，另加 14 项和 1 份版本匹配的 Pen 测试。未修改原投影。 |
| Pen 与 QVI | 8 条 Pen 开发行最大分数偏差 0。QVI 七组参考轨迹共有 10 条序列、704 步，最大差约 8.88×10⁻¹⁵，限值 2×10⁻¹¹。两个固定版本各在同一 1,495 行上与保留的 Torch 预测逐类选择一致，命中 1,135 和 1,357。未训练或选模。 |
| Shadow | 48 行对照的实现差异约 2.22×10⁻¹⁶，均方误差约 0.04362，高于 0.02664 的基线。数值复现通过，不能推断任务质量有所提升。 |
| `coordinates.json` | 在 P367 与逐坐标扩展组合上注册 336 项，单独执行新增 4 项，4 项均通过。涵盖同尺度对照、不同时间尺度的续算、151 维固定向量及 owner 重开。没有挂载 P370。 |

## 同目录离线复核

在本目录执行，使用 Python 3 标准库和现有回执，无需私有输入或执行 Rust。

```sh
python3 -ISBO verify.py base.json v2.json packed.json | cmp - output.json
python3 -ISBO verify_more.py base.json ordinary.json integration.json restored.json | cmp - more.json
python3 -ISBO coordinates.py --verify coordinates.json | cmp - coordinate_output.json
python3 -ISBO - <<'PY'
from hashlib import sha256
from pathlib import Path
if sha256(Path("temporal_trace_coordinates.rs").read_bytes()).hexdigest() != Path("coordinates.sha256").read_text().strip():
    raise SystemExit("coordinate module identity")
PY
```

`verify_more.py` 核对原库两个成功清单及交集、首次来源检查停止及恢复后的目录身份、各集成目标的具名结果与数值误差。按 `qvi.json` 的形状，每序列每时步有 448 个轨迹量，另有 26 个最终输出值，共计 704 × 448 + 10 × 26 = 315,652 个参考值。

**[未解决 / 纯概念]** 记录复算只确认所留回执的内部一致性。重做原生编译需要有权使用的源和夹具、P196 的固定输入以及 P321 的已构建依赖。只在原 Linux 受控环境重放过。未覆盖完整 Cargo 工作区、新盲测、真实跨主机学习或上线验收。
