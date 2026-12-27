# Fraction-free PSD 证明构造与配对测量

本实现是单独的 Python producer。冻结的 `automatic_congruence.py`、Rust CRT 验证器、原 G/RHS、ridge 目标和输入协议都没有修改。这是标准 Bareiss / Schur 消元的仓库应用，不主张新的通用数学定理。

## 构造不变量

设已经选取的正 pivot 索引集合为 S，δ=det(G_SS)>0，初始 δ=1。未处理的 Schur 块以整数 T=δ·Schur 保存；对应有理消元基底 b_i 以 R_i=δ·b_i 保存。

正 pivot p=T_kk>0 时，更新

    T'_ij = (p T_ij - T_ik T_kj) / δ
    R'_i  = (p R_i  - T_ik R_k) / δ
    δ'    = p

上述等式来自同一 Schur 更新和确定性 minor 恒等式。代码的每次除法都用 divmod 检查余数为零，包含 gcd 归一和 D 的构造；失败是内部算术不变量异常，不被包装成“非 PSD”。

在行 k 的阶段，令 g=gcd(R_k)，输出 primitive 行 C_k=R_k/g，并计算 D_k=δp/g²。因为 b_k G b_kᵀ=p/δ，该式正是原 G 上的整数二次型。δ>0，所以清分母后的符号与冻结 Fraction producer 相同。

若 pivot=0 且剩余 cross 全零，记录零 D 并跳过该坐标，δ 保持最后一个正 pivot。若 pivot<0，或零 pivot 存在非零 cross，则构造原空间负二次型见证并独立验证。所有正例在返回前仍调用未修改的 `verify_congruence(G,C)`，将原矩阵直接相乘核对全部 C G Cᵀ=D。

新 telemetry `maximum_construction_integer_bits` 计量此 producer 显式检查的整数构造中间数，不包含共享独立 verifier 的算术。冻结 baseline 的 `maximum_reduced_word_bits` 计量化简后的 Fraction 数值，二者不能当作相同位宽指标。

## 实际验证

新测试实际通过 8/8，完整输出在 `TEST_RECEIPT_v1.json`。逐一检查了 15,625 个 3×3 小对称整数矩阵，与冻结 Fraction producer 和独立全部 principal minors 判据对照；正例 primitive C/D 逐项相同，负例 primitive 负向量和失败 pivot 也相同。另覆盖跳过零 pivot 后继续消元、65 维低秩、65 维最大 2^70 对角、旧 transform profile 的合法 rank-one 反例、错误输入和算术预算耗尽。

对五个已固定的 Pythia 归档 Gram（特征维度 1、4、16、32、64），两种 producer 的 primitive C/D 全部与冻结 fixture 一致，原 G 没有改变。这是现有数值数组的重放，没有新模型前向。

## 65 维交替测量

计时范围为一次 producer 调用，包含未修改的原矩阵独立验证；不包含文件 I/O、输出比对和提前进行的 gc.collect。先做五规模资格验证，再按 F,B,F,B,F,B 的顺序交替运行三对。

| 重复 | Fraction 构造+验证，秒 | Bareiss 构造+验证，秒 |
|---:|---:|---:|
| 1 | 4.911100019 | 0.917470509 |
| 2 | 4.292656545 | 0.890208058 |
| 3 | 4.231689602 | 0.874338896 |
| 中位数 | 4.292656545 | 0.890208058 |

在这一个固定 65 维 Gram 和本次 Python 环境上，中位数比值为 4.822082。每次 Bareiss 调用检查 95,810 次精确除法，构造中观察到的最大整数位宽为 5,403 bit。完整观测、Python/平台信息和全部源码 SHA256 在 `paired_run_v1/BENCHMARK.json` 与 `measurements.jsonl`。

这证明此输入上的 Python producer 算术成本下降。只有三个重复对，不能推广成所有矩阵的加速保证。原生 Rust 验证器、协议和 C/D 字节完全未变；本次优化不减少 531,806 字节的 64-feature canonical 证明，不证明网络、LLM 质量或去中心化训练速度改善。

## 复现

将三个新 Python 文件与冻结 `automatic_congruence.py` 放在同一个目录，或通过 PYTHONPATH 指向该冻结文件。先运行 `python3 -m unittest -v test_bareiss_congruence.py`，再运行 `python3 benchmark_bareiss.py <native_inputs_directory> <new_output_directory>`。输入清单 SHA256 必须为 `2804fae32da5db685e13fd815d251558051445adf5ed5c40a8fd1181cb03010b`；benchmark 在运行前后核对 producer 源码字节未变。
