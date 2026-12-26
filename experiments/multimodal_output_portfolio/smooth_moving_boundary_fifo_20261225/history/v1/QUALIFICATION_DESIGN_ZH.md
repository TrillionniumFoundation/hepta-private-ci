# 光滑移动边界 / release-time reset：下一资格设计候选

状态：纯设计，尚无可运行实现或资格结果。它不授权执行，不更改旧 frozen-first-passage 源、阈值、结果或 native full400 profile。完整实现、误差阈值、原始数据保存和实际资源合同仍须在首次运行前一起审阅/发布。

## 1. 首个资格应当证明什么

先资格一个独立的一维 prescribed-path reference：

- 使用 \(D=1/32,\mu=-1/2,L=2,\tau=1/10\)；
- 显式接受平滑物理 \(b(t),r(t)\)，统一采用 release-time \(z(t)=r(t)-b(t)\)；
- 由 \(\nu=\mu-b'\) 构造真实列质量 transport；
- 用固定物理 \(\tau\) 的 FIFO，不改变 active 的物理时钟；
- 验证非负/质量、时钟、移动源、参数切向和失败保全；
- 只在相对系数真正固定的子例中调用已有 Laplace oracle。

这不会资格 learned policy、八单元 nonlinear closure、完整模型连续收敛或 HIA 的浮点执行。

## 2. 确定的路径族候选

时域 \(0\le t\le2/5\)，所有系数均为有理数，可由标准库 Fraction 解析表示。

| 名称 | \(b(t)\) | \(r(t)\) | 检查作用 |
|---|---|---|---|
| P0 | \(-1/4\) | \(1/5\) | 固定相对漂移与 reset；旧参考的受限交叉检查 |
| P1 | \(-1/4+t/10\) | \(1/5+t/10\) | 平移不变性：\(\nu=-3/5,z=9/20\)，严格回到固定相对问题 |
| P2 | \(-1/4+t/10\) | \(1/5\) | 原生固定物理 reset 语义：\(\nu=-3/5\)，但 z 随时间移动 |
| P3 | \(-1/4+t/10-t^2/8\) | \(1/5+t/20+t^2/40\) | 漂移与 reset 都非自治，检查 \(-b'\)、新帧和切向 |

对整个连续区间的速度、边界、reset 分离用有理多项式极值精确判定，不能只抽样检查。原 b 范围为 [-.45,-.05]，原速度 cap .6；这些候选在其中。允许的四个参数方向为
\((\beta,\chi)=(1,0),(t,0),(0,1),(0,t)\)，参数邻域可先固定 \(|\theta|\le1/100\)，仍须在最终实现中逐式核 bounds。

P1 是新增移动物理 reset profile 的例子，不是现有 RESET=.2 API 已支持的运行。P2 的相对漂移常数不足以使用一个固定 H 商，因为源点 \(z(t)\) 改变。

## 3. 算法与 oracle 必须分层

### A. 完全精确的代数 / clock 层

在 Fraction 中检查以下对象，不调用旧科学程序：

1. 每个时刻的完整 one-cell transition，包括 active、age、escape，列和为一且非负。
2. 独立直接 stencil 与独立矩阵列累加相等；两实现不能一个包装另一个。
3. B3 四权重、四参数导数、矩恒等式和 knot 两侧表示一致。
4. 单个新左达脉冲从 \(t_{n+1}\) 到 \(t_{n+1+N}\) 才释放；old age0 在拍末沉积，不再被 active stencil 推进。
5. 物理 release-time 与 hit-time 源对 \(\phi(y)=y\) 的差为 \(I k\tau\)；相同源计量下保留两个原始位置。
6. 弱切向源对 \(\phi=1,y,y^2,y^3\) 的作用；尤其净质量零和 \(+I\zeta\phi'(z)\) 的符号。
7. 完整质量切向为零，而不是只看 active。
8. 普通旧固定 tau 与错误 N=8 细化的 release 时刻分别保留。

这部分可以先使用原网格 r=1 的有限时序，避免在未测量前承诺大 Fraction 数组成本。最终循环次数必须由源码生成 manifest 固定。

### B. 高精度离散动态 / 切向层

建议网格 \(r=1,2,4\)，
\(J=40r,h=1/(80r^2),N=8r^2\)，每条路径至 T 的步数严格为 \(32r^2\)。每条路径至少有两种初态：active 的完整支持 B3 与单位 refractory 队尾；两者都不是未声明的 learned initializer。

每格存完整 active/age/escape、边界、释放位置、左右 flux、质量误差和参数切向。用直接链式 (29) 与一个不共享 tangent 实现的高精度中心差商比较。差商的参数扰动、Decimal 精度及允许误差须在源码冻结前由余项/舍入设计确定；不根据第一次结果调阈值。不以四个网格拟合曲线当严格收敛证明。

90 位 Decimal 可以做独立参考一致性，不能称严格 interval certificate。若要后者，必须另写有向舍入和累计误差界。

### C. 连续 nonautonomous oracle 层

P0/P1 可检验真正 time-homogeneous 的首达 / FIFO，但它们不覆盖一般 P2/P3。后两条的连续真解应独立实现两时刻 killed kernel + method-of-steps Volterra，或有残差证书的线性 parabolic 求解器；它不能复用离散 stencil 作为自己的“连续 oracle”。

先给 kernel/source/endpoint quadrature 误差界、初始奇性处理和真实有限成本，然后再将该层写入可执行资格。未有这些证书前，只报告非自治离散两实现 / tangent 一致性，不声称移动边界连续收敛已过门。

## 4. 必须保留的负例

- 用 \(\mu+b'\) 代替 \(\mu-b'\)；
- 在 release 时使用旧 b_n frame；
- 把新释放质量在同一拍再次 active 推进；
- 漏掉移动源 \(-I\zeta\delta'\)；
- 强迫 tangent 在 reset 点连续，违反 \([v]=I\zeta/D\)；
- 把 moving r(t_release) 改成 r(t_hit)；
- 把永久 escape 再循环进 refractory；
- 固定 N=8 同时细化 h，却仍声明 tau=.1；
- reset 接触边界 / 支持截断后归一化，仍声称原 B3 矩精确；
- 对随机 Brownian boundary 只使用 -b' 公式；
- 用 current-b phase 特征作为未来真实 conditional hitting posterior；
- 用未揭示标签、future event 或实际隐藏粒子位置控制 b。

最后三类应由输入/语义合同拒绝，不通过“算出一个数”当成资格。所有负例原参数、实际状态与明确断言都先保留再检查，不删除失败前缀。

## 5. 冻结前必须补齐的执行合同

须有完整 source/dependency manifest、独立 publication readback、create-only output、唯一 owned job key、首次失败停版、unknown 仅观察原 job。保存全部原输入/源/状态/计数/stdout/stderr/环境/每成员 SHA 与 CRC；不把只读打包成本写成科学零成本。资格完成后才能讨论源接入真实 native model。

目前没有申请资源、没有进程或科学调用、没有已运行步骤/阈值/性能结果。本设计不绕开当前云认证或 ROG 访问阻断。
