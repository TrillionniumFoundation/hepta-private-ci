# 590 字节 HCSN 候选的 Rust 资格读取器

在 #7750 的基线 `978549db24bf0a352466b4b0bd95b0e50ec051f8` 的 `codex-hepta-neuron` 中增加了一个公开的只读模块 `hcsn_shadow_readout`。它直接解码 #7149 原生更新端口实际产出的 590 字节流参数与线性头，从独立保存的资格凭据校验身份，按七维输入做 FP64 前向计算。在留出的 24 条轨迹、48 个观测行上，Rust 输出与已保存的冷启动 PyTorch 结果最大相差 \(2.23\times10^{-16}\) 以内。已知标签的父模型 MSE 为 0.02664195492682316，候选为 0.04361951209877474。四样本闭式拟合在这批未见数据上损失增加。

## 2026-12-01 对先前报告的语义澄清

先前报告 `integration/QUALIFICATION.md` 第 11 行使用 “exactly equal physical features”，第 30 行表格使用 “Feature and physical-basis manifest”，第 20 行的第四列只写作 `risk`。原记录中两个读出头在**同一实际冻结编码器输出**上的逐元素相等可以复现。资格图同时保存 `ordered_features` 和 `ordered_physical_features` 两组字符串。具体首事件概率须由产出数据时调用的函数确定。

#7149 的 `StreamingRidge.observe` 调用 `BatchedFlow.step`。这个入口把边界跳跃立即触发的质量算入第四列，并叠加区间开始时处在活跃区的元胞首次触达边界的概率。另一个入口 `step_physical` 的第四列也计入初始不应期元胞恢复活跃后的首次事件。Rust 输入采用 `FrozenFlowRow.initial_active_first_risk`，并要求 `ObservationLaw::LegacyStepInitialActiveRisk`。两种入口即使使用相同源代码、图摘要、初始状态和命名顺序，也须分别标明。读取器会拒绝 `PhysicalStepFullPopulationRisk` 的行。[冻结编码器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b538954e3db0763b9eb24b6159d17b80f286f26/qualification/hcsn_adaptive/batched_flow.py) · [生产观测入口](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8b538954e3db0763b9eb24b6159d17b80f286f26/qualification/hcsn_streaming/backend.py)

以每个已保存观测的真实区间初态同时调用这两个入口，使用相同输入、壁值和时长，显式令物理模型采用 `event_mask` 且两个样本均执行写入。48 行中 24 行的首事件列差异超过 \(10^{-15}\)，最大为 \(1.675258754201686\times10^{-8}\)。另六列在本回放中逐位相等。把这些全群体输入交给相同权重会让预测最多改变 \(4.055055180529621\times10^{-10}\)。若要支持这一额外的物理观测律，需按其实际入口建立训练及留出数据、拟合并重新发行与其对应的凭据。

## 已核验的接口与数据来源

- `HcsnShadowReadoutV1::load` 接收原始候选字节、预封存的合同以及宿主独立保存的 `ReadoutScope`。它校验候选和合同的 SHA-256，重新计算图、基础检查点与原始更新请求摘要，交叉检查训练支持集摘要、冻结流权重、所有候选字段和张量的几何与有限性，并核验生产入口的两个源码摘要。生产候选本身只有权重，完整的合同传入此接口。一方自行发布参数与全部自签摘要不能建立独立的来源信任。
- `predict(origin,row)` 接受分别命名的首次事件、带标记事件、边际、占用率及继续价值等七列。阶段性风险字段使用上述历史观测律。调用方传入图、基础检查点和观测律，读取器拒绝来源不匹配或非有限的数值。真实预测行由固定提交的 Python 编码器计算；本次原生化覆盖参数读取和线性头。未给任何留出标签调用训练，行导出逐项比对之前冷评分保存的目标、父输出和候选输出。
- 模块始终返回现有 `AuthorityPosture::DENY_ALL`。唯一已跟踪文件改动为原有 `lib.rs` 增加模块声明。其余五个文件是实现、外部集成测试和三个文本夹具。在这份实验中，身份值和输入来自封存的合成范围。普通守护进程的模型注册、独立选择、祖先撤回、首次使用和冷启动恢复均未获得生产验收凭据。
- 对审计时主线 `b738c187016371a60165fdf82ca2a57112f5082a` 上的原表格读取器，重新提交同一真实 590 字节，得到 `Encoding`、零次预测。它现有的 5 个合法表格加载、预测、回滚测试均成功。这个实测结果与 #7750 资格分支的 93 项测试分开记录。

## 测试与复现

`repo-relative/` 给出真实仓库路径，`hcsn-native-reader.patch` 可应用于上述完整基线。应用前后均已比较六个文件，补丁的完整 SHA-256 和被修改文件的摘要见 `evidence/summary.json`。分支要求 Rust 1.95.0。验证时使用该工具链、选定工作区闭包的原始三份 crate 源码与基线锁定的依赖版本。完整 monorepo 的其他 crate、Bazel 和远程 CI 未在此轮运行。

```sh
git apply --check hcsn-native-reader.patch
git apply hcsn-native-reader.patch
cd codex-rs
cargo test --locked -p codex-hepta-neuron -- --nocapture
```

本次运行原有 86 项加新增 7 项全部通过。七组包括留出评分、六种错配与零摘要、权重格式与冻结流、图及训练源、非有限行与数值溢出、重算后的列顺序与陈旧训练请求，以及同图两种观测律的拒绝。资格数据涵盖非零张量形状、未知及重复候选字段、解释错误的参数名、数据来源和语义差异。Rust 资格模块可以作为受限离线组件使用。

若需从原始留出输入重新生成测试行，准备 #7149 精确提交、`integration/evidence/shadow`、`integration/shadow.py`、Python 3.12.14、PyTorch 2.9.1+cpu 和 NumPy 2.3.5。将 #7149 和含 `shadow.py` 的目录加入 `PYTHONPATH`，运行下式。输出为 48 行、每行 10 个 IEEE-754 FP64 位模式；前 7 个为编码器实际特征，后三个为目标值、原头输出和冷装载候选输出。重导的 JSON 与 Rust 夹具逐字节相同。

```sh
python export_rows.py /path/to/integration/evidence/shadow /path/to/7149 /tmp/recomputed-rows.json
cmp /tmp/recomputed-rows.json codex-rs/hepta-neuron/tests/fixtures/hcsn-readout-rows.json
```

`evidence/native-tests.log` 保留 93 个 Rust 测试与实测误差，`evidence/row-export.json` 保留留出特征的独立重算和语义反例，`evidence/main-fallback.log` 及 `main-positive.log` 保留普通表格路径对相同候选和合法自身模型的结果。
