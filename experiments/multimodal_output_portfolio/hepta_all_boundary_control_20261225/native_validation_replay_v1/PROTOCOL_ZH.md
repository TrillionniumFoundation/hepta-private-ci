# HCSNC002：保留的完整 validation 原生执行复核

## 问题与固定范围

旧 72 例原生资格对四个合成观测测试两个实际训练 actor、sampled / greedy 和七条静态路线。其两个 actor 在这四个观测均立即 Emit，因而静态路线的状态推进成功不能替代实际 actor 深层分支的覆盖。本次固定使用原 seed 17 cold joint / warm joint 两个 240-step checkpoint，以及其原 256 个 validation 观测；每模型逐例执行 sampled 与 greedy，共 1,024 例。

本切片只补执行一致性。两模型、两模式和所有 256 行在新执行前固定；没有训练、候选选择、重算收益或读取 517 行 confirmation。保留的旧 validation 已用于选择，不能再次称为独立 holdout。全部科学源、模型参数、原生核心和已通过的 350 个单测不变。旧四个观测的成功与本次 1,024 例的结果分别保留。

## 原件身份与观测恢复

`INPUT_PINS.json` 固定原 34,850,263 字节 ZIP、其 MANIFEST、实际用到的 11 个成员及两个旧导出文件的 SHA256。完整 ZIP 有 455 个唯一成员；成员再同时与固定摘要和原 MANIFEST 对照。原 `selection.json` 仅核验 seed、256 行、confirmation 未执行及两个 model checkpoint 的身份，不重新选择候选。

禁止调用原 `study_data.load_split()`：它先打开完整 1,797 行 digits 数据。改为只读已保留 validation 输出的指定 NPZ 数组及对应原 PNG。每个历史实际路线的 PNG 必须存在于完整命名空间，其 SHA 必须等于原 law 数组保存的 SHA；PNG 必须是 L 模式、8×8，实际解码的 uint8 必须逐字等于保留的 lazy 输出。全四个 model/mode 面板共核验 1,024 份 PNG；它们的 32 个可见像素必须完全相同。

原输入的每个可见像素是 `k / 16`，`k ∈ {0,…,16}`。以整数商余数计算 `RNE(255k/16)` 的 17 项映射，先确认其单射，再要求每个保留 uint8 恰好属于该映射。只接受唯一逆像；不接受近似 round、最近邻或任意像素容差。恢复值均为精确 dyadic F64；32 个未知输入位置固定为正零。这样使用的只是已经观测的像素，不读取缺失目标或标签。cold/warm 原 token uniforms 与两个 policy uniforms 必须 F64 字逐一相同；原索引顺序完整保留。

每份 HCSNI002 请求严格 580 字节：8 字节 magic、BE u32 模式、32 字节输入来源摘要、64 个 LE F64 观测，以及 token / 两个 policy uniform。来源摘要绑定 `hepta.retained-validation.observed-image.v1\0`、BE u32 原样本索引和 64 个 F64 字。sampled 使用原共同随机数；greedy 按原生合同把不消费的两个 policy uniform 编为零，token uniform 仍为原值。512 份请求被两个模型原样复用。

## 固定二进制与模型链

唯一允许的二进制是旧 `hcsn_qvi_all_boundary_control_probe`，SHA256 为 `223bba3ed83efcaf9517069775e717462feb3e30afa03520507911cc01ff482b`；原发布为 `ec98d219df36b6fc52ce1829fca19266ca4bf4e6`。找不到此实际原件即停止，不编译一个新二进制冒充原件。

调用为 `binary model.hcsno control.hcsnc expected_binding.json`，stdin 传一个请求。每模型固定使用已经资格过的 7,208 字节 HCSNO002、648 字节 HCSNC002 及 380 字节独立 binding。Python 比较前复用旧的 Adam 恢复和模型字绑定，核对 240 / 120-step 原训练 ZIP、续接历史、normalizer、模型身份与全部实际 F64 字。准备阶段只复制既有导出，不重新导出、不更新参数。

发布前自查发现旧 `admitted_original` 会解压验证训练 ZIP 的所有成员，其中含完整 `inputs/digits_inputs.npz`；初稿 manifest `0be04f96…` 已完整保留且从未执行。当前新增 `checkpoint_admission.py` 只对外层 ZIP 的完整不透明字节做既有 SHA 核验，再只解压 MANIFEST、run_summary 和 checkpoint 三项；不打开、解压或解析内嵌 digits NPZ。公开 receipt 必须与旧导出 manifest 的摘要相同，selected checkpoint / summary 再与原 manifest 一致。窄 admission 以有限作用域替换旧 helper 的 admission 回调，随后恢复；旧 Adam / 参数字比较和科学算子均不变。回执明确记录实际打开的成员，不能声称这次重算了全部内层成员的哈希。

新原生任务只携带这些模型、512 份请求、固定 runner 与包 manifest，不携带历史答案、PNG、标签、目标或 reward 数组。运行前后均核二进制及整个包身份。

## 一次完整执行与原件保留

冻结后依次进行三个工程步骤，均使用全新输出目录：

