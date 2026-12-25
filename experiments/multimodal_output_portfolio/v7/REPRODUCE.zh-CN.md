# 复现与验收

在仓库根目录开始。Python 不启用 `-O`。本批使用 Linux、Rust 1.96、Python 3.12 和 NumPy 2.3.5 做独立测试。受限语音侧使用 Python 3.14、PyTorch 2.13.0 的 CPU 路径、NumPy、Pillow 和 FFmpeg。原生真实参数回放的 Rust 工具链另见 [TRAINED_CELLS](runtime/TRAINED_CELLS.md)。

## 无需媒体的复核

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
exp="$PWD/experiments/multimodal_output_portfolio/v7"
work=$(mktemp -d)
(cd codex-rs && just test --locked -p codex-hepta-ndu)
python3 -B -m unittest discover -s qa/ndu-grounded-generation
cd "$exp"
python3 -B theory/check_theory.py
python3 -B theory/check_batch.py results/split.json results/portfolio.json
python3 -B theory/sensor.py
python3 -B round_quota.py
python3 -B tiles.py
python3 -B verify_grid_risk.py
python3 -B verify_reporting.py
python3 -B verify_delivery.py
python3 -B asr/verify.py
rustc --edition=2024 -Dwarnings -O output_bellman_cli.rs -o "$work/solver"
python3 -B verify_output_precision.py "$work/solver"
python3 -B verify_teacher.py "$work/solver"
rustc --edition=2024 -Dwarnings --test runtime/batch_tiles.rs -o "$work/batch-tests"
"$work/batch-tests"
python3 -B runtime/check_joint_cells.py
```

本轮 NDU 包通过 162 项，生成回归通过 50 项，独立批量分配器通过 8 项。后者含 640 组小规模穷举。生成回归中的故障注入会打印拒绝样本，判断用测试进程的结果。`runtime/check_joint_cells.py` 需要当前工作区依赖已缓存。Rust 与 HIA 的完整使用方法见 [原生回放](runtime/README.zh-CN.md)。历史提交清单复算见[仓库审计](AUDIT.zh-CN.md)。

[教师对照](results/teacher_parity.json)核验 6,144 个问题、50,174 个合法 Q。教师使用三槽、四路、16 种成功状态的有限生成模型。学习器以 21 维特征、64 维隐层和 4 个增益读出构成，参数 1,668 个，每种子 768 个训练输入、1,600 次更新。每个种子各有 1,024 个同分布和 1,024 个偏移输入。用以下命令在独立工作目录重新训练合成模型并复核保护规则。

```sh
(cd "$work" && python3 -B "$exp/distill.py" && mv result.json local.json)
(cd "$work" && python3 -B "$exp/guard.py" && mv result.json guard.json)
(cd "$work" && python3 -B "$exp/check_guard.py")
(cd "$work" && python3 -B "$exp/harmonic_guard.py")
```

### 云端任务归属

优先尝试 HeptaRuntime 入口。Colab 返回 `NO_READY_ACCOUNT`。单独蒸馏的 Kaggle 请求 `ndu-omni-kaggle-cpu-6bbc1cf004eed10581359ef4` 提交返回 HTTP 错误，最后一次核查为 `RECONCILIATION_REQUIRED`，提交是否到达平台未确认。没有自动复投该请求或把它计为成功。

带策略保护的独立任务 `ndu-omni-kaggle-cpu-cc6e2d70aa2974ef802a5f1f` 在 Kaggle CPU 完成并收取，见[路由状态及摘要](results/kaggle.json)。此任务包含训练和保护规则。云结果与本地 [guard.json](results/guard.json) 的 1,243 字节及 SHA-256 完全相同。以下代码只创建可复算的单文件输入。

```sh
python3 - "$work/job.py" <<'PY'
import hashlib
from pathlib import Path
import sys
p=Path('distill.py').read_text().split('if __name__')[0]
job=p+'\n'+Path('guard.py').read_text()
assert hashlib.sha256(job.encode()).hexdigest()=='cc6e2d70aa2974ef802a5f1f52c763fe939c05d6ec2e0bcbd7dbc372267b50cf'
Path(sys.argv[1]).write_text(job)
PY
```

## 持有 GRID 数据和冻结模型的机器

使用本地已有且获准的 `GRID_ROOT`，包含 PACKETS、原始 MPEG、CENSORED_CTC 三个分组、ASR 表和声学模型代码及权重。机器上不可缺少 `asr/replay_asr.py` 校验的模块和模型。`RUN` 指定新输出路径，脚本不会覆盖已有研究目录。所有路径用绝对路径。以下命令在本目录执行。

```sh
python3 -B joint.py "$GRID_ROOT" "$RUN"
python3 -B split_control.py "$GRID_ROOT" "$RUN"
python3 -B deliver.py "$GRID_ROOT" "$RUN"
export PREFIX_DIR="$RUN/prefix"
python3 -B prefix.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B prefix_train.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B portfolio.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B feedback.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B tile_policy.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B interactions.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B hybrid_replay.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B order_study.py "$GRID_ROOT" "$PREFIX_DIR"
python3 -B live_feedback.py "$GRID_ROOT" "$PREFIX_DIR" locked-run locked
python3 -B live_feedback.py "$GRID_ROOT" "$PREFIX_DIR" joint-pre pre
python3 -B live_feedback.py "$GRID_ROOT" "$PREFIX_DIR" joint-post post
```

语音实跑从原始录音分别抽取每个已购时长。`locked` 只允许文字刷新，`pre` 和 `post` 同时执行追加观察和稀疏解码。`joint.py` 的第一轮训练使用完整公共包，严格首秒输入由 `prefix.py` 单独生成。各脚本在当前进程结束时打印汇总 JSON。部分运行以依赖定义合并的标准输入执行，后续独立重放也使用了按上述目录组织的真实 Python 导入。读出层和批次原生核验分别见 [Rust 双模型](runtime/TRAINED_CELLS.md) 与 [批次优化](runtime/BATCH_TILES.md)。原双时点语音重算见 [ASR](asr/README.zh-CN.md)。

重复运行使用相同权重、相同种子和相同样本。模型摘要、原始输入身份或计费口径改变时，应重跑相应比较。跨 PyTorch 版本有浮点差异，接近并列的决策可能变化。`results/` 与 `runtime/` 中的汇总足以复核预算、总计、对照和已记录的相对误差。完整自然数据重训需要上述受限数据。没有将录音、人脸、逐请求记录、权重或账号材料纳入 Git。
