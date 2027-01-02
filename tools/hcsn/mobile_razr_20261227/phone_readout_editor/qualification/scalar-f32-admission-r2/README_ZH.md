# 28×71 Phone Readout：存储 F32 权重的逐步 F32 入站复核

本补丁增加一个有版本号的 HOST 验收入口，修复原编辑器以 F64 累加检查存储 F32 权重时遗漏的算术差异。它调用原来的 `checked_edit.propose_edit` 求解，随后直接读取其返回的 7952 字节候选，按照明确的输入转换、逐乘、逐加参考模型，重新检查原请求的拟合目标、保护坐标和验证行。任何新增检查失败都选择原始字节；CLI 不发布候选，也不覆盖原文件。

这次没有训练或采用真实手机模型，没有生成真实 heldout 数据，没有增加标签，也没有手机、ADB、H 或外部模型调用。仅凭原 B1 一条 episode 仍不能开展满足当前要求的真实编辑训练。这里补上的，是以后真实数据齐备时使用的验收路径。

## 实际修改

- `source/checked_scalar_edit.py`：新增独立参考算术复核；复用原解算器和阈值，不复制训练算法。
- `tools/propose_edit.py`：原 CLI 增加显式 schema 分派。原 `v2` 请求保持原语义；新 profile 必须显式选择，未匹配的 profile 被拒绝。
- `qualify_scalar.py`：保存一轮真实执行的定向资格检查；`run-r2/` 包含全部输入请求、CLI 原始 stdout/stderr、返回码和逐项结果。

`source/checked_edit.py`、`source/masked_readout.py` 与基线原件逐字节一致；`inputs/propose_edit.original.py` 保留 CLI 原件供审阅差分。所有文件的大小和 SHA-256 记录在 `MANIFEST.json`。

## 精确算术语义

新 profile：`hepta.phone-readout.scalar-f32-separate-mul-add.reference.v1`。

1. 接受严格为 28×71、行主序的 IEEE-754 binary32 小端权重字节。
2. 每个输入 feature 先转换为 binary32；不能表示为有限值则拒绝。
3. 每个 head 从正零开始，按列 0 至 70 的顺序计算。每次乘法后单独舍入到 binary32，每次加法后也单独舍入到 binary32。
4. 用该参考算术对原始权重和候选权重分别重算。同一请求的已知标签、未知掩码、保护掩码、验证行、动作候选集合、门限、最小间隔、更新预算保持原值。
5. 返回值 `selected_sha256` 是最终选择的字节；若拒绝，它必须等于 `original_sha256`。`candidate_sha256` 只保留原解算器曾提出的临时候选，不能据此采用模型。内层 `stored_weight_f64_proposal.accepted` 也不是最终接受条件。

这里的算术模型来自已发布 B1 提取器的原参考复放。复放匹配不等于所有 Hexagon 构建都禁用 FMA 或重排；实际 DSP 算子源码及其完整编译 flags 尚未在已核资料中取得。原 JNI backend 校验参数位模式，combined builder 引用既有 op package／bank，二者不足以证明 DSP 乘加指令的舍入契约。因此以下资格均保持 false：`hexagon_compiler_arithmetic_contract_verified`、`edited_device_differential_qualified`、`hardware_precision_observed`、`device_validated`、`business_adoption_allowed`。

## 请求与运行

沿用原 request 的全部字段，仅把 `schema` 设为 `hepta.phone-stem.frozen-scalar-f32-edit-request.v1` 并加入：

```json
{"arithmetic_profile":"hepta.phone-readout.scalar-f32-separate-mul-add.reference.v1"}
```

完整请求仍须包含 original SHA、features、targets、mask、protection、training_episode_ids、validation 和 max_stored_update_norm，并把完整请求文件的 SHA-256 传给原 CLI。不得为了让真实 B1 通过而填写猜测的验证标签、保护集合或预算。既有输出文件不覆盖；相同路径输入输出不允许。

```bash
python3 -B tools/propose_edit.py \
  --request REQUEST.json \
  --request-sha256 REQUEST_SHA256 \
  --original ORIGINAL.bin \
  --candidate CANDIDATE.bin \
  --report REPORT.json
```

