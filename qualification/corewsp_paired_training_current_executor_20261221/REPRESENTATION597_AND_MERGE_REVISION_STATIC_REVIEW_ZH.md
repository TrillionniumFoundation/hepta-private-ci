# 保存 597 状态表示诊断与合并门修复修订的独立静审

本审查在根节点已发出 representation597 唯一请求之后完成，因此属于事后独立源码审查，不是该执行的事前同伴准入。审查未导入目标模块，未调用原公开特征函数、NumPy、Fraction 诊断、Actor、DP、tanh、求解器或新候选。

## 读取范围

完整读取 preparation_v2/geometry.py（7012 B，4e09e40b5f997c191b6d98b74a8d0150ca7184e41a4f68fd650ed77e413afa89）、run_once.py（15745 B，888fd2218a5db17c5e337a78a4358a4d042f891405c031acc1fc033faf0ffd7b）、PROTOCOL_FROZEN.json；并完整读取恢复后新的 MERGE_AND_GATE_REPAIR_THEOREM_ZH.md。输入 pins 在协议中逐项列明，本审查没有第二次读取或重算其数值内容。

## 597 源码范围

1. 固定两世界为 old33_08_train_07 的 319 状态和 exposed128_iid_00 的 278 状态；两世界均已曝光。T 是同 e6 候选相对 R3 的两份既有 exact delta 负状态并集，其余行归 C。程序把每 law 的负 indices 与原 summary 对照，不从相同数量猜测相同集合。
2. 原公开函数从两份已钉原源提取唯一无装饰 public_features。597 次 joint 调用中所用 legacy 调用是原源码语义；独立标量构造逐 43 个 binary64 字核对。其余 42 特征直接从原 forward50 的第 8 个字开始复制，不重新求解析 mass 或 bank。X85 与附加 bias=1 的 XBAR86 分开保存。
3. H48 的同一次 tanh 返回对象、checkpoint、world、行序与 raw forward 来源由各原 H48_IDENTITY 的四组 bytes/SHA 和固定原输入 pins 连接。合并两个保存 H 后才作精确 dyadic 诊断；不宣称这些已舍入字等于实数 tanh。
4. 1128 个无序单元对各遍历 597 行，产生 673416 个绝对差；all 及该行所属 T/C 两个 maxima 分别比较，故 named comparison 为 1346832。遍历顺序和严格大于更新保留最低行 witness。每个 source unit 的 nearest receiver 按完整 D_all、再按单元号选取；不是按最终 NDU 选优。
5. 四维 outgoing 列的平方和与 3/2、2 倍公式只描述固定合并参数化的距离下界与纯 merge 头改动。abs(w_j,a)*D_all 是保存 H 上的代数 merge bound；不包含重算 body、机器 tanh、累加误差，也不构成实际全 Actor 质量结果。
6. aliases 使用有限 float 数值 tuple，明确把两个零号视作同一实数；原输入字仍单独保存。相反 gate 标签重合是有限实数不可分的必要障碍。未发现别名不证明线性可分。
7. 计账是显式命名科学操作，不是全部 Python/解析/哈希或大整数 bit 工作。末尾筛选 min 的额外 Fraction 比较和收尾哈希不应被解释为 CPU 零；实际总 process CPU 已覆盖。协议中科学0项只限其命名项目。
8. 资源为当前有限单进程 30/31 CPU、45 alarm、40 cooperative wall、512 MiB；无独立 parent watchdog 冒充。输出失败前缀可能存在，RESULT、manifest、实际终态须联合解释。成功不能仅由一个早先 stage 字段推出。

在上述明确范围内，未发现需更改结果计算的静态数学或形状错误。没有审阅或复算实际结果数值。

## 合并门修订

恢复后的正文已明确 p=sigmoid(clip(o4,-700,700))。clip 的1-Lipschitz与 sigmoid 的1/4界给两个 terminal 分数的实数变化至多 |delta o4|/2，再另加机器误差；该方向正确。

新旧价值传播段已要求共同状态轴、两组边支持并集的共同无环秩、各实际所选奖励差、终值差初值；零墓地仅用于补质量，不在非终止递推中引入自环。半 L1 的 TV 配合有符号 |V|<=Vmax 时 2Vmax*TV 系数正确。此修订不把更改 law 或 Reset 归入固定 law 动作保留定理。

原恒等式 delta o=w_j(h_k-h_j)+v*g、四维区间解、相对当前与相对原锚点的两个投影中心均保持原独审结论。新构造修改 body，不能引用旧“非Q固定”的 R4 资格。本文仍没有候选、求解、forward 或 NDU 通过事实。

