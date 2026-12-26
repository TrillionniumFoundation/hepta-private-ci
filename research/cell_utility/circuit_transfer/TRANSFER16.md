# 四端共用语言模型的内部更新

**合并算术和任务收益给出了不同答案。** 16 组 Q24 系数和每次去掉一方后的结果，在设备两个副本、本机整数重算和双精度重算后舍入的结果完全相同。联合 16 维更新在八轮留出中全部低于[未压缩直接解](PROJECTION.md)。同一低秩方案再加一方，分组成绩 3 升 5 降。

[事先固定的条件](TRANSFER16_PLAN.md) · [输入构造](projection_frames.py) · [设备求解](projection_device.py) · [回执核对](projection_check.py) · [四端结果](projection_fleet.json) · [评分](projection_transfer.py) · [逐组留出](projection_transfer.json) · [测试](test_projection_device.py)

### 用哪些量就能合并

令 P 是用零向量与每个单独置位向量，在同一预训练模型上算出的前 16 个右奇异向量。输入只用 65 个公共探针，与任务标签无关。C、E、X、H、Z 见[推导](PROJECTION_MATH.md)。每条示范计算 $A=XP$、$F=2E-HC^T$，对 $A,F,ZP$ 分别按 Q14 最近偶数舍入。四端各处理一个模拟来源，在本机以外计算并返回 $G=A^TA$ 与 $B=A^TF$。用 $L=(ZP)^T(ZP)$。每个接收者按顺序累加三个来源，令 n 为训练数、m 为保护数，解

$$[16(mG+nL)+m\,\operatorname{tr}(G)I] W=16mB.$$

第二次从统计中减去被撤回的一方，并按 n=128 重新组装系数矩阵。不得在旧方程中只扣右端。W 按 Q24 最近偶数舍入，最后实际安装的增量为 $P W (CC^T)^{-1} C$，安装限该次推理进程中的副本。

这与集中应用同一压缩规则精确一致。原方法没有压缩，正则尺度按 172 维而非 16 维能量定义，原方法还有参数选择。二者的差距不能全归因于秩或量化。均值对照为各端单独按同一保护和正则规则拟合再平均三个 Q24 系数矩阵。

### 真实作业和数值证据

四个已配置端点由同一操作者控制。三个 Linux 和一台 Mac。标准库脚本通过作业接口传送。由本机准备激活和对比目标，再转发所有来源结果。没有在四台设备各自重新跑预训练模型。每个留出方 h 的另三方参与，h+1 与 h+2 两位接收者分别完整求解，再各自扣除 h+3，编号模 4。回执日志仅保留摘要、状态、字节和耗时。没有远程删除证明、独立所有人或端到端隐私保证。

| 阶段 | 作业 | 输入脚本 B | 输出 B | 工作内核 CPU 合计 ms |
|---|---:|---:|---:|---:|
| 各自生成二阶矩 | 4 | 134,268 | 32,820 | 11.305 |
| 双接收者合并与撤回 | 4 | 297,500 | 44,156 | 152.306 |

三来源学生与两来源学生各 8 组，逐一核对整数法方程、所有分子和行列式摘要。行列式位长 755–765，3,712 个系数与本机独立数值参考的最大绝对舍入差小于 2.977×10⁻⁸。原始 512 个压缩前缀各用 8 字节特征和 1 字节动作，共 4,608 字节。转成逐行 Q14 数据后用有符号 32 位，共 62,464 字节。只算不重复的 8 份发送统计量共 23,552 字节。比发送投影后的每一行少，仍超过紧凑的结构编码。本次真实作业因脚本、复制和编码等成本更高。接收端的[独立分数复核](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/4059bdfd66a0dfeca492ee3598e9a09332987c4b/qualification/trajectory-useful-learning/circuit_transfer/PROJECTED.md)与[不传附加位的复验](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/a213e3f9a52eadcb970b9b68b7422d3dd21b8d0e/qualification/trajectory-useful-learning/circuit_transfer/SELF_CHECK.md)只证明算术。

### 同一 3,914 个公开位置

| 改动 | 分组 % | 工具条件 % | 掩码内正确 | 全词表正确 |
|---|---:|---:|---:|---:|
| 三方联合 | 29.15 | 2.45 | 1,185 | 0 |
| 三方各自拟合取均值 | 29.01 | 2.55 | 1,181 | 0 |
| 扣除一方 | 28.87 | 2.52 | 1,175 | 0 |
| 未压缩直接解 | 45.43 | 8.77 | 1,679 | 0 |

三方联合相对各端取均值，4 升 3 降 1 平。每轮在 345 个保护位置上改变 25–27 个首选，都超过 5% 约束。未参与保护的 329 个位置反而全过，不能据此抵销前者。没有推荐自动压缩、全量合并或支付。

按 [TINY](TINY.md) 和 [PROJECTION](PROJECTION.md) 准备数据和单线程环境。在本地重建同样的聚合结果可运行以下命令。第一行只复算 cases，实际作业的状态和 CPU 时间无法用重跑替换。

~~~sh
python3 -B projection_check.py "$TINY" "$TAU" > recomputed.json
python3 -c 'import json; assert json.load(open("recomputed.json"))["cases"]==json.load(open("projection_fleet.json"))["cases"]'
python3 -B projection_transfer.py "$TINY" "$TAU" | cmp - projection_transfer.json
python3 -B -m unittest test_projection_device test_projection_records
~~~

复现设备流程时先用 projection_frames.py 的 source 模式生成四个独立脚本，按角色分别运行后把标准输出放在同目录的 source0.json 至 source3.json。再运行 merge 模式，按角色生成和执行第二轮。实际状态由作业系统提供，用于额外的回执检查。以上程序不会自动选择设备或传送数据。