依赖仍是原编辑器使用的 NumPy。已记录的资格检查环境是 Python 3.12.16 / NumPy 2.3.5。重放时在本目录执行下面命令，并选择一个尚不存在的输出目录；已完成的 `run-r2` 原件不能覆盖。

```bash
python3 -B qualify_scalar.py --out replay-new
```

## 执行器重建与证据完整性

首次 run-r1 曾实际通过 11 项检查，但封存前本地执行器重建，逐项原始文件和首版 qualifier 丢失。该事实及仍保有的工具观察保存在 RECOVERY.json 与 recovery/，没有重建或冒充原 run-r1 文件。新增模块与 CLI 已从保有的完整工具文本恢复，其 SHA-256 与 run-r1 报告完全相同；原始源码先写入独立 Git tree 后，重建 qualifier 并新执行 run-r2。run-r2 的完整输入、数值结果、CLI 原始 stdout/stderr、返回码及外层执行原件均已保存。两次运行不能合并为更多真实 episode 或独立能力证据。

## 已执行结果

`run-r2/RESULT.json`：11 项通过，所有原始输入和被测源码在运行前后字节不变。

| 检查 | 实际结果 | 含义 |
|---|---|---|
| 原 B1 12 行 × 28 heads | 336 个 binary32 位模式全部相同 | 仅证明这条既有 episode、既有权重的参考复放 |
| 原 F64 累加与该参考复放 | 36 个输出不同，最大绝对差 2.5947878024012994e-7 | 存储 F32 本身不足以确定运行算术 |
| 未完整标注的真实 B1 | 拒绝，拟合调用为 0，原 7952 字节保持 | 4 个正标注、332 个未知；没有新增负例或 heldout |
| 逐加舍入反例 | 原入口得分 0.5000000298023224 并接受；新参考得分 0.4999999701976776 并拒绝 | 相同 0.5 门限，原候选确实发生过编辑 |
| 输入转换反例 | 原入口得分 1.0 并接受；新参考得分 0.0 并拒绝 | F32 输入转换不能被 F64 参考省略 |
| 拟合舍入反例 | 原入口接受；新入口因拟合残差拒绝 | 不仅重新检查验证动作，也重新检查拟合约束 |
| 带保护坐标的合成请求 | 新入口接受，受保护坐标变化为 0 | 仍允许满足同一约束的有限编辑 |
| F64 有限、F32 溢出的输入 | 新入口拒绝，保留原权重 | 拒绝溢出和非有限参考值 |
| 四次实际 CLI 调用 | 新 schema 成功写入／拒绝不写入；旧 schema 保持；错误 profile 拒绝 | 文件发布、返回码及请求绑定在实际进程中观察 |

除前两行的原 B1 观察及其不完整请求外，其余输入都是明确命名的合成数值资格用例。不同的合成 train／validation 标识仅用于检验 API 约束，不能计为独立真实 episode，也不能用于基础模型能力统计。真实训练 episode 数为 0，模型采用数为 0。

## 数据与设备的下一步

原 B1 的 `EDITOR-INPUTS.partial.json` 没有完整保护集合、独立真实验证轨迹或批准预算，本次原样传入时在拟合前被拒绝。可落地的路径是继续从已授权后台虚拟显示器采集有原始证据绑定的真实任务轨迹，分别冻结训练与验证 episode，并显式批准保护坐标、阈值及存储权重更新预算；对完整请求使用新增 profile。通过 HOST 双重验收后，还必须由现有 native writer 对原 flat 参数、Java/config 绑定及 package/graph 重建流程产出设备候选，再完成真实编辑后的设备差分与后台任务验证。不能把候选 readout 文件直接替换为手机的整体参数 bank，也不能混用 GPU 的 4092 参数／28×33 ABI。

本补丁没有改变 HTP 的 316 个 F64 状态、64 state／71 feature／28×71 head 关系，没有证明通用 foundation、HIA owner 集成或跨 app 操作能力。最新研究核对及其对本改动的约束见 `RESEARCH_AUDIT_ZH.md`。
