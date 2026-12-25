# 两种 law 状态势诊断：独立静态审查

审查者：`/root/methodology`。仅阅读冻结源、证明、协议与原 `ndu_constrained_lp/SOURCE.py` 的闭包/secondary loader；没有执行新诊断、概率乘积、LP、PMF、模型或候选。没有修改三份冻结文件。

## 冻结身份

| 文件 | 字节 | SHA256 |
|---|---:|---|
| POTENTIAL_SOURCE.py | 20052 | 90ed87f73b6e877b2a97f975d6468c54a8cb677dca711fdc89f5d11eb6da84a4 |
| POTENTIAL_PROOF.zh.md | 8463 | 537b1eeed9f5fe9c3caaaf95bf60cc4c173464ebfd483b4a7e4649006960fad5 |
| POTENTIAL_PROTOCOL.json | 3448 | 71e693f87695a69aaec5de34f22778feb406314bd7120e8a7f7817b0c39b1619 |

## 结论

未发现阻断本次已固定诊断执行的数学或实现问题。这个结论不是诊断已通过，也不是共同策略收益或 LP 化已成立。

1. 源码先分别对 `(parent, action, child)` 聚合两种精确转移概率，再检验 `rho(child) P0 = rho(parent) P1`。原 event 仅作支持分类及来源索引，避免以更强的逐 event 条件错误否定原 occupancy 转移条件。
2. 源码的 P0 读数与原闭包 loader 相符：四段、833 个唯一索引、396 节点、437 event、同 state/fee/tick/child。P1 使用原 archived binary64 转 Fraction 后逐行精确归一化，child 的 fee 增量也使用原 binary64 的精确 Fraction；没有以 learned 概率替换 P0。
3. 若全部边等式成立，按拓扑序有 `d1=rho*d0`，再由同一 Markov 策略有 `x1=rho*x0`。零 rho 与策略零占用不妨碍该归纳。源码明确要求本次源的全部节点 primary 可达、全部原 primary event 正概率；若不符先保留 PRECHECK 后失败，不在未覆盖的零支持情形上继续给出势结论。
4. 每个 primary 正概率 canonical 路径确定唯一候选 rho；任意真正的势必须与它相同。每条聚合边的 residual 用 Fraction 精确判零。失败边按最小子节点 tick 选择，两个路径重新独立乘出 chance 概率，交叉积非零；全部更浅边残差为零且每边 tick 加一，足以支持所声明的最短深度冲突。动作概率不混入 chance 比值。
5. 潜在 public-state+fee 别名另列；即使势存在，出现别名也不放行无约束单流 LP。该门只限制本诊断的证书范围，不等同于证明 159 压缩特征没有别名。
6. 两种 terminal posterior 独立读取并保存；边势不被当作终端结果 RN。每个已访问 state-action 的旧逻辑调用价为一，终端总调用 tick+1。固定 eta 对的 CVaR 代理与相对各自基线的 minimax 表述是条件下的后续构造，本次没有求解任何新 LP；两个 law 的 eta 不被强行设成相同。
7. 失败仅否定这项聚合边状态势证书。源码与证明没有把它升级成所有共策略、所有 LP 表述或跨 law 改善的不可达证明，也没有自动引入历史控制器或把 159 权重表达能力视为已满足。

资格解释必须保留原范围：只对已曝光的固定 source graph 作概率恒等式诊断，0 新模型/PMF/LP/候选/native。运行时的实际资源、终态和正或负结果应另行保存；本审查没有取得这些运行证据。
