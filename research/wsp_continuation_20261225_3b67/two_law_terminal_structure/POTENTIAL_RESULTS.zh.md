# 实际结果：单一节点边势在五个终端汇合处精确失败

冻结概率诊断只执行一次，正常退出。437 条聚合边中，432 条带状态势的平衡等式精确成立，5 条势残差精确非零；五个子节点全部位于 tick=6。这个结果拒绝把原两种 law 全图当成一个精确 state-potential occupancy LP；它不拒绝共同 continuation 策略，也不证明两种 law 的共同正增益不可能。

## 来源和执行

- 固定输入 ZIP：727420 B，SHA256 `fc1072463d66ab1a85eddde2353db431b0dc0f5c6756c58c92caec577cd31a94`。
- 冻结源码：20052 B，`90ed87f73b6e877b2a97f975d6468c54a8cb677dca711fdc89f5d11eb6da84a4`。
- 冻结证明：8463 B，`537b1eeed9f5fe9c3caaaf95bf60cc4c173464ebfd483b4a7e4649006960fad5`。
- 协议：3448 B，`71e693f87695a69aaec5de34f22778feb406314bd7120e8a7f7817b0c39b1619`。
- 原 RESULT：1599351 B，`850a5f7ed41b4406a67891c965b33e55e0d00c9128689e7dbf3ab0bacdca64bb`。
- 原 Fraction 字典：799934 B，`fe048d7b238c89f2394a90fc69cd07d4b7e815a710c92c276371949d28353812`。

实际外层 wall 为 0.667801666 秒，子进程 CPU 0.650095 秒，峰值 RSS 37172 KiB；stderr 为空。原程序记录的 0.509312185 秒只是 RESULT 写出前计时，不能代替总耗时。执行上限为 30 CPU 秒、45 wall 秒、256 MiB 地址空间；没有触及这些上限。只有这一次新概率诊断，0 新 LP、PMF、价值 DP、模型调用、native 调用或候选。两份独立预执行审阅保留在同目录。

## 完整支持与信息检查

396 个节点在两种 law 下都可由某个合法动作序列到达。437 个原 event 均为双方正概率，聚合后仍为 437 条边；其余三类零/正组合计数均为 0。833 个原闭包标量各消费一次。根 rho 精确为 1。

原图有 42 个双入边汇合节点，其余为根和 353 个单入边节点。完整 public-state+exact-fee 身份有 396 个，无不同节点的观察别名。这里的 Markov 类仍是完整 source state+fee 类，不是原 159 个参数的可实现性结论。

所有 396 个节点的两种 law terminal posterior 都不相等，不能从控制边势移用终端收益系数。每个 law 的 posterior、fee、tick+1 逻辑调用次数均独立保存。最大全行归一化修正的精确 Q64 是 92416/2^64；本次没有为了使等式成立而修改这些已冻结概率。

## 五处缺陷

以下 residual 定义为 `rho(child)*P0-rho(parent)*P1`。区间端点都要除以 2^64，等式判定始终使用原 Fraction。

| 原聚合边 | parent / action / child | child tick | residual 的 Q64 外包 |
|---|---|---:|---|
| 174 | 72 / WAIT / 167 | 6 | [17391,17392] |
| 215 | 84 / WAIT / 202 | 6 | [13324,13325] |
| 256 | 96 / WAIT / 238 | 6 | [18432,18433] |
| 297 | 109 / WAIT / 272 | 6 | [17391,17392] |
| 344 | 123 / WAIT / 312 | 6 | [13324,13325] |

五条边自身的 P0、P1 均精确为 1。五个 child 合法动作只有 STOP=0、SUBMIT_0=4、SUBMIT_1=5，没有 continuation。各 child 恰有这一条非零 residual 入边。因此任何非终端 state 的 occupancy 比例仍精确成立，缺陷可以局限在五个终端状态处理。

## 最短反例

最短冲突为 tick=6 的 node167 / state158，exact fee 为 `5224175567749775/18014398509481984`。两条路径的动作分别为：

- `[READ, WAIT, WAIT, WAIT, READ, WAIT]`，节点 `[1,3,11,29,77,167]`；
- `[READ, WAIT, WAIT, READ, WAIT, WAIT]`，节点 `[1,3,11,26,72,167]`。

两条路径到达同一 public-state+fee。primary chance product 精确相等，secondary likelihood ratio 分别约为 0.9990380224374557 和 0.9990380224374548；其差约为 9.427817627e-16。精确交叉积严格位于 `[22,23]/2^64`，不能作为零处理。全部 child tick<6 的边等式精确成立，因此见证深度最短，无需枚举所有历史。

不能因为差值很小就推定它的成因、重生成概率或替换原 law。原 Fraction 和全部逐边证据均已保存。下一步利用“缺陷仅在终端”的精确结构建立上下界，保留原两种 law，并在原分布上验收任何未来候选；该设计另见 `TERMINAL_DEFECT_BOUNDS_AND_LP_DESIGN.zh.md`。

## 保存状态

三份原结果已逐字打包为 `POTENTIAL_Q1.private.zip`，558420 B，SHA256 `1f1047404d620443fcb48187a2b91805dfbc7738c6092e2c426aaded19ff8f4a`。ZIP CRC、原成员字节数与 SHA256 全部核对；未重排或重写原科学 JSON。`POST_RUN_EXTRACT.json` 是明确的事后摘录。根代理另作只读源数据重构，保存 `ROOT_SAVED_AUDIT.py` 与对应 JSON，核对 833 闭包标量、437 事件、396 节点、五处残差及最短见证；没有新策略或模型执行。

## 概率含义澄清

这里的等式是rho(child)*P0=rho(parent)*P1，并不表示P0=P1。原记录在tick2已有概率不同的可观测事件；微小终端势残差不是完整轨迹TV上界。详见[原记录反例与更正](../law_observation_scope/CORRECTION.zh.md)。
