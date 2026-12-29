# 等先验校正实验复现与差额归因

[协议](PLAN.md)和[SOURCES.json](SOURCES.json)在查看本任务观测前已由提交 `dbb03d4c42c05d66cd24333ade47296a13c79134` 固定。只把完整发行回执对应的一次 628 拍算入评分。本地初次运行在已写出超过一百拍后执行环境中断，不能把中断前缀算成另一批独立样本。若留有该前缀，可用 compare_partial.py 对照完整重放。不同数值后端和编译器可能影响位模式，任何差异应单列说明。

## 运行

在相同代码仓库根目录运行。Python 需装有 NumPy，系统需有支持 C++17 的 g++，HIA 指向含 hepta 包的编译器父目录。WEIGHTS 包含 0.1B first 对应的 packed 和 drive。INPUT 中按来源顺序保存 0.csv、1.csv，原字节和换行保持不变。WORK 是已创建的私有工作目录，其中 stream 尚不存在。下列命令按依赖排序。输出和中间材料是否已有发布版本，须另以实际清单核对。

```bash
set -eu
H=tools/hcsn/learn_matched_20261229
export PYTHONPATH="$PWD:$HIA"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python -B "$H/test_matched.py" -v
python -B "$H/matched.py" "$PWD" "$WEIGHTS" "$INPUT" "$WORK/stream" > "$WORK/ISSUED.json"
python -B "$H/evaluate_matched.py" "$INPUT" "$WORK/stream" "$WORK/ISSUED.json" > "$WORK/RESULT.json"
python -B "$H/check_matched.py" "$INPUT" "$WORK/stream" "$WORK/ISSUED.json" "$WORK/RESULT.json" > "$WORK/CROSS.json"
python -B "$H/capacity.py" "$WORK/ISSUED.json" > "$WORK/CAPACITY.json"
python -B "$H/account_matched.py" "$INPUT" "$WORK/stream" "$WORK/ISSUED.json" "$WORK/RESULT.json" > "$WORK/ACCOUNT.json"
python -B "$H/vm_matched.py" "$PWD" "$WEIGHTS" "$INPUT" "$WORK/stream" "$WORK/ISSUED.json" > "$WORK/VM.json"
A=tools/hcsn/learn_anchor_guard_20261229
python -B "$A/test_exact_grid.py" -v
python -B "$A/anchor_guard.py" "$PWD" "$WEIGHTS" "$INPUT" "$WORK/stream" "$WORK/ISSUED.json" --secondary "$WORK/SECOND.json" > "$WORK/GUARD.json"
```

只公开源码、汇总和摘要。完整封存帧、保留向量与行、临时可执行文件、来源原表均留在私有工作目录。纯 Python 校验计算每个样本的信用、五槽聚合及完整分块回归。C++ 独立路径分别重算基础候选和信用、校正、损失。VM 路径完整核对十二槽质量转移与有符号读出，对 PRED 的 F32 打包按各行轮换一个坐标，另检查首拍偏置。原生路径上的全部打包值均与长双精度转换对比。第二次物理重放使用相同的主干实现、控制器与只读缓存，用独立的权重转换复核实际行和历史锚。第二次重放没有独立实现神经网络。

## 混合与读出的事后拆分

这里的拆分只核对已有差值，不产生额外资格。对照臂为 cheap、last 或 chunk。令 u 是前四个固定槽按各自历史权重重新归一的预测。连续臂与对照臂第五槽的预测、实际后验质量分别记作 a、π 和 b、ρ。令其五槽混合预测为 A、B。两臂虽有相同的初始质量 1/5，但过去的结算结果可令 π 与 ρ 不同。逐点有

$$
(A-y)^2-(B-y)^2 =
\left[
\frac{\pi+\rho}{2}(a-b)+
\frac{\pi-\rho}{2}(a+b-2u)
\right](A+B-2y).
$$

右边第一项是平均后验质量下第五槽内容变化的贡献，第二项为后验质量变化的贡献。两者之和精确恢复原分数差，不把它们分别理解成可独立部署的预测器。另用各自同隐藏解析读出，把直接物理损失差分为解析差加连续臂数值变化再减对照臂数值变化。ACCOUNT.json 的正数表示连续臂损失更高，原 RESULT.json 的比较字段则用对照减连续臂。检查器逐提前量核对符号。前段和后段、锚和非锚均保留，不据此改写资格。

[系数与几何说明](GEOMETRY_ZH.md)给出读出方向及条件数值界。资格仅按协议规定的实际损失和保留比较判断。相同行数、相同校正维数和相同先验没有消除外部主干计算与内存开销的差异。
