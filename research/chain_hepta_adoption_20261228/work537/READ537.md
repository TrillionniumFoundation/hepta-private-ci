# P537　TemporalTrace V2 的完整固定区间与可达构造

[Hepta 固定提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798) 新增了[整数增量界和两个可达点](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/research/cell_system_review_20261229/continuation_7ecbb/TEMPORAL_V2_GAIN_DERIVATION.md)。这里推导[实际整数核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/a73eafa8c5b99c4383c07b321d3d71b3c6f9c798/codex-rs/hepta-neuron/src/temporal_trace_v2.rs)的全部固定状态，逐个给出有限的初始化构造。仅讨论单个坐标的正常数值递推。

## 1　固定点个数与归宿

**[已验证]** 记 $F=2^{37}$、$H=2^{27}$、$T=86,400,000,000$，合法整数驱动 $|d|\le H$，$D=Fd$，时间常数 $1\le\tau\le T$，时钟差 $h\ge1$。下面的截断均朝零。时间单位为微秒。更新为

$$X^+=\operatorname{trunc}_0\frac{\tau X+hD}{\tau+h}.$$

令 $C=\lceil\tau/h\rceil$，有 $1\le C\le T<F$。固定集是闭区间内的全部整数

- $d>0$ 时为 $[D-C,D]$。
- $d<0$ 时为 $[D,D+C]$。
- $d=0$ 时仅有 0。

证明取正驱动。$X>D$ 时凸组合严格小于 X 且至少为 D。$X\le0$ 时，向零截断后的结果也严格大于 X。对边界 $X=0$，注意 $hD/(\tau+h)\ge F/(T+1)>1$。若 $0<X\le D$，固定当且仅当 $h(D-X)<\tau+h$，即 $0\le D-X\le C$。对负驱动用奇对称，零驱动用非零整数绝对值严格下降。故非零驱动有 $C+1$ 个固定状态，最多 86,400,000,001 个。

映射保序，固定区间之外的状态每步至少朝该区间前进一个整数单位，且不能越过相邻端点。给定不变的 h、τ、d，在有足够更新步数的数学迭代中，归宿是把初始状态截到固定区间。实际实现受剩余时钟和序列号范围约束，此处不承诺每个已启动会话都有足够时钟余量。若重复时钟差周期，则所有步共同固定的状态取这些区间的交集，由周期中的最大时钟差决定。这句话只涉及共同固定集。

## 2　任意指定固定点的初值构造

**[已验证]** 选择任意 $0\le j\le C$，目标为 $D-\mathrm{sign}(d)j$。只需证明正驱动。$j=0$ 时以驱动 d 初始化即可。对 $j\ge1$，首步使用驱动 $d-1$，其后始终用 d。距目标驱动的整数距离 $n=D-X$ 初始为 F。只要 $n\ge 2j$，用 $h=\tau$ 更新。初始 F 为二的幂，每一步正好减半。到 $j\le n<2j$ 时，若 $n>j$，再用一次

$$h=\left\lceil\frac{\tau(n-j)}j\right\rceil.$$

此时 $1\le h\le\tau$。对当前非负状态，下一距离为 $\lceil\tau n/(\tau+h)\rceil$。由选择 h 得 $\tau n/(\tau+h)\le j$。又有 $j(\tau+h)-\tau n<j\le\tau<\tau+h$，因此该商严格大于 $j-1$，向上取整恰得 j。负驱动对称。准备最多 37 次更新，初始化时间取 1 时总准备时间字段不超过 $1+37T$，在 u64 范围内。构造后固定步长继续调用仍要留足时钟空间。零驱动单独从零初始化即可。

当 $j=0$ 时 Q24 读数为 d。全部 $j>0$ 对应同一个 Q24 读数 $d-\mathrm{sign}(d)$。因此在非零驱动下，固定区间最多可以有数百亿个整数内部状态，而输出只有两个可能值。仅凭一次 Q24 输出无法重建历史。保留完整 Q61 状态和时钟、输入及版本绑定，才能在同一递推条件下复算。

## 3　编译及差分复核

**[已验证]** 从整份模块核对 SHA-256，再原样提取 integrate_q61 的函数文本。Python 任意精度整数按直接分式截断，Rust 使用源码中的商余分解。独立生成 54,307 组不同的有效数值输入，包含 2,200 个最大时钟差的数值检查，另在 19,566 组构造历史中检验准备、到达、保持及 Q24 投影。有 16,800 组最终读数与恒定驱动相差一个 Q24 单位。上界由证明给出，测试并未穷举全部参数。最大时钟差向量只检验算术，未保证对应旧状态能在该时刻之前构造。

HeptaRuntime 两台受管 CPU 分别使用 rustc 1.95.0 和 1.100.0，每台分别用 opt-level 0 和 3，均开启整数溢出检查。首次构建未在隔离环境中找到默认 cc，以现有 gcc 显式链接后重测，普通和优化 Python 两种模式结果一致。模拟时钟为数值输入，无对应时长的等待。独立驱动程序只输出整数结果，未更改被测函数。测试不依赖设备标识或原始用户输入。

**[未解决 / 纯概念]** 未在本轮执行完整 owner、序列化、日志重开、默认宿主或实际编码器。证明只允许构造合法数值驱动，并无证据表明生产编码器生成过这些历史。相同恒定输入下仍可能有多个固定点，不可据此宣称零扰动严格收缩。真实反馈边和跨模式切换仍须独立验证。

令 H 指向固定 Hepta 提交 a73eafa8c5b99c4383c07b321d3d71b3c6f9c798 的本地克隆。需要 Python、rustc 和 gcc。

```sh
python3 -ISB temporal537.py "$H/codex-rs/hepta-neuron/src/temporal_trace_v2.rs" | cmp - results537.json
python3 -ISBO temporal537.py "$H/codex-rs/hepta-neuron/src/temporal_trace_v2.rs" | cmp - results537.json
```
