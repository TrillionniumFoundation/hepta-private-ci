# 同一更新的两种写法，拿掉逐条 Python 调用后多快

把 direct_cancel_delta 的两种整数算式放进 C 循环。观察到的速度差来自
这组算式、编译器与调用方式。两路执行同一个在线更新。每个时段、每个
输入和所有已锁的建议都核对一致。未引入新标签。概率坐标上半 Brier 的
变步长梯度恰好等于计数加一，简化后的梯度也可以走同一条路径。这里没有
提供神经网络反向传播可以被替代的证据。

每次观测的中位纳秒如下。逐项共 8,714 帧，按时段合并为 474 帧时仍有
8,714 次观测。每项数据含加载指针、间接调用和逐帧核对三个输出字。
复制只把事先备好的结果写回，用于估量循环开销，不从其他计时中扣除。

| 路径 | 时钟 | HIA 计数 | HIA 显式梯度 | C 计数 | C 显式梯度 | 复制 |
|---|---|---:|---:|---:|---:|---:|
| 逐项 | 实耗 | 826.701 | 863.091 | 15.278 | 48.538 | 6.009 |
| 逐项 | 进程 CPU | 788.737 | 822.407 | 13.688 | 44.841 | 6.017 |
| 合并 | 实耗 | 123.447 | 181.800 | 2.073 | 34.443 | .267 |
| 合并 | 进程 CPU | 116.885 | 171.859 | 2.078 | 34.229 | .270 |

三次独立启动，每次预热后循环轮换次序并反排，测十轮，每次计时包含
64 遍。按轮配对，计数减去显式梯度的实耗差值如下。三十轮使用相同观察，
结果不代表独立样本。HIA 逐项时延波动明显。

| 路径 | 计数较快的轮数 | 中位差，纳秒 | 最小至最大 |
|---|---:|---:|---:|
| HIA 逐项 | 17/30 | −46.152 | −352.587 至 228.865 |
| C 逐项 | 30/30 | −33.145 | −49.962 至 −11.211 |
| HIA 合并 | 29/30 | −53.594 | −137.616 至 12.971 |
| C 合并 | 30/30 | −32.124 | −44.774 至 −30.165 |

上次逐帧经 Python 调用时没有观察到相应加速。这次把一批调用放入 C 后
差异可测。组装两种输入的中位实耗，逐项 106.86 毫秒，合并 5.50 毫秒。
HIA 绑定核验 45.27 毫秒，编译 197.66 毫秒。优化 C 编译 114.53 毫秒，
测试循环编译 114.63 毫秒。两个学习核载入共 .385 毫秒，循环载入 .574
毫秒。训练重建 88.21 毫秒，原承诺重放 5.352 秒，包含逐项核验的估计和
重建 9.313 秒。批量只在标签都到达后执行。没有模拟在线到达、设备通信、
排队及计算费用。建表和首次调用的开销足以掩盖单步收益。

## 重建和复验

云端不可用后在 Linux x86-64 重建。Python 3.12.3、Pydantic 2.13.4、
NumPy 2.3.5，GCC 13.3.0 和 GNU ld 2.42。原生编译器与原锁定值逐字节
相同。完整 HIA 构建记录、C 产物和 GCC 标识均与上一环境不同，
结果保留这三项差异。原驱动、源程序、编译参数与绑定保持一致。三个
测试通过，包括空帧和错误结果检查。未重新颁发任何编译器资格。

TOOL 指向 Hepta 的干净检出 f33d8da316de8fdf27b504371f1a5310997ff548，
需有 docs、hepta、tools 和 examples/hia_bootstrap。CHAIN 指向包含
f11f84e83efb62e46dd8e1b23fc58fb041af00ec 的 Trillionnium-Chain，
需预取该版本 hia/toolchain.lock.json、hia/qualification/compiler-binding.json
及 hia/src/verification/q24_ridge_residual.hepta 的对象。PROBE 指向
qualification/trajectory-useful-learning，hia_residual_probe.py 的 SHA-256
为 000d1d9a6a5fccbd6d52677bc4f57b0cc8fdaec4822b303e8e4a970409c5ce27。
CCHIA 指向空工作目录中尚不存在的目标文件。首轮只建 B1 获得了内部
镜像，随后用 B1 编译可执行头得到 E1。复建脚本最初误设版本声明在
文件首，改为核验声明唯一后，独立重建与先前 E1 字节一致。

沿用 direct_cancel_read 的 TAU。在 research/cell_utility 运行以下命令。
跨系统时构建标识变化会使 results.json 逐字节比较失败，可分别核对
training、choice 和 audit。只在相同工具环境要求完整复现。

```sh
export PYTHONPATH="$PWD:$PROBE"
p=neuro_joint.relay.direct_cancel_inside
r=neuro_joint/relay/direct_cancel_inside
python3 -I -S -B "$r/rebuild.py" "$TOOL" "$CCHIA"
python3 -B -m "$p.run" | cmp - "$r/source.json"
for i in 0 1
do
    python3 -B -m "$p.run" audit "$TAU" "$i" | cmp - "$r/results.json"
done
python3 -B -m "$p.run" timing "$TAU" 0
python3 -B -m unittest "$p.test_inside" "$p.test_results"
python3 -B -m "$p.report"
```