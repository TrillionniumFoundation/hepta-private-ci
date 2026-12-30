# HCSN 干细胞架构选择与时序记忆的可验证边界

2026-12-29，纽约时间。主线审计固定为 [hepta-private-ci @ b5b4cf1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/b5b4cf1fe2305c1c620dc2a8c77754936e439fae)。下文将仓库既有试验与本次独立运行的整数实验分开记录。

**主选输入条件化的双状态 renewal HCSN。** 全宽对照采用主线 24×1024 的 [direct_stem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/direct_stem_20261227/program.py)。已知时钟、规则与授权检查走紧凑数值通路，长时间精确事实走可寻址记忆，7 个功能族共享事件及状态接口，11 个角色单独编辑。优先选择这一族的依据是事件接口、可构造权重、时序推导与实际冷恢复已有交集。以同预算任务净收益衡量，现有结果无法证明哪一档全局最优。精确记忆、静态重建和已知控制律都有绕过稠密主干更好的实例。

## 一、这次实际覆盖的范围

- 公开清单仅列出本组织公开仓库，逐仓检索与分支清点分开。
- 主仓索引命中 2,336 项，在检索时落在 036e737c。hepta-runtime 命中 7 项，HeptaTorch 命中 58 项且含大量编码片段。关键词命中数不能代表架构数量。
- 独立按目录递归遍历固定主线，遇到响应过大拆分子树。所有子树均取得未截断清单。29,028 条文件路径共 26,239 个不同 Git 对象。路径不分大小写包含 HCSN 的有 2,625 条、2,295 个不同对象，按路径合计 133,947,280 字节。其中 tools 1,368、research 1,064、experiments 139、codex-rs 42、qualification 11、.github 1。按文件名匹配与按内容检索口径不同。
- 主仓 [分支清单](branch_heads.json) 收录 258 条 HCSN 命名引用和 258 个不同的提交标识，含 190 条 research 分支。另有 [Hepta 的迁移分支](https://github.com/TrillionniumFoundation/Hepta/tree/da1756d9ee9a7b60e6418c8b63ab43edc07a093d) 与 [hepta-runtime 小模型分支](https://github.com/TrillionniumFoundation/hepta-runtime/tree/9a799f27f0a0880edba0ed117d3bfb7e07c2ec3e)。各仓读取时间不同。非默认分支按名称检索会漏掉名字未含 HCSN 的相关实现。
- 实质审阅聚焦主线与直接赋权、状态分裂、参数场、记忆、任务消融等专题分支。所列树和分支头属于元数据覆盖。未逐行审阅每个对象、已删除分支或历代提交，也没有把历史设备回执计作本次重新训练。
- 另核对主线到 [dde2adc 的四次提交、39 个路径](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/b5b4cf1fe2305c1c620dc2a8c77754936e439fae...dde2adcfe7499483dbd24410c08ef2545458af05)。[LoopedWSP 复验](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/dde2adcfe7499483dbd24410c08ef2545458af05/research/wsp_checkpoint_bridge_20261229_c072/loopedwsp_reproduction/README.md)记录原作者预制权重在 9 个迷宫、10 个汉诺塔实例上全过，共享块清零后分别只过 1、0 个。它提供了有用的归因方法。该实验没有独立生成 Hepta 权重。

## 二、架构与证据排序

| 选项及代码 | 已证实的能力 | 对 Hepta 的位置 |
|---|---|---|
| [QVI HCSNQ001](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/hcsn_qvi.rs) 和 [Pen Phase](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/codex-rs/hepta-neuron/src/hcsn_pen_phase.rs) | 前者 8 个单元、40 活跃格点、8 个年龄格点、166 个参数，含吸收与重置。后者处理八点手写轨迹、读出 48 维特征 | 概率流与专用传感器基线。两种二进制格式及状态含义不同 |
| [移动边界三状态场](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_foundation_20261227/INDEPENDENT_ARCHITECTURE_VERDICT.md) 和 [紧凑实现](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_foundation_20261227/COMPACT_CANDIDATE.md) | 4 个外部数值输入、14 通道、显式 x/v/b。紧凑版只用 1,438 个 F32 标量。稠密表格增大插值分辨率与可编辑槽位 | 用作有已知物理目标的专用控制器。[预算控制](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_foundation_20261227/BUDGET_CONTROLLER_RESULTS.md)平均成本较零动作低 0.52%，16 个场景中仍有 12 个败给零动作 |
| [RSI HCSNStem](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/143a05e75e0c2bc3bb2b7d23196316dff5968eb0/tools/hcsn/rsi_stem_20261227/model.py) 与 [历史任务](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_foundation_20261227/BRANCH_FOLLOWUP.md) | 事件 → 多层双状态动力学 → 全宽 latent → 类型化头。历史局部拟合用了数据和导数。0.1B/0.5B/1B 预测 MSE 依次 0.8130、0.6681、0.7215，持续预测 0.1341 | 复用接口及方程。历史质量不转授给直接赋权变体 |
| [主线 CPU 直接赋权版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_foundation_20261227/direct_stem/INDEPENDENT_FUNCTIONAL_REVIEW.md) | 32 输入，24×1024、30×2048、38×2560，三档 F32 计数 100,824,092、503,687,196、996,692,508。DCT 合成、分层置换与偏置确定系数。历史每档 18/18 数值通过 | 主选全宽参照。七头分别投影四个数值坐标。任务语义、能力和成本须重测。[0.1B 续算记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_continuation_20261228/editing/RESULT_ZH.md)已检验一次受保护头迁移与跨进程恢复 |
| [因果双状态版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_stem_20261229/README.md) | 去输入偏置及 RMS，以零输入平衡点居中，压缩余弦表展开。0.1B 展开 100,823,068 个 F32。合成动作匹配 509/512，四通道解析逆控制 512/512 | 检验表示和背景保护。不同分支的 0.1B 存储数、算术、前端及权重身份均需独立记录 |
| [紧凑角色版](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/README_ZH.md) | 四个双状态通道、12 个低通状态、26 维输入、11×4 个读出、1,144 个系数。OBSERVE 权重改写后，新任务 0/9 → 9/9，原 18/18 保持。分别移除 ready 或风险记忆，原任务降为 9/18 | 当前最优先的有限控制参照。有任务依赖的读出与实际后端交叉检查。设计者指定的 27 例尚无开放任务代表性 |
| [可寻址记忆](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/1452730c67aef257712ea090267a82aef66c8fe7/research/hcsn_stem_20261228/REPORT_ZH.md) 与 [有限 POMDP](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/f96ac595e14585f6d0046560e5a5497211817065/research/hcsn_direct_programmed_20261227/FINITE_CONTROL_REPORT_ZH.md) | 前者每库 4,096 条 32 维 K/V，11 个角色事实可读回，直取误差为零，经稠密主干约 10⁻⁴。后者由声明的转移、观察和奖励直接生成策略树 | 专用精确事实、撤销、有限规划。动态世界模型未知时无法直接继承该规划证明 |

### 重现阻塞及正负对照

本次核对发现，[构造器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/direct_stem_20261227/program.py)和[消费者](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/direct_stem_20261227/consumer.py)仍调用 `check_upstream_source()`，其中 model.py 绑定的是旧版本。固定主线的 model.py 已为了[修复长时差稳定性](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_rollover_theta_20261229/IMPLEMENTATION_AUDIT_ZH.md)更改内容。本次逐字节核验三个 Git blob，分别为 program.py `e7350cec`、config.py `2d8cece3`、model.py `36f6c71d`。在临时目录中原样执行构造器的来源检查函数，结果如下。

| model.py 的来源 | SHA-256 | 函数结果 |
|---|---|---|
| 固定主线 | `3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3` | 拒绝，`frozen upstream source changed: model.py` |
| RSI 分支 143a05e 中原始源码按原协议去掉 future annotations 导入 | `ae37b71c544e7159ed83d7cf728e53e60badd4c351184ad3b82fc3fbbe52cb26` | 通过，同时确认 config.py 匹配 |

因此在该固定主线上直接执行旧说明会卡在模型来源门。该复现只调用来源检查函数，未重跑完整 Torch。历史设备回执仍属于各自的旧源。保留旧版隔离回放，给修复后的算子分配独立执行身份并重验长时差、冷恢复及编辑兼容性，可避免沿用旧版本精度结论。

## 三、从神经元到细胞群的约束

[实际事件层](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/direct_stem_20261227/upstream/model.py)在每一段内冻结输入相关的率。[HX 变体](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/tools/hcsn/hx_renewal_20261229/model.py)用特定金融算子提供归一化通道；普通事件编码的通道须另说明来源。记 $a$ 为 ready，$b$ 为边界读出，$c,p,h$ 在单位区间，得到

$$
\dot a=\tfrac12-(\tfrac12+h)a,\qquad
\dot b=\tfrac34[(3c+9p)/16+ha/4-b].
$$

在单位方盒的边界上，两个导数均指向盒内或相切。对共同输入下的状态差，第一行的无穷范数对数范数为 $-1/2-h$，第二行为 $-3/4+3h/16\le-9/16$。故经过共同持有时长 $t$ 后，差异缩小至少至原差异的 $e^{-t/2}$ 倍以内。该性质使初态误差可控制，同时压低长历史差异。残差层、不同输入、状态依赖时钟与跨细胞反馈须单独处理。

分段常值精确转移可用 $d=1/2+h$, $A=1/(2d)$, $B=(3c+9p)/16+hA/4$, $s=3/4$ 表示。

$$
a'=A+(a-A)e^{-dt},\quad
b'=B+(b-B)e^{-st}+\tfrac{3h}{16}(a-A)I,\quad
I=t e^{-\min(d,s)t}\frac{1-e^{-|d-s|t}}{|d-s|t}.
$$

最后的比值在零处取 1，用 `-expm1(-u)/u` 减少消减。每个区间都是三角仿射映射，可按时间顺序组合，便于分片、冷恢复和固定输入的扫描。加入同层状态反馈时必须重新论证。

1. [七族与十一角色](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_foundation_20261227/CELL_REQUIREMENTS.md)各自有独立维度。PERC 对应 Representation，MEM 对应 MemoryRead，PRED 对应 Predictor，CTRL 负担 Value、Decision、Planner、Router，VERIFY 对应 Evaluator，ACT 对应 ActionProposal，LEARN 对应 Plasticity，Communication 跨族。驱动与预测的旧接口分别最多 256 维，必须显式绑定从全宽 latent 到角色特征的映射。
2. [参数场编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_20261229/field_edit.py)以固定祖先为先验，堆叠新旧约束。若约束为 $C W=D$，度量 $G=LL^T$ 正定，则解 $W=W_0+L^{-T}(CL^{-T})^+(D-CW_0)$。这要求残差可达。SVD 截断、实际存储精度、版本、旧行为保持及候选成本还需逐一验收。该固定特征解不涵盖 PFT 中一般优化器、数据分布和未来效用的联合演化。
3. [分裂与分化源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/tools/hcsn/stem_cell_20261229/model.py)中 split 为 2 到 64 个子作用域复制 b、ready、memory 和时钟。differentiate 创建指定角色的独立作用域。两者仍依赖已有角色和数值规则。[原生 Q61 分区](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_trace_genesis_20261229/README_ZH.md)另有精确散射重建与冷恢复，适用单个 TemporalTrace V2 分区，尚未涵盖全宽多层双状态与优化器迁移。
4. [HIA 双时钟单步](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_cell_joint_hia_20261229/README_ZH.md)在 11,781 次单步及 4,883 步轨迹中与整数参考逐位一致。[隔离 Rust 宿主](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_int01_live_20261229/README.md)有 12 次完整前向、84 次分区提交，全部弃权。[X11 探针](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/4f815fbb1a42f8bed6eb1bc82367b23e43ef0ad0/research/hcsn_stem_field_20261229/DEVICE_EFFECT_REVIEW_ZH.md)在隔离表单完成一次 OBSERVE → ACT。观测字段及具体动作程序由宿主定义。真实手机任务、一般屏幕理解和完整 HIA 稠密网络仍无相同强度的证据。

## 四、本次新增推导与 CPU 直接赋权实验

**问题**　在有限精度下，单个稳定的正谱记忆槽能否准确返回第 $k$ 个过去事件的二值掩码？此处不引入语料、训练器或老师。只测二值状态编码，未接入生产宿主。下述系数由位值关系直接给出。

### 线性脉冲匹配的反例

取三个单位直流增益的低通通道，$z_{i,t}=r_i z_{i,t-1}+(1-r_i)x_t$，$r=(1/4,1/2,3/4)$。将线性读出直接写成 $w=(32/3,-32,32)$。脉冲响应

$$
g_j=8(1/4)^j-16(1/2)^j+8(3/4)^j
$$

在滞后 0、1、2 恰为 0、0、1。第三拍以前的历史一旦保留，$g_3=3/2$，此后各项由严格凸性均为正。零初态、目标 $x_{t-2}$、未截断的读出，在长度 3、4、8、10 的全体二值序列上，使用 Python 有理数逐步独立计算，错误数分别为 0/8、8/16、248/256、1,016/1,024。长度 10 的最大绝对误差为 $64683/8192$。限制为每次只重放最后三拍时上述四组错误均为零。**因此，前几项脉冲响应全部命中，仍可能在连续运行时几乎全错。**

### 一条正谱状态加循环读出

保留第一条通道，直接写 $z_t=(z_{t-1}+3x_t)/4$。这等价于恒定单位步长的单模态低通，衰减率为 $\log 4$。若 $x$ 为二值，当前状态必在 $[0,1/4]$ 或 $[3/4,1]$。令 $\sigma$ 表示 ReLU。两个神经元的输入权重均为 1，偏置为 $-3/8,-5/8$，输出权重为 $4,-4$。计算

$$
f(z)=4[\sigma(z-3/8)-\sigma(z-5/8)],\qquad T(z)=4z-3f(z).
$$

在合法输入域 $f(z_t)=x_t$，且精确实数下 $T(z_t)=z_{t-1}$。串行复用同一组权重 $k+1$ 次可读 $f(T^k(z_t))=x_{t-k}$。读出仅在状态副本上执行，原状态留给下一次事件。

若每拍仅在状态上做最近舍入，分母为 $Q=2^b$，累计存储误差至多 $2/(3Q)$。每次正确解码后逆映射至多放大四倍误差。故 $4^k\,2/(3Q)\le1/8$ 是充分条件，Q24 给出 $k\le10$。这个保守界允许舍入符号任意。

对半数上舍入、无溢出的指定整数实现可以更紧。令 $R(n)=\lfloor(n+2)/4\rfloor$，$m_t=R(m_{t-1}+3Qx_t)$，$Q=4^k$，$k\ge 2$。因前 $k$ 个脉冲的系数整除相应分母，逐层拆开得

$$
m_t=\sum_{j=0}^{k-1}\frac{3Q}{4^{j+1}}x_{t-j}+R^k(m_{t-k}).
$$

$R$ 单调，且 $R^k(Q/4)=R(1)=0$，$R^k(3Q/4)=R(3)=1$，$R^k(Q)=1$。末项恰为目标位。前 $k$ 次剥离时，尾项始终落在对应合法区间内。**因此 Q24 保证任意长度连续二值历史最近 13 个标志位可独立读出，即滞后 0 至 12。** 滞后 13 的脉冲跟随 13 个零后与全零状态相同，因为 $R^{13}(3Q/4)=0$。这一界限针对指定状态更新和初始条件，没有声称一般 theta 记忆的容量上限。

本次 CPU 穷举每种配置 16,384 条长度 14 的二值序列。每一格使用同一批输入，按严格整数相等判定。低精度出现非单调的错误率，说明必须声明舍入方式。

| 分母的二进制小数位 b | 4 | 5 | 6 | 7 | 24 | 24 | 24 | 24 |
|---|---|---|---|---|---|---|---|---|
| 滞后 k | 2 | 2 | 2 | 2 | 2 | 11 | 12 | 13 |
| 错误序列数 | 0 | 4,096 | 0 | 0 | 0 | 0 | 0 | 8,192 |

<details>
<summary>本次 CPU 复现实验，Python 标准库</summary>

```python
from itertools import product
from fractions import Fraction as F

r = (F(1,4), F(1,2), F(3,4))
w = (F(32,3), F(-32), F(32))
def trial(xs, reset=False, q=None):
    z = [F(0)] * 3
    for x in (xs[-3:] if reset else xs):
        z = [a*v + (1-a)*x for a,v in zip(r,z)]
        if q:
            z = [F(round(q*v), q) for v in z]
    return sum(a*b for a,b in zip(w,z))
def evaluate(n, bounded, q):
    e = [trial(xs, bounded, q)-xs[-3] for xs in product([0,1], repeat=n)]
    return len(e), sum(int(d != 0) for d in e), max(map(abs,e)), sum(map(abs,e))/len(e)
for n in (3, 4, 8, 10):
    for mode,q in [(False, None), (True, None), (False, 2**24)]:
        print(n, mode,q,evaluate(n,mode,q))

from itertools import product
def decode(m, q, lag):
    for _ in range(lag + 1):
        bit = 4*(max(0,m-3*q//8)-max(0,m-5*q//8))
        m = 4*m - 3*bit
    return bit
for b,k in [(4,2),(5,2),(6,2),(7,2),(24,2),(24,11),(24,12),(24,13)]:
    q=1<<b
    wrong=0
    for xs in product((0,1), repeat=14):
        m=0
        for x in xs:
            m=(m+3*q*x+2)//4
        wrong += decode(m,q,k)!=q*xs[-k-1]
    print(b, k, wrong)
```

</details>

该结构的优势是单标量更新、共享读出权重、显式延迟上限与可控精度。每次读出需要 $O(k)$ 计算，存储精度随可读延迟线性增长。若只需保存标志位，普通移位寄存器每位只占一比特且读出更便宜。连续特征、任意实数时钟、一般语言知识和离散输入之外的鲁棒性都未得到该证明。

## 五、任务收益和 RSI 的实际差距

| 历史试验、链接和关键对照 | 结果 | 下一轮必须区分的效应 |
|---|---|---|
| [UCI HAR 七臂](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_rollover_review_20261228/HAR_RESULT_ZH.md) | 三随机种子平均准确率，HCSN BP 87.6485%，GRU 87.7616%，Transformer 86.5400%。HCSN 拟合时间更长 | 数据训练成绩与纯构造效果需各自测量 |
| [自然字节记忆](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b5b4cf1fe2305c1c620dc2a8c77754936e439fae/research/hcsn_rollover_theta_20261229/LATEST_MEMORY_PROBE_DELTA_ZH.md) | 时长谱在 lag 256 尚有前缀影响，但测试 NLL 由默认 2.0790 升至 2.1503 nat/byte。三组历史实验均用 AdamW | 时序可观测性与有效预测信息分开验收 |
| [语义事件权重](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_semantic_20261229/README.md) | 七仓 216 条 Issue 中三档均正确 137 条。同样的词义衰减公式直接运行也正确 137 条 | 去掉主干后是否损失准确率，跨语种和未见组合是否有效 |
| [静态图像](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_fashion_direct_20261229/README_ZH.md)、[语音](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_spoken_graph_20261229/README_ZH.md)、[视频](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_shared_video_recheck_20261229/README_ZH.md) | Fashion-MNIST 共 512 张图，3,072 个逐图比较中经主干重建均差于直接 DCT。语音开发集 360 个查询的最强 EMA 对照做出完全相同决定。视频只测两段，末两帧运动律已解释 0.1B 对复帧降幅的 99.71% | 严格分离重建、识别、未来帧预测、条件生成、开放生成。必须计入编码器先验和旁路贡献 |
| [反馈直写](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_learn_real_20261229/README_ZH.md)、[三档复核](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9aa6cccb65760ae3d9260a7a61d0a7549063c3fd/research/hcsn_learn_sizes_20261229/README_ZH.md) | 92 条公开工作流、644 次后继预测，等仓 Brier 由 0.065350 恶化到 0.070658。另一次延迟反馈复核中，三档 Brier 极差只 4.86×10⁻⁸ | 每次更新必须对照冻结父代、廉价计数、反序反馈与每拍重置。只在覆盖、退化、旧任务与成本同时过关后采用 |
| [两代编辑](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_evolve_20261229/README.md)、[隔离留出](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/335f1c39ec187bbcc98dc115cf838c8c0345f0c1/tools/hcsn/causal_blind_results_20261229/README_ZH.md) | 第二代回升 6.45 个百分点，但只用新反馈重新选出的权重与继承结果逐位相同。另一 37 仓 804 个目标中六组合均未跨过 0.01 效应量门槛 | 同一父代、可见数据、预算下交叉改变改进器与继承。保留独立后续代际作最终判定 |

可执行的下一项关键检验是把同一固定骨干分别接到文本、时序感知和受控界面三种任务。比较完整模型、绕过骨干而保留同规则、每拍重置、只继承知识与只继承编辑器五种条件。按来源和时间保留独立任务，记录同成本下的增益、撤销后的旧行为、错误动作和冷恢复。一项收益若可被预写公式或最近一次反馈完整解释，就没有识别出共享表示或改进器继承的独立贡献。当前证据支持针对已定义任务的受控编辑，通用多模态基座和持续正向 RSI 仍未通过上述检验。
