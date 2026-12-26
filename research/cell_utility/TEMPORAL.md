# 原生 Hepta Neuron 时间状态的增量价值

**结论**　保留历史的 Sparse 在双头条件下，比同宽、同驱动、零衰减的 Sparse 多 0.34 和 0.52 个百分点。两个任务域都低于同宽的普通指数历史。航空单头的历史版本反而低 0.42 个百分点。此处没有证据支持默认启用该配置。

这是看过其他实验后追加的诊断。复用 [协议](PROTOCOL.md) 前 2/3 任务中两位教师的成功轨迹，在这些已暴露的训练任务做四折交叉拟合。未加载 o4-mini 轨迹，未用协议的评估任务拟合或打分。每个任务的全部动作、试次、教师同折，以任务摘要排序的序号模四分组。按任务等权测下一动作准确率，平局计错。该指标没有测工具参数、闭环完成率或在线自我改进。

## 执行范围

从本次工作树 [hepta-neuron](../../codex-rs/hepta-neuron/src/lib.rs) 重新编译 Rust 库，源目录 Git tree 为 `0937e89f84de7283fe8145fff11a7dd9edd1b698`，与本次审计主线一致。[离线驱动](temporal.rs)直接调用 [sparse_tick](../../codex-rs/hepta-neuron/src/sparse.rs)。两种配置分别在每条 episode 从空 checkpoint 开始，序号和逻辑时钟从 1 递增。逐步检查前后 checkpoint、序号、配置、禁止授权和待校准标记。没有写入生产日志或授予模型执行权限。

| 域 | 训练任务 | 成功 episode | 每配置有效行 | 两配置 tick 合计 | 历史配置资格投影 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 航空 | 28 | 140 | 1,583 | 3,166 | 587 |
| 零售 | 75 | 491 | 6,142 | 12,284 | 2,980 |

每条记录只传入 [prefix.py](prefix.py) 生成的 64 个前缀比特。驱动为当前比特的一半，top-k 为 12，抑制、阈值学习、资格衰减均关闭。两组唯一区别是时间衰减系数取 0 或 1/2。后者递推为

\[
h_t=\operatorname{RNE}(h_{t-1}/2)+2^{23}x_t,\qquad a_t=\operatorname{Top12}(h_t).
\]

RNE 表示最近偶数取整，正值同分按坐标升序。每个分量不超过 \(2^{24}\)。零衰减只移除 Sparse 内部记忆，原前缀仍含之前的动作和已访问集合。稠密指数对照取相同 \(h_t\) 不剪枝，前一帧对照取 \(x_{t-1}/2\)。四个增强组都将对应 64 维特征接在原前缀后，原前缀对照不扩展。

首个全 1 三步探针触发 `sparse transition mismatch`。初版驱动错误地要求投影次数为零。原生实现在累计资格向量的 L1 范数超过 4 时会执行径向投影，此处第二、三步应各触发一次。修正后保留计数，拒绝每步超过一次的投影。[独立整数实现](temporal.py)逐元素核对全部 15,450 次主实验的激活和逐步投影次数。资格向量未作为额外特征。六项测试包含投影、跨 episode 重置、长序列、重复作用域拒绝、平局和取整。完整重跑输出逐字节相同。

## 对照

读出沿用岭系数 4 和受罚偏置。单头池化所有训练行，双头按前序消息来自用户或工具决定。参数用 Q24 最近偶数取整，直接比较 Q48 累积值。每个累积至多 129 项，每项绝对值不超过 \(8\times 2^{48}\)，在有符号 64 位范围内。读出层由 NumPy 完成，没有把 128 维输入送进最多 64 维的原生前缀读出入口。这里验证的原生路径仅覆盖 Neuron 状态更新。

| 域与读出 | 原前缀 | 加零衰减 Sparse | 加历史 Sparse | 加前一帧 | 加稠密指数历史 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 航空单头 | 57.23% | 57.15% | 56.73% | 58.35% | 58.52% |
| 航空双头 | 56.40% | 56.54% | 56.89% | 56.74% | 57.29% |
| 零售单头 | 69.20% | 69.26% | 69.94% | 71.02% | 71.05% |
| 零售双头 | 71.84% | 71.83% | 72.35% | 72.32% | 72.70% |

航空双头相对零衰减逐任务 5 胜、8 负、15 平，正均值受个别任务影响。零售双头为 32 胜、19 负、24 平。稀疏排序可能抛弃有用信号，当前数据不足以将差异归因于某一机制。稀疏与稠密输出在此次实验都以完整向量传输，不能据此推断吞吐优势。[完整结果](temporal_results.json)保留配置、激活和终态摘要、分折统计与逐任务胜负计数。

## 复现

在仓库根、Bash 环境运行。外部变量 TAU 指向协议公开档案的 final 目录。deps 指向同一工具链生成、各依赖仅一个匹配 rlib 的离线依赖目录。用到 rustc 1.95.0、Python 3.12 和 NumPy 2.3.5。本次在现成依赖上重编 Neuron 和入口，未重建整个 Cargo 工作区。

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
src=research/cell_utility
out=$(mktemp -d)
flags=(--edition=2024 -O -L "dependency=$deps")
for crate in codex_hepta_types serde serde_json; do
    libs=("$deps"/lib"$crate"-*.rlib)
    test "${#libs[@]}" -eq 1
    flags+=(--extern "$crate=${libs[0]}")
done
core=("$deps"/libcodex_hepta_infer_core-*.rlib)
test "${#core[@]}" -eq 1
rustc "${flags[@]}" --crate-type=rlib --crate-name codex_hepta_neuron \
    --extern "codex_hepta_infer_core=${core[0]}" codex-rs/hepta-neuron/src/lib.rs \
    -o "$out/libcodex_hepta_neuron.rlib"
export TEMPORAL_BIN="$out/temporal"
rustc "${flags[@]}" --extern "codex_hepta_neuron=$out/libcodex_hepta_neuron.rlib" \
    "$src/temporal.rs" -o "$TEMPORAL_BIN"
python -m unittest discover -s "$src" -p test_temporal.py -v
python "$src/temporal.py" "$TEMPORAL_BIN" | cmp - "$src/temporal_results.json"
```
