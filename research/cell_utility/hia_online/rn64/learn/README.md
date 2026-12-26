# HIA 实际求解、保存和路由

[预案](PLAN.md) · [原生解](native.json) · [Core](verified.json) · [写回](writeback.json) · [行为](results.json) · [时间](timing.json)

共同 8 端训练统计已通过 HIA 解释器、原生机器码和独立宿主算序对照。原生输出直接进入 E6 的真实归档修改、原 Actor 构造和逐字恢复。在曾经评估的 1,280 个环境中，四组来源规模共 5,120 次行为比较没有发现差异。HIA 的计时明显高于本机 NumPy 直接解，内层时间也高于 256 步 Adam。

## 从训练统计到实际归档

- 按原[训练方案](../../../budget159/shared/README.md)重建各端统计并检查八份输入帧摘要。原 1、2、4、8 份统计的 NumPy 更新摘要再次一致。为每个 49 维系统补四维零特征和零目标，单独加 1/4096 对角惩罚，故子块无耦合，附加参数为零。
- 在固定[原始内核](../ldl/README.md)运行四种真实矩阵。独立宿主逐标量 binary64 的分解只算一次，三条右端分别求解。三个缓冲区原生返回的所有字节都相同。取回实际输出后只取每块前 49 个数，按原半径投影。八端另用 Core 重算，执行 63,233,039 步，三个缓冲区和返回值均匹配。该次解释器进程 270.23 秒。
- 每组投影后都有 147 个字与 NumPy 方案不同，最大坐标差 3.851e−14 以内。四组完整档案各改变 147 个参数，原有保护字段和另外 4,177 个网络参数均保留。原始可达树、剪枝、换价、前缀核验、短缺筛选和最终路由六项不一致次数都为零。旧[1,024 项](../../../budget159/dominance/README.md)八端的 7 次路由变动在原生修改后均保持。未新增独立效果样本。

## 对保存矩阵的数学检查

用实际 binary64 字表示的系统矩阵 Q 和右端 H。用精确整数归并分母，对 Q−μI 用 Bareiss 消元逐步验证全部顺序主子式为正，μ=1/8192。每次除法检查余数为零。对原生未投影输出 X 以有理数复算 R=XQ−Hᵀ。对目标 tr(XQXᵀ)−2 tr(XH)，最优解 X* 满足 X−X*=RQ⁻¹，目标差为 tr(RQ⁻¹Rᵀ)，至多 ‖R‖²/μ，距离平方至多 ‖R‖²/μ²。范数均为 Frobenius 范数。四组最坏目标差上界为 2.72e−28，八端为 1.90e−29。所有解随后都受径向投影影响，证明仅约束投影前的线性求解，不能用于原参数球的最优性或最终行为。

## 单机时间

相同八端输入，三种方式轮换顺序九次。墙钟中位数，毫秒。通用 HIA 每次都为同一矩阵做三次分解，包含人工实现的整数浮点运算。NumPy 与 Adam 从端级充分统计开始计算，HIA 在计时前已得到合并矩阵和期望字节。实际重建报文、执行、核验和投影计入 HIA 总耗时。数据分组、符号对照生成、编译、证书和完整模型写入均未计入这三项求解成本。

| 路径 | 中位毫秒 |
|---|---:|
| NumPy 直接求解和投影 | .286 |
| Adam 256 步 | 22.274 |
| HIA 原生内层 | 46.736 |
| HIA 子进程 | 481.971 |
| HIA 调用和宿主检查 | 482.588 |

与其他计算共用 CPU，不能据此声称其他硬件的时延。原生内层计时包含 FFI，不含快照准备与进程。解释器不参与速度排名。

[重建运行包](../ldl/README.md)后，沿用八端环境并额外导出 HN 和正确的 PYTHONPATH，全新目录分别运行。

```sh
export HN PYTHONPATH="$STAGED"
python -B -m hia_online.rn64.learn.core "$V147" "$E6_SRC" "$V2_PATH" "$R4" "$E6_CHECKPOINT" "$CORE_OUT"
python -B -m hia_online.rn64.learn.behavior "$V147" "$E6_SRC" "$V2_PATH" "$R4" "$E6_CHECKPOINT" "$REPLAY_OUT"
for f in native verified; do cmp "$CORE_OUT/$f.json" "hia_online/rn64/learn/$f.json"; done
for f in results writeback; do cmp "$REPLAY_OUT/$f.json" "hia_online/rn64/learn/$f.json"; done
python -B -m unittest hia_online.rn64.learn.test_solve hia_online.rn64.learn.test_observed
```
