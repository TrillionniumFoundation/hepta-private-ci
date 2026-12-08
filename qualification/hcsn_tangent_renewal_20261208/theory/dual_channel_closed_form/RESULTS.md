# 解析双通道：已执行结果

## 交付结论

已经为同一个零漂移 reflected diffusion、同一个固定 reset 和确定不应期，构造出初等闭式的 continuation-value 通道 C、discounted-first-hit 通道 h 和可选的完整 renewal-risk 通道 N。边界到成本的直接编译 K(b)、固定物理点/移动网格导数以及未归一化活动质量读出均已实现。

固定 b 且成本配为 K(b) 时，U 是相应最优 reset 问题的精确价值。移动 b 时，这些函数被用作 frozen-family readout；它们不是非平稳未来价值。完整人口状态、age history、边界控制器和数值 BP 均仍然保留。

## 1. 独立实际 reset BVP 与边界重解

参数为 `D=L=c=1,r=.3,a=.9,d=1.755`。

| 指定目标 b | 一次编译的正成本 K(b) |
|---|---:|
| −1 | 1.8353306753166154 |
| 0 | 0.7452242149903612 |
| 1/2 | 0.3486970053731918 |

独立 BVP 在 reset 位置 a 左右分段求解 backward PDE，并使用真正的非局部条件 `U(b)+K-exp(-rd)U(a)=0`、上端反射、值与一阶导数的连续性。**没有把解析推导的下端 Neumann 条件作为 BVP 输入。** 其解自行恢复 smooth fit。

- U 与独立 BVP 最大误差：`2.27e-14`。
- N 与独立首达 BVP/renewal 构造最大误差：`9.33e-15`。
- 固定编译后的 K，用 BVP 的实际边界斜率重新求根，边界误差：`2.95e-13`。
- reset value matching、上下端导数、continuation PDE、停止区 generator 不等式、干预优势非负均通过检查。

解析 QVI 证明在 `README.md`，这里的 residual 检查是复验，不替代证明。正成本编译解决的是已指定边界的配置，不是从任务标签直接求出最佳神经网络。

## 2. 价值—风险敏感度真正包含 reset

令 `rho=1-exp(-rd)h(a)`，有

\[
 K'(b)=-A\rho<0,\qquad
 \frac{dU_{b(K)}(y)}{dK}=-\frac h\rho=-N.
\]

为检验这个关系，程序对成本作正负编辑，每次都重新通过独立非局部 BVP 求 smooth-fit 边界，再比较实际优化价值的差分。三组检验最大误差为 **`1.04e-10`**。

这给风险通道一个直接的 value sensitivity 含义。h 是单次折现首达量，N 则包含重复 reset/refractory cycle；二者的语义不可互换。

## 3. 形状导数和移动质量读出

| 检查 | 最大绝对误差 |
|---|---:|
| 固定 physical-y 对 b 的偏导 | `1.44e-10` |
| 对 physical y 的偏导 | `2.30e-10` |
| 固定 ALE reference x 对 b 的总导数 | `1.58e-10` |
| `[batch,unit,cell]=[2,3,31]` mass readout JVP | `1.17e-10` |

mass readout JVP 同时包含活动质量变化、边界引起的物理采样点移动以及可选 reference-site 扰动。作为缺项对照，故意只用固定 physical-y 的 db、漏掉 ALE 位移，误差升至 **`0.0395282`**。因此这里不是仅验证一个单点解析导数。

默认读出使用 `sum(active_cell_mass * channel)`。没有额外 dx，没有除以活动质量，也没有绕过人口动力学的 raw residual 路径。本接口只负责读出；上游完整人口/encoder 反传由相应实现连接。

本轮 D/r/c/L/a/d 固定，仅支持 b/y/mass/可选 x 的导数。若训练扩展到这些固定参数，必须补齐其读出梯度，不能只使用人口演化中的参数梯度。

## 4. 稳定计算覆盖的范围

对 `k(L-b)` 从 `1e-6` 到 `1000` 的七组 span，每组含边界、近边界、内部和反射端七个位置，以 90 位高精度中心化双曲函数表达式作独立参考。U、C、h、N、K 的

\[
 |\mathrm{error}|/\max(1,|\mathrm{reference}|)
\]

最大值为 **`8.02e-16`**。这个指标不是接近零的量的相对误差，也不是对所有浮点参数的形式化误差证书。

实现避免直接形成大 cosh/sinh，近 smooth fit 处单独处理 C 和 h−1 的抵消，低折现时用稳定 renewal denominator 与成本差表达式。计算超出有限算术域会明确报错；极小风险尾值仍可能达到浮点下溢范围。

## 5. 接口与冻结源码

核心文件 `analytic_channels.py` 的 SHA256：

```text
bffb49cad6329eb55350460af80d66f85b8f7e8bc8875b033312e96315960f2d
```

主要接口：

- `Parameters(D,r,c,L,a,d)`：一个固定参数组。
- `evaluate(b,y,p)`：U/C/h/N 与固定 physical-y 的 db、dy、dyy。
- `evaluate_ale(b[...,None],x,p)`：支持 `[batch,units,cells]` 广播，返回 `db_ale` 和 dx。
- `mass_readout(b,x,mass,p,channels=('C','h'))`：活动 cellmass 加权。
- `mass_readout_jvp(...)`：完整读出方向导数。
- `compile_boundary(b,p)` 与 `solve_boundary_for_cost(K,bracket,p)`：边界—成本配置。

运行时解析读出不调用 BVP。BVP 只用于本目录独立验证。

## 6. 必须保留的语义边界

1. `partial_b U=A h` 是配套成本 `K(b)` 随边界变化的 family 导数。固定成本、任意阈值的 policy value 需要 `README.md` 中的额外修正项。
2. 移动边界的真正未来 value 有 `partial_t U` 和 `U(t+d,a)`；冻结公式一般留下非零残差。
3. C/N 的定义没有把它们直接当作额外物理 force；添加 force 会改变 generator，需重新求值方程。
4. 完整活动密度与不应期年龄仍是状态。两个 readout 不构成精确有限维闭合。
5. 单元最优成本编译的单调边界曲线与再生反馈的多稳态曲线是不同对象；前者不能消除后者的 fold 或训练病态。
6. 已得到可以串接 population、guard、boundary layer transmission 与 BP 的具体算子组合；没有据此宣布多模态训练质量、无 BP 普遍训练或规模优势。

## 复现

```bash
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 python verify_channels.py --output channels_recheck.json
```

`RESULTS.json` 包含逐项参数、BVP residual、重新求根、梯度、高精度对照及源码 hash。`MANIFEST.json` 封存本目录交付。新输出路径允许复算时保留原记录。
