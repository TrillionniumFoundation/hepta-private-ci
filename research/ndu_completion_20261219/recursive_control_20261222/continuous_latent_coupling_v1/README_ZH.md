# 连续 latent、reset 与全局 NDU：独立复核与一般式勘误

本件补齐 encoder 抽象与离散 NDU 求解之间的一项理论缺口。原五组参考只使用声明的数学分布，不新增自然模型输出。五组、15 个原 profile service flow 的一次原执行完成；原独立检查为 352 项，Root 以自己的有理数、128 项 factorial 指数界和另一种 Möbius 形式完成 398 项检查。原结果全部通过，原入口未重跑。

## 1. 对训练和推理的具体约束

连续无原子 law 与有限经验分布的 TV 为 1。因此，不能把有限样本的 TV 公式直接当作连续 latent 的逼近保证。需要显式的 quantizer 和同一个 coupling，把连续状态到代表点的误差与 finite-bin probability 的统计误差分开。

同一 embedding 的最终距离不足以定义控制状态。实际状态还须保留或可恢复公开 history/belief、held P、elapsed/remaining clock、累计费用 C、pending/完成状态和合法动作。first-passage 还需要路径或已证明充分的 hitting statistic。这里的三类反例给出真实排序反转，说明这些字段会改变最优动作。

在同一个 coupling 下，设 child representation error 为 e_child、平均距离为 ε、边界跨越概率为 β、真实 continuation jump 总预算为 J。若局部 Lipschitz 条件成立，原 Riccati service 的合法误差为：

e_service ≤ κ(E e_child + Lε + Jβ + η_pre) + ε_E + η_post。

mean 前的误差乘该层 κ，backup 后的数值误差直接加；不同 coupling 得到的最好距离和最好 crossing probability 不能拼在一起。共享 child 的所有 incoming 权重必须相加。

已证明的固定策略 uniform value error 还需要双向匹配策略类才能推出 regret ≤ 2Δ + ε_opt。自然模型的 L、J、β、条件 law 和策略类覆盖仍需实际数据或独立证明；没有把这些未知量默认写成零。

## 2. 固定结果与反例

| 组 | 已核对结果 | 对接口的影响 |
|---|---|---|
| 连续 reset | W1=1/2097152、TV=1，NDU 差恰为4，safe/risky 排序反转 | 边界状态必须单独处理 |
| First-passage | 最终点距离0，路径距离1/524288，hit/no-hit 和排序反转 | 最终 embedding 不能代替路径事件 |
| Public state alias | 相同 latent 下，P 与 C 各能改变排序；过期 clock 删除 delay | 状态键必须包括控制条件和菜单 |
| 共享 child 正例 | 精确 mean 差1/192，W1=1/16；五动作中 robust winner 保持 | 完整图误差运输可以形成可判定的选择 |
| Boundary strip 正例 | 512个解析 bins，crossing 上界1/16，jump-inclusive mean 界129/1024 | bin 数量不等于新增模型样本 |

共享 child 正例的根差区间为：
[431797839721135111190710225, 431797839721135111190710229] / 79228162514264337593543950336，
约0.005450055。只保留最后一条 incoming edge 的错误权重，在该例中会低估真实误差。

原执行87ms和 Root 的计算仅为纯数学检查，不能解释成模型、训练或硬件性能。

## 3. 发现并纠正的一般 hitting-time 公式

原证明 §7 写成 |τ−τ_hat|≤d_sup/v，但当 v 是 h∘ω 的横截速度、d_sup 是状态路径距离时，少了 h 的 Lipschitz 常数 L_h。修订为：

|τ−τ_hat| ≤ L_h d_sup/v。

同时明确共同时间域、crossing window、窗口内横截条件、窗口前严格 margin L_h ε<m，以及 L_h ε/v≤r。hit 定义为 h≤0 时，窗口前 margin 的等号会允许提前触零，不能无条件放行。

符号反例 h(x)=2x、ω(t)=1/2−t、ω_hat=ω+ε 给出真实时间差 ε；原界 ε/2 错，修订界 ε 正确。五组固定参考均直接按 h=id 或显式积分计算，没有依赖这一错误的一般公式。因而原输入、源、结果和首次执行都保留，修订只改变两 hunk、+4/−2行文字，不重跑原入口。

原“已接受 Rust Q48 / DAG”措辞同步改为“已接受的数学 Q48 / DAG 参考”。本证据中的静态状态不能替代另行执行的 Rust crate gate。

## 4. 原件、复核与复现

- SOURCE.envelope.json：原source blob 536b09ae790003989f6757090f4fd8952677c94b，69522B，SHA256 04cbf7348f55678be5b1e3461d44cdf68bbc013637ce5eece7c411db6a919763。
- ACTUAL.envelope.json：原source+actual blob 9852e96ce53c85704efac2974a4175034625a6b4，112822B，SHA256 22e8e065722f55be355dd597bf40382ebf6dc4921ee0d25bff9d06105c0ab7b0。
- CORRECTION.envelope.json：修订包5673396c677e04df16e01810472923f96a81a8b6，44564B，SHA256 84712dd5a8d8b77598e1a32b8beab9c39c5f910cb13c728975df98102e2a9a06。
- 原 RESULT.json：33311B，SHA256 eda9c3bbf0c032823257ee6e11e4707a2cdb13aed33e8e3306969dc4e1d834dd。
- ROOT_VERIFY.js：独立398项检查，15个 flow，3×128指数项，2653个有理数结果，最大1379bits。没有调用原 producer、checker 或旧 fixture entry。

可用相邻 tools/extract_utf8_envelope.py 恢复原字节，并按相邻 EVIDENCE_REPLAY.md 装入辅助函数和封包。*.view.json 只是读取方便的重排视图，不能替代原 JSON 的字节身份。修订后的 THEORY_AND_SCOPE_ZH.md 是当前阅读版，旧完整原文在两个原始封包和 correction parent 内永久保留。

首次 source packaging 的依赖 SHA 字符串抄录错误也保存在原 SOURCE_PACK_FIRST_FAILURE.json：更正发生于 freeze 和数学入口之前，未改变算术源或固定输入。它与本次 Root 发现的一般证明缺因子是两个不同问题。

## 5. 本件完成范围

本件闭合的是已声明数学分布下的连续到有限抽象误差推导、反例、完整图传递核验，以及一般横截公式的修正。实际生产 quantizer、conditional-law estimator、可见 reset protocol、自然四模态 decoder 和真实模型 held-out 评估仍需继续实现与实验；本件不将它们写成已完成。
