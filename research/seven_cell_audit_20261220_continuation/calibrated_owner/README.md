# 校准读出接入：运行与证据

本目录实现已发布 `protocol.json` 和 `CONTRACT.md` 的有限研究接口。固定的 MEM/GRU checkpoint 真实执行，局部 alpha head 经原 `CellOwner.adopt` 和 `PopulationPolicy` 采纳或保留为 HOLD；请求由原 `PopulationSessions` 固定版本。其余六个细胞仍是冻结占位。

本轮源码在本地执行环境离线后，于独立 Hepta runtime 目录重建，再逐文件 SHA256 同步回本地。重建版本有单独的五项组件测试与实际导入路径测试记录。旧 Stage A 测试记录不作为本轮重建版本的运行证据。

## 固定源码

发布完整源码后，从 `artifacts.sources()` 列出的文件复制到独立冻结树，保持仓库相对层级，不复制 `__pycache__`。运行时同时检查源文件内容及已加载 `hepta_cells`、`hepta_pred1` 和本目录 helper 的实际路径。原研究模型来源另核对原 `CANDIDATE_SEAL`、`CALIBRATION_SEAL`、case seal、checkpoint 字节与原冻结源码；当前 owner 扩展源码不能冒充原研究源码。

## 四个独立进程

以下 `FROZEN` 是新 owner 的冻结仓库根，`OUT` 必须是尚不存在的新目录。每一步命令必须在前一步结果被外部记录后执行；程序没有自动贯通四阶段的入口。

```bash
PYTHONPATH="$FROZEN/scripts" python "$FROZEN/research/seven_cell_audit_20261220_continuation/calibrated_owner/run.py" prepare --mode fixture --output "$OUT"
```

导入固定旧研究 profile 时，改用 `--mode import --study ORIGINAL_STUDY --original-tree ORIGINAL_FROZEN_TREE`。只取协议指定 case 和原 alpha；缺文件、seal 不符或原输入 profile 不匹配会直接失败。

独立的拒绝功能夹具改用 `--mode fixture-hold`。它预先固定 source/input seed 为 `8261221/8261222`、候选 alpha 为 `0.0`，每个任务仍为 64 行。被选候选和 uniform 对照有相同的零 head，但 artifact ID、bundle 与候选身份不同。它们都实际执行固定 MEM/GRU；不使用预存 margin。原独立 EVAL 门槛保持不变：零 alpha 给出均匀概率，无法严格优于 uniform，因而被选候选应被 owner 拒绝并保留为 HOLD。如果独立评价意外返回接受，运行会保留失败记录，不改写评价或强制 HOLD。

`fixture-hold` 使用新的输出目录和四个独立阶段，同样先发布、冻结源码，再 prepare 并取得外部 index pin，之后才生成新评价标签。它只检验完整 HOLD 功能分支，不选择研究 case、不重新拟合 alpha，也不更改原 `fixture`、`import` 或准入阈值。既有冻结源码与已完成结果不重写。

```bash
PYTHONPATH="$FROZEN/scripts" python "$FROZEN/research/seven_cell_audit_20261220_continuation/calibrated_owner/run.py" evaluate --output "$OUT" --index-sha256 EXTERNAL_INDEX_SHA256
PYTHONPATH="$FROZEN/scripts" python "$FROZEN/research/seven_cell_audit_20261220_continuation/calibrated_owner/run.py" admit --output "$OUT" --index-sha256 EXTERNAL_INDEX_SHA256 --evaluation-sha256 EXTERNAL_EVALUATION_SHA256
PYTHONPATH="$FROZEN/scripts" python "$FROZEN/research/seven_cell_audit_20261220_continuation/calibrated_owner/run.py" cold --output "$OUT" --index-sha256 EXTERNAL_INDEX_SHA256 --admission-sha256 EXTERNAL_ADMISSION_SHA256
```

| 阶段 | 关键工件 | 行为 |
|---|---|---|
| prepare | `INDEX.json`、`SOURCE.json`、`OBSERVATIONS.json`、原始模型 NPZ、SQLite | 保留无标签输入及真实 source owner 回执；固定候选、uniform 对照和旧请求 |
| evaluate | `EVALUATION.json`、各 panel 的标签与实际 logits | 收到外部 index pin 后才生成新标签；三个 profile 都实际前向；执行预声明门槛 |
| admit | `ADMISSION.json`、`rejections/` | 独立评价绑定到精确 Qualification；实际拒绝缺失/错配/不合格候选；接受时消费原观察 exact set；HOLD 时原观察仍未消费、当前 source 与 epoch 保持；固定新请求，旧请求执行并重放 |
| cold | `COLD_REQUESTS.json` | 新进程从 NPZ、bundle 和 SQLite 恢复旧/新请求，执行新 step；保存两次完整重放回执及前后状态与调用计数；核对实际当前版本和原观察是否仍未消费 |

每阶段失败都保留 attempt 和失败记录；不覆盖同目录后重试。主机启动日志另外保留 argv、开始结束时间、退出码及 stdout/stderr。阶段内部 timing 包含恢复、验证和推理；进程外层计时另外覆盖 Python 启动与关闭。

HOLD 的验收记录包括六次真实拒绝（含被选候选拒绝）、三次完整 exact replay，以及训练 generation、population logical epoch 均保持 `0` 的实际查询。过渡后原两批观察应完整保留；旧请求 warm 和旧/新请求 cold 各产生一批新的 source 观察，因此最终未消费集合应为五批，包含原两批，而不是始终只有两批。新旧请求都继续使用 alpha 为 `1.0` 的 source，被拒绝的零 alpha 候选不得部署。这里批次数与每批样本数分别记录。

`source_forward_costs` 是实际 MEM/GRU 调用与已完成 dense MAC；`completed_readout_dense_mac` 另计实际 1→2 局部 head，即每行 2 MAC，含零权重列。两者均不包含散列、数组验证、非线性或硬件能耗。原 semantic work units 保持输入字节与局部槽位的已有定义。

新准入只检验新生成的有限 panels，不继承原 raw old-guard，不重拟合 alpha，也不因 HOLD 更换 case 或门槛。正 alpha 不产生新的判别信息。本接口不证明 Rust Agentd 集成、动态 source 更新后的重校准、七种已学习能力或 RSI。