1. `prepare_replay.py` 核原件和 PNG，恢复观测并打包；模型 forward 为零。
2. `run_native_replay.py` 按 cold、warm，再按原 row 0–255、mode 0、1 的固定顺序调用同一二进制 1,024 次。每例 wall timeout 30 秒、整批 600 秒。逐例保留原 stdout / stderr、请求摘要、退出码和耗时，journal 每行 fsync。失败或超时保留原件；没有自动重试。完整原件 manifest 只在结束时生成，不把不完整前缀视作成功。
3. `compare_validation_replay.py` 先核所有原生原件及固定矩阵，再对每例只调用一次原 NumPy lazy inference。代理包装仅记录实际调用并委托一次，不自行重新实现 QVI。记录所有病例，数值失败不触发新的抽样或模式选择。

本次本地比较环境固定 CPython 3.12.16、NumPy 2.3.5、Pillow 13.0.0。原生宿主另记环境和实际二进制身份；本切片不据此给出硬件公平速度结论。预期计算量来自旧原件，不能预先写成新原生结果：128 次 16-tick refinement，即 2,048 个 QVI tick-example；1,152 次 controller、1,024 次初始化及最终配对 head，抽象费用合计 6,272。

## 比较与接受规则

逐例保存 native 原始 JSON、580 字节请求、完整 reference NPZ、逐项差异 JSON 和由 native uint8 实际编码的 PNG。新 PNG 要实际解码验证；其压缩文件字节不要求等于旧 Pillow 编码，但像素必须完全相等。

- 身份、模式、uniform 与观测 F64 字、route、depth、分类 token、64 个 uint8、全部整数费用和调用计数必须精确相等。
- 比较初态、每个已访问 controller 前状态及终态的全部 400 个存储坐标；400 受每 cell 质量和为一的八条约束。固定二进制不导出每个内部 tick 的状态，本次不声称逐 tick 中间轨迹覆盖。
- 比较 encoder 5、boundary readout 8、head 42、token law 10、连续图像 64、累计 event 8、mass error，以及每个 controller 的 15 输入、3 logits、3 概率。沿用旧缩放误差容限 `1e-10`，分母为 `max(1, |reference|, |native|)`；不得因首次差异改松。
- 同时要求质量非负、各 cell 质量和为一、boundary 在真实域内，action / token law 非负并归一。模式间初态 native 字摘要必须相同；不要求跨语言舍入结果的状态摘要相同。
- 每条历史 route、depth、token、uint8、费用必须同时与新 native 和新 singleton NumPy 相等；旧 logits 与新两实现使用同一数值容限。旧 greedy 的十类 law 也比较。旧 batch BLAS 与 singleton 若出现临界差异，按失败保留，不能改共同随机数。
- sampled 每次实际非终端决策及所有 token 记录参考 / native CDF 差和原 uniform 到边界的距离；用 `u >= CDF` 检验实际类别，最后 CDF 明确为一。greedy 记录最大与次大 logits 的差、跨实现误差和最小索引 tie 规则。depth 2 强制 Emit 单独标明，仍真实执行和支付 controller。

单例费率固定 `4 + 17 × depth`，预算 38；depth 0 / 1 / 2 分别费 4 / 21 / 38。每次 Continue 先支付 controller 1，再支付 16 ticks，保留下一次 controller + 配对 head 的 3 单位；最终 head 只执行一次且支付 2。每条深度 2 路径第三次 controller 强制 Emit 仍收费 1。

仅当 1,024 例完整、所有上述检查通过且计数与原件一致，才称此固定 validation 矩阵执行复核通过。CDF 记录只是实际原 uniform 上的诊断，不是所有浮点临界点、所有随机种子或所有输入的逐位等价证明。

旧原件深度计数如下，完整保留零深层的 warm greedy，不作删选：

| 面板 | depth 0 | depth 1 | depth 2 | 原 mean work |
|---|---:|---:|---:|---:|
| cold sampled | 222 | 4 | 30 | 8.25 |
| cold greedy | 226 | 1 | 29 | 7.91796875 |
| warm sampled | 251 | 5 | 0 | 4.33203125 |
| warm greedy | 256 | 0 | 0 | 4 |

## 冻结后命令

以下路径以任务目录 `TASK=/tmp/hepta_ndu_29c21622cfa1` 表示；`FREEZE` 是根代理实际发布且核对的本目录 commit，`BINARY` 是已核验原件路径。任何步骤不得在源码 / 协议发布前执行。

```bash
python "$REPLAY/prepare_replay.py" \
  --validation-archive "$TASK/all_boundary_validation_20261225/all8_seed17_training_validation_originals_20261225.zip" \
  --exports-root "$TASK/native_all8_control_validation_20261225" \
  --source-freeze-commit "$FREEZE" --output "$TASK/native_validation_replay_prepared_v1"
python "$PACKAGE/run_native_replay.py" --binary "$BINARY" --package "$PACKAGE" \
  --package-manifest-sha256 "$PACKAGE_SHA" --output "$NATIVE_OUTPUT"
python "$REPLAY/compare_validation_replay.py" \
  --validation-archive "$TASK/all_boundary_validation_20261225/all8_seed17_training_validation_originals_20261225.zip" \
  --prepared "$TASK/native_validation_replay_prepared_v1" --native "$NATIVE_OUTPUT" \
  --native-manifest-sha256 "$NATIVE_SHA" --study "$REPLAY/.." \
  --models "$TASK/native_all8_control_validation_20261225/MODELS_NUMPY_COMPARISON.json" \
  --output "$TASK/native_validation_replay_comparison_v1"
```

发布前只做 AST / compile 和既有 codespell 检查。本协议不激活生产权限、不改变 HIA / MP1 边界，也不把研究资格路径当作全模态自然语义效果或 Merton 全局最优的证明。
