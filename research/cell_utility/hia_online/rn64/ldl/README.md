# LDL159 完整数值回放

[本地预案](PLAN.md) · [核对程序](check.py) · [逐例结果](results.json) · [时钟](timing.json)

已独立完成同一份 50,688 字节 HIA 程序在解释器与原生后端的全部 12 例对照。输出的 63,728 字节机器码与[原编译回执](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9/research/wsp_continuation_20261225_3b67/native_lsq159_compile_v1/PUBLIC_RESULT.json)逐字同身份。每个输入分别交给固定符号参考、实际 Core 和实际机器码，全部状态码和 36 个缓冲区的长度及完整字节摘要相等。另从每个原生进程退出后的文件取回三份数据直接比对。

| 用例 | 代码 | Core 步数 | 原生调用毫秒 |
|---|---:|---:|---:|
| 混合内点 | 0 | 49,187,656 | 22.798 |
| 共同乘子 | 0 | 38,675,088 | 18.649 |
| 零右端项 | 0 | 48,154,530 | 27.143 |
| 第三块枢轴失败 | 7 | 36,483,662 | 18.099 |
| 三种长度不足 | 3 | 各 15 | 各低于 .011 |
| 非有限输入 | 1 | 635,387 | .285 |
| 负乘子 | 5 | 635,538 | .277 |
| 非对称矩阵 | 6 | 1,273,754 | .789 |
| 首个零枢轴 | 7 | 1,274,056 | .570 |
| 首次相加溢出 | 2 | 1,274,118 | .502 |

三个成功例和晚期拒绝例共四个超过默认一千万步。全部 12 次解释执行合计 177,593,834 步，每个都在原固定菜单的静态上界 90,911,072 以下。晚期拒绝已经改写工作区前缀，九次拒绝均未改写最终输出。这里只检查约定的矩阵和拒绝输入，符号参考没有给出一般非精确浮点求解的答案。

完整研究脚本墙钟 558.48 秒。原生进程合计 2.811 秒，内层计时 .0891 秒，参考进程 553.37 秒。各执行一次，外层时间包含子进程、数据准备和快照。解释器作为对应语义的参考，不是训练时间基线。这轮没有验证新的模型或速度收益。

## 重建记录

第一次装配只提取包和文档，缺少 bootstrap 源和工具文件，测试报 3 项资源错误。补齐同一 Git 修订的 159 项外部构建资源后，原 12 项小型测试全部通过。此后执行完整 LDL。另用[重建脚本](stage.sh)在独立目录从零恢复并再次运行 12 项小型测试，三项安装身份均符合要求。检查报告中的安装身份涵盖包及运行时声明的资源，不含目录下的全部附加文档。

使用 [Hepta](https://github.com/TrillionniumFoundation/Hepta/tree/4c1b7b8775acbbf4d68b36a42a313bb3a362e7a3) 仓库及[研究输入目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/918ad4a2ba1077d6bc90c16304ecc83d4fee0ef9/research/wsp_continuation_20261225_3b67)，在 cell_utility 下运行。STAGED 和 OUT 均为新目录。需要相同 Linux x86-64、Python 3.12.16 及 ld 环境，原生映像不同即停止。

```sh
bash hia_online/rn64/ldl/stage.sh "$HEPTA" "$HN" "$STAGED"
PYTHONPATH="$STAGED" python -B -m hia_online.rn64.ldl.check "$HN" "$OUT"
cmp "$OUT/results.json" hia_online/rn64/ldl/results.json
python -B -m unittest hia_online.rn64.ldl.test_results
```

本地回放没有使用原远程队列或重写其状态。解释器执行的是已审研究配置，仅对借用缓冲区的目标调用生效。
