# 共享学生的 HIA 实机读出

2026-12-26 UTC · [原预案](PROTOCOL.md) · [编译器记录](bootstrap_summary.json) · [内核生成器](hia_source.py) · [主机与编译](native_head.py) · [验证程序](native_trial.py) · [数值](native.json) · [八轮计时](native_times.json)

在 x86-64 Linux 上用同一冻结岭回归头、同一批 142 条请求，真实运行两个 HIA v8 稀疏读出。两个版本分别执行 338 次下一动作选择，各比对 26,364 个 Q24 分数，与独立整数乘法完全一致。与原始浮点学生相比，访问状态上的选择差为零，整条序列差为零。按组平均仍为 79/200。没有增加独立任务或执行工具。

| 版本 | 到原生入口的调用数 | 参数帧与输出字节 | 8 次解码墙钟中位数 |
|---|---:|---:|---:|
| HIA 每次 2 列 | 156 | 35,392,656 | 1,836.51 ms |
| HIA 每次 8 列 | 40 | 11,287,840 | 838.50 ms |
| SciPy 稀疏整数参考 | 本进程 | 不作帧封装 | 15.84 ms |
| SciPy 稀疏浮点参考 | 本进程 | 不作帧封装 | 8.08 ms |

每轮轮换起始方法，先各预热一次。两列与八列配对墙钟比的中位数 2.258，八轮全快。输入特征已经构建，整数权重已量化分片，计时覆盖生成位置、历史状态构造、每步打包、校验、调用、输出复制、选动作及停止。预编译、训练与文本特征不在计时内。整数参考的一个高延迟样本也保留。没有测得 HIA 相对稀疏库的加速，更不能据此声称训练更快。传输为进程内参数帧字节，不代表网络通信。

## 算术与范围

每行 2,135 个原设计坐标后附一个固定为 Q 的终止坐标，权重为零。Q=2²⁴。所有浮点值先按最近偶数转为 Q24。78 个动作分为 39 个两列块或 10 个八列块，后一种末尾补两个零输出，验证后剔除再取全局 argmax。任何一块不合法都不发布动作。

一行最多 2,136 项，特征绝对值不超过 Q，权重绝对值不超过 8Q。任意前缀和绝对值至多 17,088×2⁴⁸，小于 2⁶³。故无符号模 2⁶⁴ 乘加的补码解释与有符号整数累加一致。负值先取绝对值右移 24 位再复原符号，实现朝零截断。主机另核对真实分数范围。人工满幅行专测累加器，不作为合法产品动作得分。每种宽度都执行 18 个满宽输入，分别比较 36 和 144 个任意精度有理数参考分数，15 项原生拒绝均保留输出原字节。独立的超长帧由主机先拒绝。仅使用活跃、不重叠且在调用期间不改变的私有缓冲。

这次是 HIA 数值执行。原 Rust CellHeadV1 还要求绑定身份、版本、分数范围、价值和不确定度等。HeadLearningContractV1 的 64 维统计上限不足以接收这个 2,135 维头。这里没有编造 Rust 对象、运行授权或真实安装。

## 如何复算

使用 [Hepta 工具链](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548) 和 [Chain 引导器](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/8089632b9307882fdade69e20d951bcdcf6d3d15/hia/tools/bootstrap.py)，GNU ld 2.44。此次按 Git 对象核实工具链根和提交，取 108 个原文件作稀疏工作树。前三次分别缺少按需载入模块、实现标识依赖和源码目录标志，均未生成合格编译器。补齐原文件后运行原始引导器，三代一致、变更传播与独立可执行文件自生成通过。B0 由 Python 种子产生，其后用固定的自举编译器。生成器只改变原 HIA 的形状、报文标识和并列输出计算。编译前先由上游检查器验证源程序。该过程未执行全套上游冷启动资格。

在本目录、与[原实验](README.md)相同的数值库环境运行。BOOT、HIA 和 BFCL_DATA 为上述两个固定仓库与数据目录的绝对路径，其中 BOOT 指向 Chain。

~~~bash
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
out=$(mktemp -d)
HIA_TOOLCHAIN_ROOT="$HIA" python3 -B "$BOOT/hia/tools/bootstrap.py" --output "$out/tool"
python3 -B native_trial.py "$BFCL_DATA" "$HIA" "$out/tool/native-compiler" "$out/native.json" "$out/timing.json"
cmp native.json "$out/native.json"
~~~
