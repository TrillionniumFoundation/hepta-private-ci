# 独立审查补充：三项 P2 的 V2 关闭核验

审查角色：独立源级数学与证据复核（助手），不是外部同行评议。仅阅读三个 V1→V2 精确 diff、冻结文件及 root 已保存的执行原件；本审查没有重跑网格、模型、NDU 或其他实验。原两份 REVIEW.md 与 V1 原件保留历史。

## 固定新身份

| 文件 | bytes | SHA256 |
| --- | ---: | --- |
| THEORY_V2_ZH.md | 5727 | 8d18da752bb51894381d42b07dfe3eb391966f0016811c90c6e1dc6edab4b6ab |
| check_variance_bound_v2.py | 3843 | fa9951c48332363fef77b7ca7a97e6dc687a6cbaef3c6339512621acfa46c8ae |
| ../graph_composition_v2/THEORY_V2_ZH.md | 4214 | 7ae1c46d950fb0b969643efd112953aab39c2cde82954bc119f46f03ee62406d |
| SOURCE_FREEZE_V2.json | 1060 | 6e6db62c98baa120e552e02e7f825110461f26c8e83eb96308587cf77e39666b |
| EXECUTION_V2.json | 2158 | 7dc7a5cbaa9d228bcfd4db7a955c739bf87a192d0c52cd1ed9a86819676c4cb2 |

## 结论：三项 P2 对这些 V2 版本均关闭

| finding | 精确修改及核验 | 状态 |
| --- | --- | --- |
| P2-M01 | memory 理论现在明确固定 D、β、Δ 及共同正 ℓ 下，O(√κ) 只属于分布贡献；总单步界另含奖励误差，终端/数值/抽象/求解误差不随 KL 自动消失。还显式固定共同 profile、因果信息、策略类、相关可达域及后继并集和随机化顺序。 | 已关闭 |
| P2-E01 | V2 的全部资格断言改为显式 require；失败时 raise ValueError，不会返回成功对象；计数只在检查成功后增加。没有使用 assert 作为资格门，优化模式不移除这些调用。root 的 normal 与 -O 两份原结果均绑定同一 fa9951… 源，实际优化/调试字段与执行命令一致。 | 已关闭 |
| P2-G01 | 新图论文本显式假设共同合法域上的 E_x(t+1)≤ηE_x(t)+βE_m(t)+ε，0≤η<1，β、ε 为非负统一有限常数，且另证 E_m(t)≤M_mem<∞。这正是活动误差几何递推需要的前提，并明确 β 不是由活动自收缩免费推出。 | 已关闭 |

修改没有改变 TV 方差引理、最大耦合、KL 界、有限时域递推或 2E 后悔界的核心公式；新增域条件与原证明相容。图论修改只补齐 MEM 耦合前提，不把 HOLD 增益 1 改称全状态严格收缩，也没有扩张为已测得实际全图 G 的资格。

## 已读取的 root 执行原件

| 原结果文件 | SHA256 | 原回执及结果 |
| --- | --- | --- |
| RESULT_V2_normal.json | f8c73afe8c8a581be93fb1357ffe9587081e009cbbb3fd8fcd7276b6bb404ef5 | exit0；优化级0；debug=true；24843 配对；49961 显式检查；all_passed=true |
| RESULT_V2_optimized.json | 55f4dc7a36669dbad7c2434b71579bd2d31b98a9cda055e82238aec5648d012c | exit0；优化级1；debug=false；24843 配对；49961 显式检查；all_passed=true |

两份结果均为 1211 bytes；对应 stderr 原件均为 0 bytes，SHA256 为 e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855。结果摘要与 EXECUTION_V2.json 的记录、SOURCE_FREEZE_V2.json 的源码身份匹配。

计数也与源码结构一致：2×24843 个均值/方差检查，加 273 个零 TV 检查，再加 2 个边界/负控制检查，合计 49961。两模式是同一网格的配对执行，不算成不同独立科学任务。有限网格继续只核对指定点；统一常数的最优性及其余定理仍依赖原解析证明，不由这些运行升级为实证全域证明。

关闭状态仅绑定上表精确 V2 身份和本次读取到的原回执；不改写 V1 审查历史，不声称已建立真实模型的统一 KL、效用提升、全局图稳定、HIA 或完整 LEARN/RSI 闭合。
