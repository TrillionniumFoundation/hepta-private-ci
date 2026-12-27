# 六模块证据映射：独立只读审阅

本轮最强证据是 **Continuation Q 的实际写回、受限表示域的不可表达见证、NDU 目标错配归因及失败回滚**。尚不能写成“六模块权重缺陷均已定位修复”。以下只核对已保存源码、审计和 v1–v5 报告；本审阅新增模型、world、科学运行、网络或生产调用均为零。

| 语义模块 | 实际发现与已证明范围 | 仍缺证据 | 具体下一实现出口（设计建议，未执行） |
|---|---|---|---|
| **状态表示** | E6 是 public43+mass33+bank9→85→48 tanh→4。费用列 `w1[:,3]` 全零；已有 TRAIN 两个可达状态 hidden49+mask、原 scores 相同，而 λ=1/4 teacher 的唯一最优动作相反。因此固定表示的 147 参数头不能同时实现这两个目标。两处 teacher 占用均为 0，**未证明正根损失**。[1][2] | 零列不单独证明错误：原风险中性目标可能对沉没费用不敏感；尚缺正占用、独立样本上的表示损失与修改收益。 | 在规划器先加入“可达状态碰撞＋占用＋目标间隔”证书。若确有相关容量缺口，再为 `public_features/represent` 定义费用可见的新编辑域；改共同 encoder 可能改变 belief，须重新声明保护边界，不能沿用原 147 域身份。 |
| **First-Passage / Reset** | 实际 E6 属于 renewal，31 active+2 refractory 状态；forward 消费 12 张导出表。现有表最小元素为正，最大行和误差约 8.1e−14。仅改 raw 而不重绑表，Actor 不会消费修改。**REPAIR 动作、GRU reset gate、物理触界后 reset 是不同机制**；本轮没有已修复的物理 reset bug。[1][3] | 表合法性不证明物理 law 正确，也不证明事件顺序或策略最优；independent law 是有限空间 CTMC，并非精确 Brownian 或市场真值。 | 建立 `raw→generator→tables→Actor` 的同一来源清单与原子重绑接口；验证边界/复位顺序、概率质量及实际表消费，再以独立 law/新数据评价整策略。先补链路证据，不直接搜索 raw 权重。 |
| **Call / Put 双通道** | E6 bank 是三阈值×三 horizon 的上尾概率；SUBMIT_0/1 是数字终端收益对。原分数为 1−2p 与 2p−1；两者合法且 p≠0.5 时，STOP=0 不可能获胜。Continuation 编辑不能解除这项 terminal 域限制。Pocket 的 PRICE 区间类、ACT/ESCALATE 回答正确性类，**没有金融买卖或 Call/Put 等价证明**。[3][4] | 尚缺金融标的、payoff、到期/折现、费用及执行动作的显式映射；未证明 vanilla Call/Put parity 或成本后双通道收益。 | 首先建立 typed payoff/action adapter，区分尾概率、数字提交、金融期权及执行权限；只在同一单位和 payoff 下验互补/对称关系。改变弃权或 terminal 预测须另开 decoder/第四输出编辑合同。 |
| **Belief** | 原第四 head 的 sigmoid 与 learned 解析 posterior 不是同一对象；mass 确实进入输入。既有 belief_only 是行为/decoder 消融，learned law 下 mean 改善、independent law 下反而降低，不能称权重修复成功。独立转移 law 仍共享 learned confusion。[1][3] | 自洽 posterior 不等于独立真值；缺少未来数据的校准、观测似然失配归因及 belief→terminal 的收益证据。 | 对 posterior、第四输出、confusion 分别设身份与更新合同；先用独立标签做概率校准和 payoff 验收，再决定是否开放第四输出/观测模型的权重支持集。不能把 privileged posterior 注入候选。 |
| **Continuation Q** | v3 已真实修改原 `w2[:3,:],b2[:3]`，保护其余 4177 词；同目标 Direct 的 actual-saved 代理 gap 约 1e−14，Adam4096 约 .002。实际 mask、首 argmax、F64 加法、球约束、原 Actor 和整 gzip 回滚均核验。但 Direct/Adam 的新测试质量门失败；Direct−Adam J 的区间跨 0。v4/v5 只改三偏置，全图前缀资格保证已检查图上 calls 非增，仍不能保证 mean/J。[4][5][6] | LS 代理最优不保证动作间隔或 NDU；固定 terminal/表示域外缺陷不能由三头修复。尚无公平全网络训练替代结论。 | 优先增加“支持集容量→实际分数间隔→占用加权损失→约束验收”规划接口，沿用真实保存词和未缓存 probe。若提出新损失或扩域，须另预注册并换新选择/测试，不能重调已曝光测试。 |
| **NDU 价值控制** | 当前 J=mean−pooled CVaR95/4−inclusive calls/100；先混合 PMF 再求 CVaR。固定 η 的 Bellman 占用恒等式已精确归因：v1 teacher 自身超调用预算，direct 的 READ/WAIT 占 gap 约 73.74%。v5 将 strict 与原 J 分成真实合同，恰选同一 γ=1/64；两 law 的 J 均下降，分别回滚。失败不能只归咎于严格分量门。[1][4][6] | 固定 η、离散 λ 和某候选的 L 值均不是全局最优证书；有效对偶上界需要 `supπ L` 或其可证上界。当前目标尚未计全硬件、研究、滑点和执行成本，也无新市场收益证据。 | 将 η 阈值差、影子价修正、actor 受限域及三个预算纳入同一个 capacity/acceptance 合同；分别记精确有限目标、泛化区间和真实成本账本。对所有新方法保留独立评价、失败臂与原字节恢复。 |

