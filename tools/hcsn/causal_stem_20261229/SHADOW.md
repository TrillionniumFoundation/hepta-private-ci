# HIA 读出、预测延迟和进程中断实验

四个实际权重包各输入相同的 **4 个合成事件**。CPU 运行 HCSN 稠密主体，每层用 HIA v9 更新两状态，七头另用新编译的 `q24_head` 计算。权重、偏置和隐藏值先按最近偶数转为 Q24。内核按 Q48 累加偏置和点积，最后做一次有符号向零除法。此处复用了 [CellHeadV1 的计算顺序](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/caa241095262e045e09579f432bddcd15f311e22/codex-rs/hepta-neuron/src/cell_head.rs#L152-L186)。仅模拟其动作分数，未安装 Rust CellHead 的价值行、不确定性行或状态所有者。主机预检每行绝对和以保证 i64 安全，并用 Python 宽整数逐项复核。超出该范围的输入会拒绝。

| 基座 | 实际改变的 PRED 系数 | 目标偏差，Q24 整数 | 保护点偏移，Q24 整数 | 第三步新旧预测差，Q24 整数 | HIA 与 F32 最大绝对差 | 状态对数 |
|---|---:|---:|---:|---:|---:|---:|
| compact | 192 | +5 | +5 | 546,608 | 9.54×10⁻⁷ | 4,608 |
| 0.1B | 1,024 | −6 | −5 | 545,177 | 1.17×10⁻⁶ | 98,304 |
| 0.5B | 2,048 | −7 | −5 | 545,367 | 1.73×10⁻⁶ | 245,760 |
| 1B | 2,560 | −1 | −2 | 544,916 | 1.55×10⁻⁶ | 389,120 |

每档 112 个生效头分数及 112 个交叉检查分数都精确等于整数参照。F32 差指生效版本与同键的浮点参考之差。目标是在第二个事件的键上将第一项 PRED 提高 1/32，即 524,288 个 Q24 单位，保护第一个键与偏置。表中报告实际增量减目标，保护点漂移另列。共享主干和其他 27 个读出行保持相同，后两步确实消费了改变的行。该变化验证可写性，不评价预测收益。

## 两段提交

1. 第一代计算前两步。drive 为本步 PERC 拼接 MEM，宽度 8。首步 prediction 为零，后续 prediction 读取上一拍的 2×PRED−1 和 MEM。因缺少可信校准，四步全弃权，权限为 DENY_ALL。
2. 子进程将第一代输出、全宽终态和实际第二代权重行随同全部头参数写入一个新快照。文件与目录同步后直接退出，退出码 73，模拟提交完成但外部调用者未收到确认。没有模拟断电或写入中途故障。
3. 另一个进程由原始权重和快照恢复。相同请求返回原回执。分别拒绝同一操作的代次冲突、新操作的旧代、旧前序、旧头、错误来源，均未调用模型。新代的第三步读取旧代第二步的预测，第四步读取新代第三步的预测。重开后重放第二段同样没有额外前向。
4. 单写者使用本机文件与顺序提交，临时文件在实验结束后移除。保留的 JSON 含输入、产物、状态、读出及构建身份和 8 维通道。没有独立见证、并发写者、外部效果、Agentd 接收、真实 Outcome 或生产级回滚防护。当前脚本不替换 Rust 的状态和恢复协议。

## 复现

将 `shadow.py` 与 `stem.py`、`native.py`、`protected.py`、`q24_renewal.hepta` 放在同一实验目录。HIA 指向 [Hepta 编译器检出](https://github.com/TrillionniumFoundation/Hepta/tree/11ce24d78c5e75c00005b2ce5b2dc01227f2f5fc)。需要 Linux x86-64、GNU ld、Python 3.12、NumPy 2.3.5 和各档 `results/<preset>/weights.npz`。以下命令从该实验目录运行并把结果写到新目录。原记录在不同 BLAS 或前端构建下可能有浮点尾数或源码摘要差异。

```bash
export PYTHONPATH="$HIA"
export OPENBLAS_NUM_THREADS=1
mkdir replay-shadow
for size in compact 0.1B 0.5B 1B
do
    python3 -B shadow.py results "$size" > "replay-shadow/$size.json" || exit 1
done
```
