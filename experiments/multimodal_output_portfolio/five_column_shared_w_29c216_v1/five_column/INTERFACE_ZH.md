# 同点五列到一个候选：可实现接口与缺项

## 1. 当前范围

库已实现小规模精确 Gram 方向选择，实际模型连接仍是未来独立调用方工作。本包既不加载共享 W 数组、十个 R 返回，也不创建新 F ticket。冻结 shared-W `acb8cb6e16585595c6d1ebcb738e98731ecc907f53331158763b44b505e7099d` 不改变；本稿不是它的部署修复或同一候选重跑。

现成可复用入口位于该包 `source/sw_proposal.py`：每列调用 `eg_replay_sum.aggregate_column`，完整两行的共享 W cotangent 求和，不额外除以 2。该实际接口、两 F/同点/十 R 来源和共同参数身份要沿原门进入下一 proposal；这里不以 Gram 的 PSD 替代它们。

五列必须指向同一 W、同一时点、同一 N2 行集合、同一目标定义与外部偏好/费用。四 H 是各自完整两行目标的 cotangent；不能拼接不同参数点的列、把旧 embedding bar 冒作新 F 的反向、把冻结 hard payoff 的条件导数标为 changing-codec 梯度。provider 新版本必须另行绑定实际来源，本文不推断它已成功准备或运行。

## 2. 最小纯函数 ABI

调用前将本包 `source` 和 `dependencies/quality_vector/source` 放入确定的导入路径。所有数值参数用 `Fraction` 或精确整数；bool/float 不被数学 API 接受。每次 `retain(label,value)` 必须先保存完整值再返回含 durable=true 和完整 SHA256 的 ACK。

| 函数 | 输入 | 完整返回用途 |
|---|---|---|
| `gram_hull.minimum_norm_hull` | 1–5列的 exact PSD Gram | 31面以内的全部返回、凸系数、各列斜率、范数；全严格方向或零凸组合证据 |
| `quality_routes.j_priority` | 5×5 Gram、4个一阶下限 | 原 `solve_gram` 全返回与原五列 lift 系数；J−二次步长惩罚的有限线性最优方向 |
| `quality_routes.minimum_norm_margins` | 5×5 Gram、J/H五余量、平方半径 | 原QP全返回、原顺序系数、重核斜率/范数、半径内可行或最小范数超过半径 |
| `gram_hull.find_farkas` | 至多5个约束法向量的Gram、对应rhs | 非负归一零法向量组合与正rhs矛盾；仅线性系统不可行 |
| `word_landing.gram_slope_enclosures` | 5×5中心/外部绝对误差、系数 | 斜率和范数的有理包围；不产生或验证外部误差界 |
| `word_landing.landing` | 5列、1–8个合成F32旧/新词、理想位移 | 精确解码、实际位移与斜率；不是生产大矩阵cast或高维更新入口 |

QP只复用 `dependencies/quality_vector/source/feasible_direction.py`，其原256bit输入、4096bit中间值、300000计数运算、8约束/256面上限不放宽。本包实际入口更窄：四质量或五余量，最多5×5或附零列后的6×6矩阵。

## 3. 高维实现应返回的最小对象

未来生产调用方需要明确记录以下对象，不能凭一张5×5表隐含它们：

1. 同点完整输入/owner/五列来源，以及每列两行 R normal、完整 gradient_reference、列名和数组字节身份。
2. 列预缩放 s_i 和固定 metric M。原实际F64除法结果与精确原词/s_i分别标明；如果用近似Gram作proposal，可以不冒充严格Gram证据。
3. Gram 全15个独立项和对称展开。如果用精确原词内积，需要有界逐词流式累加或明确区间误差；本包没有实现对大 W 的无界 Fraction 累加。
4. 全部候选面与完整求解返回。不能把资源退出当线性不可行，也不能将“全严格不存在”当“J严格/四H弱不存在”。
5. 实际 lift d=M^{-1}Σa_i g_i、共同正缩放、原 step/box 规则与最终 F32 新词。非零下限要在变换后重核，不能盲目 maxabs 缩放。
6. 实际位移 Δ、真实数组维度/精度与可得的线性斜率诊断。它们只是 proposal 诊断，不是硬质量验收。

对于当前大 W，可先用绑定的近似 Gram 和现有五列数组实现一个候选，再由完整实际端点评估决定接受；缺少统一 Jacobian 误差不禁止这种有限步研究。若要发布“方向在真实微分意义下可行”，则须补有效 Gram/VJP 误差或精确列语义。

## 4. 建议下一版本预固定控制流

固定选择 `j_priority(G,(0,0,0,0))`，不在看过 trial 结果后切换目标。如果返回零方向或未完成，就 HOLD；否则在规定坐标/精度/step规则下只提出一个 W_trial。若用户规范要求四个正斜率余量，改用事先固定的 `minimum_norm_margins`，把半径和余量一起声明；不能在本次 trial 失败后换一套 margin。

之后用新参数的真实投影/池化生成新票据，执行完整新 NDU 图与全部输出，再按原边界先封72payload、后读已授权旧目标，保留 J 与四实际 hard gross H、原 posterior/条件law/psi/fees。`sw_accept` 的当前词值比较或未来严格区间比较须各自有明确目标语义、完整来源和 reference；初始 H floor 与“相对 current 不降”不是同一接口。

一次拒绝、同词无变化、不可行证据和指标下降均是正式结果。资源预算按真实所有生成/评分/反向调用计，方向幅度小不减少整块 compute 费用。此方案是给已有模型链选一个参数 proposal，不是连续算力 allocation，也不是全局策略/参数最优求解器。

## 5. 已实现与未实现

已实现：严格小 Gram/PSD门、凸包全支持枚举、原QP复用、正J/四H余量最小范数与半径门、有限Farkas证据、外部Gram误差传播、F32词落点诊断、固定纯代数资格与有界原件保全runner。

未实现：生产高维Gram适配、完整模型梯度证明、changing-generator hard codec闭包、新 W 的真正F票据与完整NDU重生、真实模型端点区间和训练收敛保证。它们不能由本次19个合成入口返回补齐。当前作者只做源码/AST/元数据；实际资格与未来模型运行由root分别准入。
