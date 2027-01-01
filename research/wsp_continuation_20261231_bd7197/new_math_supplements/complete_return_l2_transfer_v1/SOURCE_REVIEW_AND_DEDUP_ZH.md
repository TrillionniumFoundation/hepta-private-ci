# NDU L2 补充：源码身份、已有引理与差异

## 固定读取范围

本轮固定主干为 TrillionniumFoundation/hepta-private-ci@e367716b6b1edc02d3670bcdc9f52dfe51c1003d，之后没有追逐新 head。四次有界搜索分别为 NDU variance delta、NDU Lipschitz、NDU L2、NDU coupling，各返回 12 个条目。搜索索引返回过 ef7dacc…、e9f798… 等快照；它们只用于定位。八份主干原文都按 e367… 再取全文并保存原字 SHA，不能用搜索快照冒认当前源。

另两份本任务先前已形成的 TV/W1 与 portfolio v2 数学稿直接按 immutable blob 读取，path/commit 未重新定位，清单明确记 null，不构造虚假的主干路径。完整描述符及检索命中路径在 SOURCE_BINDINGS.json。

## 已有内容与本稿关系

| 标识 | 已有原件 | 原有内容 | 本稿的边界 |
|---|---|---|---|
| S1/S5 | 完整创新 moment risk THEORY 与 Python | Var(Y)=ZΣZᵀ 的条件；同一 F 风险项；H^-1 单步值；梯度、矩误差与有限盒单调门 | 定义、导数和表示已经存在。L2 结论由这些函数结构和正交分解推出，不是新 NDU 方法。 |
| S2 | Rust moment_ndu.rs | 有界有限原子计数、补偿均值/方差、隐式二分、profile 和 authority | F 不是全部返回值；基础路径 numerical_error_bound=None，残差估计不是完整数值证书。未审其他 enclosure profile，不能据此否认它们。 |
| S3 | NDU_FBSDE_SPEC.md | 通用条件递归模型、创新闭包、目标和单位身份、纸面定义与实际能力分开 | 仅读第 1–3 节、第 12 节与有界关键词上下文，不宣称全文或所引外部论文定理已独审。 |
| S4 | 尖锐有限盒独审 | 逐坐标单调充要门；通过单调门后的 L∞ 系数 | 本稿 L2 模量不需要单调门；不能以连续性替代原控制算法的单调性前提。 |
| S6 | approximate-belief 完整策略稿 | 加权 continuation、law TV、历史耦合、完整策略误差及 2E+规划差 | 完整读取用于去重与范围对照；原 SOURCE_ONLY 状态保留，未将其全部定理重新授予执行资格。 |
| S7 | TV/W1 完整终值 law 误差稿 | 终值 TV/W1 模量、策略 law、候选两侧扣差、全类统一条件 | 本稿保留相同接受逻辑，以完整收益 L2 作为另一种可证输入。 |
| S8 | 固定组合矩/编译误差 v2 | eta+2e 上确界差、实际编译误差、费用与取得性 | 复用 sup 写法，不重新引入最优点必然取得的旧缺口。 |
| S9 | moment NDU 增量审文 | 已给 L2 方向导数与非单调尾部例子、矩误差 | 本稿进一步明确正交几何给出的锐系数，但不称这是从未出现过的数学结构。 |
| S10 | paired CVaR-NDU | 均值−CVaR−调用成本、配对统计与公共历史耦合 | 与式 (1) 不是同一目标，不搬用 24.06 等系数、有限样本界或其独立单元。 |

## 实际实现与数学对象的准确对应

S1/S5 的标量风险 F 是 mean−beta*Delta*(sqrt(1+variance/Delta)−1)。S2 的稳定等价式为
beta*variance/(sqrt(1+variance/Delta)+1)，随后把 mean−penalty+Delta*reward 送入 H 的反函数求解。这里稳定代数相同，不意味着 F64 计算与实数完全一致。

S2 基础 profile 还限制有限原子、效用/奖励区间、rho>lambda、beta*bound 与范围裕度，并返回 DENY_ALL。主证明没有修改这些工程约束。若接单步 U，必须追加同 H 的正导数下界；若接完整多期 U，还需实际递归组合证明。一个任意总收益随机变量的 F 不能在没有等价证明时替代已有多期 NDU。

S3 对缺失创新方向、不同条件信息、单位与时间的边界同样保留。本文没有逐一核验 NDU 原论文；公式身份依据实际仓内定义，全部所需 L2 代数证明在新正文中自足给出。

## 本稿实际新增的可用接口

1. 完整净收益 D=X−Y 的均值和中心化部分正交，给
   |Delta F|≤|E D|+beta sqrt(Delta)||D−E D||2≤sqrt(1+beta²Delta)||D||2。
2. 全域系数的非平凡 L2 空间锐性及退化常数空间例外。
3. 标准差上界与完整收益区间宽 R 的更紧系数；给有界两点类的锐性和 R=0 的例外。
4. 将实际候选/原点分别对其代理的有效耦合误差接入已有的严格改善下界。
5. 机器可读的适用合同：没有可信完整收益、正确边际耦合、费用、选后统计或实际对象身份时返回 NOT_COVERED，不凭调用者布尔量产生资格。

这是源审与定理接口补充。没有实测新的回报 law、没有证明 Pocket 的真实金融收益 L2 差，也没有更改已失败或已通过实验的资格。没有增加 HIA opcode、工具、运行时 verifier 或生产权。

## 保全与计账

新正文、适用合同、十项来源描述符、作者自检与 manifest 是本轮完整交付。Git 只建立 immutable objects，不移动 ref；由 root 统一合并和 Library 保全。没有复制私有市场行、checkpoint、launch nonce 或远端能力凭据。

本轮模型/consumer/过滤器/DP/oracle/RNG/样本/求解器/native/权重修改均为 0。文件读写和原字 hash 仅用于来源与出版物保全。作者证明完成不等于新增独立 peer 审、科学执行或真实收益资格。
