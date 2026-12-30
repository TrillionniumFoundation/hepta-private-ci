# A 组合约的新债损失通道与 HIA 训练

[同一合约的双拼接推导](../debt_put/README.md)给出 $Q=qD$。本实现使用 A 组，$m=2,\alpha=0.8$，由此求得 $C=0.0126078482$、$B=0.8720838388$、$q=0.8205773214$。输入是对数裕量 $x$。两个无量纲通道为

$$
\mathcal C=E/(B+E),\quad
\mathcal P=(F-qG)/(1-q),\qquad
L=(D-Q)\mathcal P .
$$

$L$ 为同一流动性折现下的新债信用损失。取 $x\le0$ 时的吸收延拓 $(0,1)$。在静息点 $0.32$，恢复与风险的中心常数分别为 $0.1354880601$、$0.6476766045$。双通道、解析斜率、中心常数都重新计算。运行时在 [Q27 标量接口](../native_hia2/README.md) 的固定槽位中用 24 次多项式乘 $x^2$ 实现 $\mathcal C$ 和 $1-\mathcal P$，保留原接口的 `panic` 名称。对照同一 A 合同，旧双首达表达式 $F(2-F)$ 与本通道在网格上的最大差达 0.06088。

## 原生执行和复现范围

[生成与编译](model.py)复用 [HeptaRuntime 审计工作流](https://github.com/TrillionniumFoundation/hepta-runtime/blob/70ff5927b1605cef632ea5c15c2bd6847a2d4886/.github/workflows/hia-audited-candidate-integration.yml)固定的 [Hepta 编译器](https://github.com/TrillionniumFoundation/Hepta/blob/dafd797f12c3175241d5977166a243db51b2cea7/hepta/hia_program_native.py)，在本地 Linux x86-64 环境直接生成机器码并用 GNU ld 2.44 链接。[三个构建摘要](build.json)均来自本地构建。这组新程序没有远端 HIA 编码或执行回执，未修改任何线上基线。

- 16 单元版共享对象 43,584 字节，导出 17 个函数，覆盖通道与斜率、状态、边界消息、点积、损失梯度、时间反传和动量更新。[C++ 桥](../native_hia2/bridge.cpp)负责循环、内存、拆包和 softmax 的最大值平移。Python 负责初始化、标准化、分批、浮点损失记录与选模。
- 双细胞版各 71,784 字节，内部完成 4 帧递归、读出、反向和最多 256 次更新。宿主每次调用给出步数、初始参数和观测索引。因接口仅返回一个标量，每个观测从初值重新运行。没有 Python 或 C++ 训练循环参与这些调用内的计算。
- 两个版本都训练可学习的投影、循环与读出参数。金融参数固定。数值实现仍使用实值斜率的定点近似做反传，直接对舍入运算求导无法产生这一训练信号。

## 覆盖连续裕量的误差界

[核验程序](certificate.py)只用整数向外舍入的区间运算。它直接从合同计算初值和方程，独立于浮点拟合例程。[输出](certificate.json)给出**全部 $x\in[0,1.6]$ 上的误差界**。负半轴由精确吸收延拓覆盖。这里的真值是连续方程解，误差包括参数拟合、冻结系数、通道输入舍入与求值舍入。未将该结论延伸至事件时间、任意长度的网络轨迹或整个梯度。

| 输出 | Q27 对真值的全域上界，向上取整 | 131,139 点实测最大绝对误差，向上取整 |
| --- | ---: | ---: |
| $\mathcal C$ | $3.94\cdot10^{-7}$ | $9.02\cdot10^{-8}$ |
| $\mathcal P$ | $3.96\cdot10^{-7}$ | $7.88\cdot10^{-8}$ |
| $\mathcal C'$ | $8.07\cdot10^{-6}$ | $1.99\cdot10^{-6}$ |
| $\mathcal P'$ | $5.25\cdot10^{-6}$ | $1.37\cdot10^{-6}$ |

令 $h=E/B$，$L_0=D-Q$，$K=(1-\pi)C+p-d^0_m$。记 $\pi$ 在 $K$ 中为税率，以下密度的 $\pi$ 为圆周率。令 $A=\sigma^2/2$，$f_m=x\exp(-(x+\mu m)^2/(2\sigma^2m))/(\sigma\sqrt{2\pi m^3})$。首达变换满足 $\mathcal L H_s=sH_s+e^{-sm}f_m$。于是对 $x>0$ 有

$$
\begin{aligned}
AG''&=RG-\mu G'+e^{-Rm}f_m,\\
A\mathcal P''&=-\mu\mathcal P'-\frac{qR}{1-q}G+
 \frac{1-qe^{-Rm}}{1-q}f_m,\\
Ah''&=rh-\mu h'-\delta e^x+(K+L_0\mathcal P)/B .
\end{aligned}
$$

三组初值依次为 $(1,G'(0+)),(1,0),(0,0)$。取 $a=\mu/\sigma^2$、$z_s=\sqrt{a^2+s/A}$。当 $m=2$ 时有
$H_s'(0+)=-a-z_s\operatorname{erf}(\sigma z_s)-e^{-\sigma^2 z_s^2}/(\sigma\sqrt\pi)$。由此计算 $q$ 与股权边界所需的斜率。程序用 Machin 公式和交错级数求圆周率，平方根用整数开方，指数与误差函数用带余项的 Taylor 展开，所有区间端点保留 90 位十进制小数。

取 $Z=\operatorname{round}(1.6\cdot2^{27})/2^{27}$ 和 $w=x/Z$。上式的六维一阶系统 $Y'=MY+b$ 的右侧是整函数，撇号仍指 $x$ 导数。在复圆盘 $|w|\le2$ 上，程序检验 $|x|<3.21$、$\|M\|_\infty<12$、$\|b\|_\infty<10^{15}$、$\|Y(0)\|_\infty<4$。沿径向线段积分得

$$
\|Y\|_\infty\le (4+3.21\cdot10^{15}) e^{3.21\cdot12}<10^{33}.
$$

按幂次递推至 160 次，Cauchy 系数界使 $|w|\le1$ 的尾和至多 $10^{33}2^{-160}$。这一步作用于 $h$ 和 $h'$，无需假定 $1+h$ 在复圆盘内无零点。用实区间的 Bernstein 系数验证 $1+h>0.99$。对恢复通道拟合多项式 $c$，令 $U=c(1+h)-h$，则
$c-\mathcal C=U/(1+h)$、
$c'-\mathcal C'=U'/(1+h)-Uh'/(1+h)^2$。
程序把 $U,U'$ 和 $\mathcal P$ 的误差多项式转到 Bernstein 基底取上界，再加上解析尾项、[定点 Horner 舍入界](../native_hia2/bounds.py)与输入半单位舍入乘对应多项式的一阶或二阶导数界。

由同一份冻结系数另得前向不变域
$-1.297013\le x\le1.528182$、
$-0.420781\le a_{\rm neuron}\le0.229011$、
$|m_{\rm wire}|\le6.468051$。
这里 $a_{\rm neuron}$ 是适应状态。假设默认初态、原步长与增益，且输入点积等前置运算无溢出，驱动经有界非线性后落入 $[-1,1]$。因此实际递推不会触及右侧截断。核验结果约束数学算术，编译器对所有输入的语义保持没有独立证明。

## 训练证据

[成对实测](train.json)使用[同一训练协议](train.py)的 Q27 和 FP64 版本。FP64 复用 5,120 段 Hermite 表与同一 A 组中心常数。每个任务五种子，30 轮、批量 48，动量 0.9、学习率 0.05。后端按种子交替先后顺序。Digits 按开发交叉熵选模，AudioMNIST 取末轮。每个后端共 4,950 步，9,000 个测试样本与种子组合逐样本分类一致，最大测试 logit 差 $5.85\cdot10^{-4}$ 以内。这里的动量 SGD 结果应与原 [Adam](../debt_put/train.py) 实验分开读。

| 任务 | 两后端平均准确率 | HIA / FP64 测试交叉熵 | HIA / FP64 线程 CPU 秒 | HIA / FP64 墙钟秒 |
| --- | ---: | ---: | ---: | ---: |
| Digits | 83.89% | 0.609997 / 0.610002 | 8.403 / 6.942 | 10.189 / 9.137 |
| AudioMNIST | 82.96% | 0.684034 / 0.684036 | 2.447 / 1.929 | 2.973 / 3.089 |

时间列是五个种子的中位数，含定点转换、训练、选模、开发和测试前向以及定点轨迹摘要。编译与梯度检查另计。本次单元 HIA 编译 0.692 秒，桥编译加载与 31 个标量夹具检查 3.342 秒。FP64 反向会重算前向，HIA 使用缓存。共享宿主调度有波动。HIA 的线程 CPU 时间在两项任务中均更长。

每次训练在初始、选中、末态取同一批 48 个样本，固定量化后的参数与输入，和未插值的公式对照。30 组中边界消息、logit、参数梯度、输入梯度最大绝对差分别低于 $9.51\cdot10^{-7},1.92\cdot10^{-6},2.06\cdot10^{-6},1.43\cdot10^{-7}$。每组一个联合参数方向与实数中心差分对照，定点误差 $3.10\cdot10^{-7}$ 以内。

[纯 HIA 记忆任务](memory.json)复用[双细胞实验](../native_hia2/README.md)的输入与投影规则。初版种子 0 和 1 在零基迭代 165 与 101 的伴随量打包越界。将损失梯度除以 8，学习率从 0.03 调到 0.24，在实数下保持相同更新。修正后三个种子各 256 次更新，训练和保留模式分别各对 8/8。六个检查步共重放 756 个标量投影，其中 288 个 logit 的符号均与 FP64 对照相同，最大权重差小于 $7.64\cdot10^{-7}$。这种缩放不能保证所有任务和序列都无溢出。

## 复现

从包含 `flow.py` 的目录执行。首项仅用 Python 标准库。其余需要 [固定提交](https://github.com/TrillionniumFoundation/Hepta/tree/dafd797f12c3175241d5977166a243db51b2cea7)的 Hepta 包和源码资源，以及 NumPy、SciPy、scikit-learn、音频特征、Linux x86-64、GNU ld 和 C++17。编译器或链接器版本改变可能产生不同哈希。

```sh
export OPENBLAS_NUM_THREADS=1
python3 -B -m hia_debt.verify
tmp=$(mktemp -d)
PYTHONPATH=/path/to/Hepta python3 -B -m hia_debt.model --export "$tmp/sources" --build "$tmp/images"
python3 -B -m hia_debt.verify --images "$tmp/images"
python3 -B -m hia_debt.memory "$tmp/images" --output "$tmp/memory.json"
python3 -B -m hia_debt.train "$tmp/images" --output "$tmp/train.json"
```
