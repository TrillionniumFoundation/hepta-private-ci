# Native temporal 参数接线：第一阶段源码就绪

日期：2026-12-20。**源码可审；没有执行新测试、native fixture、训练或标签生成。** Root 发布并固定本阶段源码后，才能运行下面的行为验证。

## 交付与边界

仅新增三个脚本，共 582 行，每个模块小于 500 行；没有修改任何已有脚本或 frozen/results：

| 文件 | 行数 | SHA256 |
|---|---:|---|
| `scripts/hepta_cells/native_temporal_parameters.py` | 246 | `0bdb5b56615e5de0b9f372e800625074c8c621cb876546f51d1440d71a7e5773` |
| `scripts/hepta_cells/parameterized_native_temporal.py` | 75 | `7875ee973909dd2818bea28aefd2739dfd856497518775e687ac5ad64a3938bc` |
| `scripts/hepta_cells/test_native_temporal_parameters.py` | 261 | `b2567e5f8bf466853ded06a5b9e85222ef0ea1b4ef90c816be6d0026abd56569` |

`NativeTemporalParameters` 是独立 exact type，具有 canonical JSON codec、单个真实 rot2 块的 Q8 L/O、实际库与时间 profile、generation 及 source/dataset/observation/rule/eval lineage。它不构造 Bundle，不声称参数由 native 学习器生成。解码要求精确 canonical bytes；保存使用 `.encode()`，不要追加换行。owner 中的 JSON 记录可经 `.record()` / `.from_record()` 转换。

`successor` / `validate_parameter_update` 检查直接 source、固定依赖、规则和实际系数变化。无变化抛出明确错误，producer 后续应记录为 NoUpdate；本阶段没有伪造 NoUpdate 研究回执。该 validator **不验证观察内容、不执行 EVAL、不采纳**，同事务 observation exact-set 验证留在第二阶段。

新 component 继承原 NativeTemporal 的实际前向方法，使用不同 implementation/state schema，核验实际系数、库与时间配置。旧 `NativeTemporalComponent`、runtime、`.so` 和原 `hia_rot2_be` frozen 规则不变。当前 planned PopulationPolicy 尚未登记新 exact type，会拒绝该 component；这也是第一阶段能力边界。

## 静态验证与保留记录

全部三个文件经 `ast.parse`、Ruff check 与 Ruff format check。没有 import 执行或测试执行。初次 Ruff 发现 2 个 import 排序问题和 2 个文件格式问题，修正过程及原日志保留在本目录；最终两项 Ruff 均 exit 0。

- `STATIC_CHECKS_INITIAL.json` 和对应 stdout/stderr：初始静态结果。
- `STATIC_CHECKS_FINAL.json`：格式化后的文件身份、AST 与命令结果。
- `source_snapshot/`：三个最终源码的副本，供只读复核。
- 上级 `SOURCE_REVIEW.json`：设计所读依赖的确切 SHA256；local HEAD 仅作为上下文，不冒充未提交源码的来源提交。

## 发布后执行命令

工作目录为 root 冻结的研究树。先仅执行五项 codec/update 行为测试：

```bash
PYTHONPATH=scripts python -m unittest hepta_cells.test_native_temporal_parameters.TestNativeParameterCodec -v
```

另外四项测试需要真实、已单独资格验证的原库，沿用 `HEPTA_TEMPORAL_NATIVE_LIBRARY` 与 `HEPTA_TEMPORAL_NATIVE_SHA256` 环境变量。变量缺失会失败，不自动跳过，也不换成 Python kernel：

```bash
PYTHONPATH=scripts python -m unittest hepta_cells.test_native_temporal_parameters.TestParameterizedNativeForward -v
```

四项 native fixture 只检查原 frozen 与新参数化 component 的真实数值路径相同、改参数确实改输出、run binding 与模型身份分离、错误库/时间配置执行前拒绝。它们不是预测收益、独立 EVAL 或采纳。按当前源码，正向测试计划共 4 次真实 `.f0` 调用；执行前不把该数字写成已测量成本。

## 对现有测试与源冻结的影响

- 原有 `test_native_temporal_component.py` 及其所有依赖未修改；本阶段无须为了报告而重跑它。新测试通过一次真实原 component 与新 component 的对照覆盖本次复用关系。
- `test_population_timed.py`、`test_population_session.py`、`test_population_request.py` 的代码路径未改；第二阶段 registry/transaction 扩展时再做针对性回归。
- `scripts/hepta_cells/*.py` 的宽泛 source manifest 会新增三个文件，后续实验必须重新冻结完整依赖。旧 macro111、owner104 及其他已独立 frozen 树不会被本阶段改变。
- 新 schema 不修改已有 Bundle codec，不把原 frozen `hia_rot2_be` 改为可塑。不能用第一阶段静态通过替代后续真实 owner 接线。

## 后续已定阶段

第二阶段接新 kernel/trainable、typed artifact 解析以及同事务 observation exact-set 验证；第三阶段先发布冻结 protocol/harness，再以独立评价实际调用原 owner 的 adopt/HOLD，验证旧/新 timed 请求、cold load、完整 replay 和成本。全部由 root 统一发布，不在本阶段提前生成这些结果。
