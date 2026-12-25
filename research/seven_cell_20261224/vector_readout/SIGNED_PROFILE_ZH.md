# Signed affine：预测残差与带符号价值的数值接口

2026-12-25。本文件对应新的 `signed-affine-q24-v1`，不改变已经冻结和评分的
Tetouan/SITE 单位区间读出文件。当前改动关闭数值表达限制，尚未证明新的任务收益。

## 为什么单独建立 profile

原 `readout` 将结果裁剪到 [0,1]，适合明确要求这个范围的输出。
每个 head 是独立的 score，不保证概率语义、头间和为 1 或校准；Tetouan 的分数表示归一化负荷。
新的 Rust 类型使用 `UnitInterval` / `unit_interval`，继续对应同一个 `readout` 导出。
预测残差可以为负，CTRL 的净价值也可以为负；把这些值送入原有界接口会丢失符号和幅度。
新导出 `readout_signed` 返回不经区间裁剪的仿射值。不同符号名与 adapter 可以拒绝错装旧库，
宿主仍须绑定模型、归一化和量纲身份；本文件没有把两种布局混作原49参数 Reader。

[readout_signed.hepta](readout_signed.hepta) 保留原批量预校验与点积结构，改为有符号舍入。
原有界实现是已冻结实验的源码，保留两份是为了可重放；未来产品接口整合仍应复用一个公共实现。
[signed_adapter.py](signed_adapter.py) 复用原 adapter 的实际内存 guards、来源不变性、
失败原子性和输出尾部检查。这个研究 adapter 不自行发布参数或改变默认 Agentd。

## 明确的数值约定

- 形状仍为 rows≤1024、1≤features≤64、1≤heads≤16，buffer extent≤1MiB。
- Q=2^24；输入整数在 [-Q,Q]，编码为 u64 的 `x+Q`；权重和 bias 在 [-8Q,8Q]，
  编码为 u64 的 `w+8Q`。bias 是每个 head 最后一项。
- 输出是 row-major **i64 little-endian Q24**。仅其存储位型按 u64 写入；
  宿主必须按 i64 解码，不能按概率或无符号分数解释。
- C 返回值仍按 u64 接收，高32位 wrapper 状态、低32位 Core 状态；错误代码与原 profile 一致。
- 所有输入和参数在第一次写输出前验证；空行批次也检查全部参数。成功保留输出尾部。

令量化整数为 x_j,w_j,b，则每个输出先计算

`A=bQ+sum_j(w_j*x_j)`，再返回 `round_even(A/Q)`。

每一累加中间值有界于 `8(d+1)Q²≤520Q²<2^58`。
因此 abs(A)、整数乘加及恢复负号均不会遇到 i64 最小值的取反问题。
先对 |A| 做正整数 nearest-ties-even，再恢复符号：最近偶数舍入关于零是奇对称的，
故这与直接对有符号有理数舍入相同。输出范围为 `±8(d+1)Q`，全 profile 为 `±520Q`。
最终 wrap cast 只把已验证 i64 位型写入缓冲区，不是忽略累加溢出。

若实值输入和参数各只做一次最近Q24舍入，输入在[-1,1]、参数在[-8,8]，则
单项误差最多 `9/(2Q)+1/(4Q²)`。再加 bias 和最终舍入：

`|f_Q-f| ≤ (9d+2)/(2Q)+d/(4Q²)`。

这只是一次量化的数值界。训练误差、归一状态更新、分布变化和重新汇总已量化特征的误差另算。
若物理量还原是 `anchor+S*f`，界还需乘 |S|，并加入 anchor 的测量/表示误差。
S 和 anchor 都是宿主模型契约的一部分，不能从输出数值猜测。

## 已执行验证

[本地构建记录](results/signed_local_build.json)固定 Hepta 编译器
`62649f3b05e84ef1309837de52958ca6df8fb923`，直接发射 x86 机器码并由系统工具链接。
[本地测试输出](results/signed_local_tests.txt)记录8项测试通过：
96组随机矩阵同时等于独立 Fraction 与 Python 整数 oracle；正负半单位 ties；
负值及大于1的值不裁剪；最后坐标和空批次；最大形状的正负极值；
非法形状/长度/最后坐标拒绝的原子性；真实 alias/null/extent 检查；宿主域及映像身份检查。
最大形状测试包含16,384个输出。它是有限执行验证，不是通用编译器正确性证明。

复现命令：

```bash
python -B research/seven_cell_20261224/vector_readout/build_signed.py \
  --compiler /path/to/Hepta \
  --out /tmp/hepta-vector/readout_signed.so \
  --receipt /tmp/hepta-vector/signed_build.json
python -B research/seven_cell_20261224/vector_readout/test_signed.py \
  /tmp/hepta-vector/readout_signed.so -v
```

本 profile 没有再次拟合、预测或评分 Tetouan/SITE final。
后续残差实验必须区分增加信息、改变正则化中心和去除最终裁剪三种干预。
若原模型已完整保留当前值，在线性空间中学习持久值残差不自动扩大函数类。

## 普通任务接口的兼容条件

[集成核对](INTEGRATION_GAP_ZH.md)确认旧来源允许±8Q，而本 profile 输入要求±Q；
旧 ordinary observation 的 drive/prediction 又限制在±8Q。
因此完整 signed 合法域不能直接装入旧回执。保守首片可要求每个 head 满足
`abs(bias)+sum(abs(weight))≤8Q`，对实际输入逐坐标检查±Q，保留旧回执范围。
该L1条件保证所有合法输入的仿射值及最近偶数舍入都在±8Q内；它是充分条件，会排除部分
在特定输入上恰好不超界的参数，不能把它称为必要条件或全域兼容。

超出这项保守子域时，需要明确版本化的输出单位、receipt与状态契约。
归一化、head顺序、HIA映像/导出及原owner参数身份都须进入新composition，不能静默改值或沿用旧scalar身份。
当前64维和最多16头是此数值profile的上限，不是stem维数或谱系数量。