## 综合报告必须保留的五条边界

1. **模型身份：** Pocket 六张 LoRA tensor 不是上述六个语义模块；E6 的 159 外加残差、原 147 参数和原三偏置也是不同编辑域。
2. **动作身份：** ACT/ESCALATE 不等于 BUY/SELL；E6 STOP 弃权也不等于 SUBMIT 终端提交。
3. **调用账本：** v3 的 342396 次 `predict` 含 2304 次未缓存 probe；其余复用受保护的 `represent`，重算原网络和 decoder。不能称为 342396 次完整表示＋网络 forward。相同 checkpoint 的行为复用另计。[5]
4. **原生边界：** HIA P641 已做 F64 **词的整数编码校验/替换**及真实缓冲区桥接；没有因此实现 native F64 矩阵乘法、完整 Actor、PMF、精确球或 gzip。host 与 native 责任不能合并成“全原生神经算术”。[7]
5. **结论层级：** 解析算子正确、参数写回正确、代理优化证书、有限策略质量、未来市场收益是五层证据。本轮支持受限解析/实现合同及已报告的有限测试结论，不能从前一层自动跨到后一层，也不能宣称六模块已修复或全局策略最优。

## 依据

- [1] `neuron_audit/NEURON_AUDIT.zh.md`、`E6_CHECKPOINT_AUDIT.json`：原 E6 审计、belief 消融、32 TRAIN 的 Bellman 归因。
- [2] `publication/research/wsp_continuation_20261225_e044/head147/HEAD147_STATE_ALIAS_SCOPE.zh.md`、`neuron_audit/HEAD147_FEE_ALIAS_WITNESS.json`。
- [3] `neuron_audit/ls159/source/{joint_deploy,joint_law}.py`；上游 `research_contract/SIX_MODULE_INTERFACE_BOUNDARY.zh.md`。
- [4] `publication/research/wsp_continuation_20261225_e044/NDU_EDITING_CONTRACT.zh.md`。
- [5] 同目录 `HEAD147_V3_RESULTS.zh.md`；`neuron_audit/bias3_v5/semantic_actor.py` 的缓存/原 predict 合同。
- [6] 同目录 `BIAS3_V5_RESULTS.zh.md`：两选择合同、新测试、成本与失败回滚。
- [7] 同目录 `WSP_NATIVE_SUBSYSTEM_ARCHITECTURE.zh.md`。审阅所读文件的摘要见伴随 `sources.json`；所有建议均未修改冻结科学源。
