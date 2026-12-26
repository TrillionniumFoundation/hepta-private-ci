# HIA 重放实际 E6 权重时，逐字不同仍可能给出相同动作

[预案](PLAN.md) · [算术复核](results.json) · [原生头部](head_results.json) · [计时](head_timing.json)

使用 [Hepta f33d8da3](https://github.com/TrillionniumFoundation/Hepta/tree/f33d8da316de8fdf27b504371f1a5310997ff548) 工具直接导入固定的 HIA 汇编，编译出的原生文件 34,712 字节，摘要与[主线资格记录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/11384a64bf228797babdd9f87c954e6e14ba0f5c/research/wsp_continuation_20261225_3b67/rn64_primitives)一致。使用工具自带 Core 与原生进程各跑两轮，每轮 203 次加法、202 次乘法和 75 次点积，四轮共 1,920 次观察。全部与独立有理数参考的返回状态及缓冲区身份相同。[算术计时](timing.json)包括构建和独立进程执行。这里重放了程序与案例，未恢复旧运行器环境。

## 真实残差

重做[首版拟合](../../budget159/README.md)，两套原始候选逐字相同。对 64 个已见测试世界的全部 31,475 个费用状态分别重算。每个候选有 94,425 行，每行的顺序点积和父分相加分两次交给实际 HIA 实现。总共 377,700 次原生调用均通过状态和全部输入输出缓冲区摘要核对。其中 768 次根部调用另用逐操作有理数格点搜索复核。其余期望由不融合的逐步双精度标量给出。每行另用大整数把输入二进制有理数按实数完整相乘相加，原终止分数保持不变。

| 对原 NumPy 矩阵向量乘 | 点积字不同 | 加父分后不同 | 最大绝对分差 | 最终动作不同 |
|---|---:|---:|---:|---:|
| 直接解 | 70,325 | 58,901 | 2.78×10⁻¹⁶ | 0 |
| Adam | 73,601 | 59,854 | 3.33×10⁻¹⁶ | 0 |

两方法共 62,950 次六选一，三套算法的动作都一致。用原拟合律计算的根收益分布也都相同。该结果只覆盖这批参数和输入。没有运行全 HIA 编码器，未证明任意实数模型、GPU 或其他数值后端都能同样执行。

**反例**取一行前三个系数 1/4、2⁻⁵⁶、−1/4，其余补零。前三个特征均为一，父分为零。这行的范数在原半径内。顺序相加先丢掉小项，最后恰为零。按实数相加得 2⁻⁵⁶。当最强终止分为零、没有更优的合法动作时，前者按编号停止，后者继续。原生 HIA 也执行了这两个额外调用。该构造说明算术边界，未主张该特征来自上游真实世界。

## 如何使用

把舍入顺序、特征坐标顺序、父分和并列裁决写入执行规范。若多个端点使用不同快速核，只有胜出下界严格高于全部合法竞争者上界时才可直接承认动作，否则回到同一个确定性实现。按概率结算时仍须核对概率本身。原生调用含外部函数开销合计 5.70 秒，但进程和缓冲区往返达 531.92 秒，整套算术和模型核查约 609.81 秒，另有 28.65 秒构建拟合。不能把调用内核时间写成端到端时间。

从研究根目录按首版环境运行。RN_SRC 为主线 rn64_primitives 根目录，HEPTA 为上列干净工具仓库。输出均为新目录。

```sh
python -B -m hia_online.rn64.replay "$HEPTA" "$RN_SRC" "$ARITH_OUT"
cmp hia_online/rn64/results.json "$ARITH_OUT/results.json"
python -B -m hia_online.rn64.head "$HEPTA" "$RN_SRC" "$E6_SRC" "$E6_CHECKPOINT" "$HEAD_OUT"
cmp hia_online/rn64/head_results.json "$HEAD_OUT/results.json"
python -B -m unittest hia_online.rn64.test_arithmetic
```
