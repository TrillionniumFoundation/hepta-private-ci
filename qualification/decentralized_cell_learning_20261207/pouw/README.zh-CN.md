# Trillionnium-Chain 审计与 useful-work 成本可识别性反例

## 结论和覆盖范围

这轮复核没有发现可以诚实报告为新修复的生产安全漏洞。已有代码已经明确区分受信任本地主机上的执行记录、条件性效用统计、普通合同支付和共识 chainwork。不能把代码主动保留为 `false` 的独立用户真实性、完整物理成本、公共结算授权重新描述成已经解决的能力，也不能把这些已声明边界伪装成这轮新发现的漏洞。

本轮新增的是一个可执行、精确有理数的反例：**最优终态相同，完整权重检查点也相同，不意味着实际执行过相同算法或消耗过相同资源。** 它直接限制“快速权重编辑完成了原本需要大量 BP 的任务，所以可以把省下的 BP FLOPs 计成共识工作”的推理。更快的合法算法对模型训练有价值；共识安全必须面对这个更快算法，而不能继续按较慢算法发放安全信用。

审计进行了完整树路径元数据检查和关键训练、评价、标签保管、支付源代码检查，**不是对 44,700 个路径逐行完成了语义审计**。主分支、开发分支与历史 evidence 分开计数；历史 evidence 不能算成当前实现。没有远程写入、合并、发布或主网激活。

## 1. GitHub 真值与主线差距

通过 GitHub 连接器读取 repository、branch 和 commit API，读取时共有 165 个分支。完整分支返回保存在 `BRANCHES.json`。

| 范围 | 精确 commit | 已跟踪路径 | 说明 |
| --- | --- | ---: | --- |
| `main` | `59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88` | 41,834 | commit 时间 2026-11-15 15:24:27 UTC |
| 本轮深入复核候选 `fix/chain-panel-cluster-join-20261207` | `fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2` | 44,700 | commit 时间 2026-12-07 10:44:37 UTC |
| `fix/chain-closure-20261207-7dca` | 同上 | 同上 | 是同一源码状态，不能重复计为两次独立完成 |
| `fix/chain-clustered-usefulness-20261207` | `7631cbb721d000f7b3990d0bdf4ac813df0eaadd` | 未作为主线 | 条件性聚类统计前序实现 |
| `fix/chain-retained-panel-20261207` | `9a935ab9ef484c12732f165ef2046e64de618776` | 未作为主线 | 私有 panel 前序实现 |

主线含 36,222 个 `evidence/` 路径，候选含 38,969 个；主线 `trillionnium/` 有 1,700 个路径，候选有 1,747 个。`TREE_INVENTORY.json` 保存每个快照的顶层分类、后缀分类以及完整路径列表的 SHA-256。`scripts/dev_clustered_usefulness.py` 和 `scripts/dev_retained_panel_ledger.py` 尚不在上述 main。因此，候选已经具备的本地防重放与评价能力，不能写成默认主线已部署能力。

候选的 [`config/consensus-mainline.json`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2/config/consensus-mainline.json#L5-L17) 仍明确记录 `runtime_implemented=false`、`work_profile_qualified=false`、`active_consensus_implementation=null`、`production_candidate=false`、`public_testnet_ready=false` 和 `release_ready=false`。这是项目当前资格结论，不能因为已有部分原生代码就翻转。

[`config/pon/joint-consensus-qualification-v1.json`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2/config/pon/joint-consensus-qualification-v1.json#L25-L90) 的 13 项共识义务全部仍为 `open`，整体 `HOLD_NO_GO`：对抗者 credit 尾界、所有合法策略成本、chain growth、chain quality、common prefix、完整交付、动态参与、诚实有效进展、联合初始状态、全寿命组合、混合资源标定、native-to-model 映射、时间/target/credit 联合过程。`actual_lifetime_failure_bound=null`，不能把局部测试数量转换成安全失效概率。

## 2. 已有实现能做什么

### 2.1 条件性净效用统计已实现，应直接复用

[`scripts/dev_clustered_usefulness.py`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2/scripts/dev_clustered_usefulness.py#L199-L295) 已实现以下内容：

- 冻结 parent、candidate、采样/聚类规则、loss/完整成本规则；每个试验只有一次风险预算，重启或重放不会重新获得预算。
- 完整有序成员先承诺、后评价；前一 cluster 未完成就不能领取下一 cluster；成员在整个本地账本中不能重复消耗。
- 每个闭合 cluster 只做一次统计更新。多个相关 member 不被计成多个独立样本。
- 使用精确有理数和保守测量区间。净增益下界为 `parent_loss.lower − candidate_loss.upper − rho × (candidate_cost.upper − parent_cost.lower)`。
- 第 j 个试验使用 `alpha_total/[j(j+1)]`，所以全部候选分配的 alpha 总和不超过 `alpha_total`。
- SQLite 原子提交、冷启动恢复、幂等重放与冲突拒绝。

数学上，若每次选择、采样和成本区间都满足预先声明的条件性假设，且零假设下真实净增益的条件期望不超过 margin，那么每次的非负更新因子期望不超过 1，可形成 e-process。这个结论不要求把哈希不同错误地当成统计独立，但它要求对**完整可见历史和自适应选择**成立的条件期望假设。真实用户是否独立、外部候选是否漏报、成本区间是否真实，仍然不是这个统计程序能够自行验证的事实。

源文件第 292–295 行主动返回 `sampling_authenticity_verified=false`、`complete_cost_authenticity_verified=false`、`remote_rollback_resistance=false`、`sybil_independence_verified=false`、`useful_work_authorized=false`、`adoption_authorized=false`、`settlement_authorized=false`。这些边界必须保留。

### 2.2 真实本地 panel 与统计器已相连，仍有明确的信任前提

[`scripts/dev_retained_panel_ledger.py`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2/scripts/dev_retained_panel_ledger.py#L126-L132) 用 panel commitment 作为成员身份，不把 trial/cluster nonce 纳入成员身份，因此不能仅通过改试验名字再次消耗同一个 panel。它冻结 native ELF、源码、输入与运行策略，先保留运行意图再实际执行 `panel-run ROOT finish`；未知中断不会释放已消耗的成员或退还 alpha。

[`measurement`](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2/scripts/dev_retained_panel_ledger.py#L315-L345) 对缺失完整成本上界返回 unresolved。native CPU 与外层 waited-child CPU 存在嵌套重叠，因此取两者最大值，再加不重叠的 preflight CPU；不会直接相加重复收费。实测 CPU 下界超过外部给定完整成本上界时也返回 unresolved。

完整成本区间仍由外部给定，native 与同 UID 主机仍受信任。一次可核验的 Linux 子进程执行不能自动证明 teacher 获取、基础 encoder、全部失败训练、存储、跨主机通信、验证方 CPU/GPU 或能源的总成本。不同 owner ID 也不能阻止同一个操作者把相同语义数据重新建成一个 panel。

原生源文件 `trillionnium/crates/trnm-pon-node/examples/support/hepta_head_retained_panel.rs` 已具备随机私有标签承诺、ready/reserved/retired 生命周期、revocation、运行前持久保留和 opaque Rust 运行态；`hepta_head_grading.rs` 校验冻结 pair/source/input 和非空 retention，并从原生实际执行结果打分。这是有内容的实现，不能叫空壳。与此同时，same-UID 私有标签保管不能冒充独立数据提供者、真实用户或硬件远程证明。

### 2.3 支付路径明确区分完成实验与证明模型增益

[`native_budget.rs` 第 284–291 行](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L284-L291) 定义 `Positive`、`NoGain`、`Invalid`、`Unknown`、`Cancelled`。`NoGain` 允许在预先成立的任务/服务合同下收取实验或服务费用，但不能解锁 release/mining reward；相应限制在第 539–560 行。

[`record_native_payment` 第 1227–1230 行](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/fa0f8dc1c16bf3c015e9450561ac1ba72343c8e2/trillionnium/crates/trnm-service-settlement/src/native_budget.rs#L1227-L1230) 只记录已由实际原生 owner 执行的支付，本身不发币。代码同时明确：付过费或者本地 `Positive` 都不证明 model adoption 或 chainwork。普通赞助费可以鼓励有价值的失败实验；它不能被重标成已经证实的模型改进。

已检查 settlement engine 中的双方签名、receipt binding、nonce/period/usage 连续性与一次性 escrow 消耗。它们约束支付账务，但“不同签名密钥”不等于“不同独立操作者”，也不自行赋予输入标签或业务结果真实性。

## 3. 新的严格反例：同样终态和检查点，不同计算成本

### 3.1 不可识别性命题

令 h 表示一次完整计算历史，C(h) 表示该历史在明确资源模型下的成本，P(h)=τ 表示验证者能获得并认证的全部视图。验证器 V 只依赖 τ 和自己的随机性 r。

若 `P(h1)=P(h2)`，则对任何验证器都有：

`Pr[V(P(h1);r)=accept] = Pr[V(P(h2);r)=accept]`。

因此，若声称 L(τ) 是对所有与 τ 一致的合法历史都成立的成本下界，必有：

`L(τ) <= inf { C(h) : P(h)=τ }`。

这并非声称任何正成本下界都不可能，而是不能超过与同一视图一致的最便宜合法实现。给结果签名、登记自报 steps、记录 artifact hash，都没有让较慢历史变得可识别。可信执行证明或额外的计算困难性假设会改变 P 或限定合法历史集合，必须分别论证。

### 3.2 完全相同目标下的精确构造

使用严格凸的一维 ridge 目标：

`J(w)=sum_i (x_i*w-y_i)^2 + lambda*(w-w0)^2`。

设 `A=lambda+sum_i x_i^2`、`b=lambda*w0+sum_i x_i*y_i`，则唯一最优点为 `w*=b/A`。

三种实际执行的算法如下：

1. 计算 A、b 后直接求 w*。
2. 每一步真实重算全部训练样本的梯度。前 t−1 步使用 `1/(4A)`，最后一步使用 `1/(2A)`。前面的误差每次减半，最后一步精确到达 w*；本实验的**所有 t 步梯度都非零**，没有用闲置等待或反复计算零梯度制造差距。
3. 先求 w*，利用恒等式 `w_next=(w+w*)/2` 生成前 t−1 个权重检查点，最后取 w*。它不逐次重算 full-batch gradient，却输出与算法 2 **逐点完全一致的全部权重检查点**。

`terminal_cost_counterexample.py` 在样本数 `{1,4,16,64}` × 梯度步数 `{1,8,64,256}` 上实际运行了 16 组精确有理数实验，比较目标、输入/先验/权重、15 个查询输出、整个 canonical terminal view 和全部权重检查点。16/16 均完全一致，最优梯度残差精确为零。相同标量权重使全部有理数输入上的函数都相同，并不限于这 15 个查询。

在 64 样本、256 步一例中，按脚本声明的有理数 `+,-,*,/` 单位运算模型，直接解用了 258 次，真实 full-gradient 路径用了 83,331 次，重建全部相同检查点用了 768 次。**这些是显式算术操作计数，不是 CPU 时间、能耗、浮点 FLOPs、一般神经网络训练加速或线上攻击实测。** 未建立 attested execution history，也没有证明物理成本下界。

`RESULT.json` 保存完整结果和执行源码 SHA-256。这项实验没有生成链 receipt、奖励申领或实际结算；它没有声称发现了部署中的协议漏洞。

### 3.3 对验证成本与奖励设计的具体含义

即使检查全部权重检查点，算法 3 也满足与算法 2 完全相同的更新关系。因此，验证关系正确与识别实际做过哪种计算是两个问题；检查点数量本身不消除捷径。对于一般工作负载，是否存在廉价捷径需要针对任务和全部合法策略研究，不能由某个参考训练器耗时推出困难性。

抽样检查还有独立的限制。若固定 T 个记录中有一个错误且验证者不放回均匀检查 q 个，则漏检概率恰为 `(T-q)/T`；要把它压到 delta，就要检查至少 `ceil((1-delta)*T)` 个。若每次独立有放回抽样且错误比例 f，漏检概率为 `(1-f)^q`。这些公式需要明确的冻结记录、抽样均匀性和攻击者事先固定错误等条件。上面的代数捷径连一个错误检查点都没有，增加抽样次数不能识别它的历史成本。

所以应该允许更高效的编辑方法在任务层获得真实净效用奖励；共识层的资源信用必须按最快合法策略以及预计算、缓存、复用、失败、取消、未发布工作和跨轮残余状态重新界定。把“本可以消耗的 BP 成本”计为“已经付出的抗攻击成本”，会直接遗漏更便宜参与者。

## 4. 验证与先前工作的复用

本轮在独立 checkout、允许的本地 `fix/chain-useful-work-audit-20261207-7846` 分支运行 preflight，通过，26 packages，未修改远程策略。实际执行记录：

| 检查 | 本轮结果 | 真实范围 |
| --- | --- | --- |
| `python -m unittest discover -s scripts -p 'test_dev_clustered_usefulness.py' -v` | 12/12 PASS | 本地条件统计的重复成员、风险预算、崩溃持久化、有序完整 cluster、区间、幂等与并发 SQLite |
| `python -m unittest discover -s scripts -p 'test_dev_frozen_evaluation_identity.py' -v` | 4/4 PASS | JSON bool/int/float 类型区分及 frozen identity 拒绝路径 |
| `python qualification/pouw-terminal-identifiability-20261207/terminal_cost_counterexample.py` | 16/16 精确断言通过 | 标量 ridge 的终态/全部检查点可识别性反例 |
| 本机 Rust 原生全量构建 | 未运行 | 当前执行环境没有 rustc/cargo；不得把先前机器的通过结果冒写成本轮通过 |

已有近期研究目录 `/workspace/scratch/b611a3297530/audit` 的 `reference/CURRENT_BLOCKERS_20261207.json`（2026-12-07 14:40 UTC）和相关原始结果已复核。应直接复用已有 exact sufficient statistics 合并/撤销、同 prior/basis 限制、来源重命名与重复先验反例；也应复用现有本地 circuit、固定 head、真实 retained-panel 和条件统计实现，不能重新写一层同功能账本替代有效模型实验。

该较新记录仍承认：真实跨主机传输/拥塞、独立用户、独立 label/data-purpose owner、真正 held-out 净效用、完整物理成本、whole-host rollback、adoption/一次结算，以及 broad model 能力仍未闭合。旧的固定 0.6B 试验没有通过改进门槛；真实 CLI 429 没有产生可用完整轨迹；这些均不能由本轮精确数学反例补齐。

## 5. 下一步应该执行什么

最有价值的推进顺序是把现有训练/评价实现用于可证伪的真实改进试验，并维持现有真实性边界。

1. 在已经捕获且授权用途完整的数据上，冻结相同编码器、相同训练目标与同一初始 parent，同时运行原生编辑和匹配的 BP；保留 teacher/encoder/fit/验证/传输/失败重试的分项资源。比较完整质量—成本曲线，而不只比较单次 head 求解时间。
2. 在模型发布前冻结独立 prospective panel 与 cluster 规则，随后一次性执行新 student rollout。无法取得真正独立用户或 label purpose 时，明确把样本限定为受控实验，不授予真实人口扩展结论。
3. 将实际结果送入已有 panel bridge 与 conditional ledger。达到统计门槛以后，仍要通过原生 adoption 与已执行支付路径；未达到门槛记录 NoGain 或 unresolved，不通过另起候选名字、重启或换 member ID 重新试到成功。
4. 保持 useful gain/合同费/consensus credit 三条判定分离。若要把某个 workload 计入共识，先针对它证明或明确假设最快合法算法的成本和 adaptive tail，再连接 chain growth、chain quality、common prefix。不能靠加一张元数据表闭合这 13 项义务。

本轮可以完成的是上述反例、源码复核与既有回归重验；不能在没有独立数据和计算环境的条件下创造真实用户、模型改进或公共安全证明。这些真实依赖未满足前，原目标仍然存在未闭合 blocker。

## 6. 外部研究核对

- Ilan Komargodski、Omri Weinstein，ESA 2026：[*Proofs of Useful Work from Arbitrary Matrix Multiplication*](https://drops.dagstuhl.de/storage/00lipics/lipics-vol388-esa2026/html/LIPIcs.ESA.2026.2/LIPIcs.ESA.2026.2.html)，DOI `10.4230/LIPIcs.ESA.2026.2`。提出相对 naive matrix multiplication 的低开销构造，但最优安全性仍是基于相关低秩随机线性系统的猜想。这不是任意神经训练已获无条件困难性证明。
- Fang 等，EuroS&P 2023：[*Proof-of-Learning is Currently More Broken Than You Think*](https://arxiv.org/abs/2208.03567)，DOI `10.1109/EuroSP57164.2023.00052`。对 checkpoint 型 PoL 中“伪造至少同训练一样昂贵”的论断提出实证反例；不能扩大成一切 proof-of-computation 都不可能。
- Suliman 等，USENIX Security 2025：[*Towards a Re-evaluation of Data Forging Attacks in Practice*](https://www.usenix.org/system/files/usenixsecurity25-suliman.pdf)。重新检查若干 forging 攻击的精度与实际输入域条件，指出合理容差下可检测性，提示理论存在性、有效数据上的高效攻击和实际验证器接受必须分别论证。

这些来源支持审慎区分计算正确性、历史成本与实际效用；本文精确反例自身由附带脚本和结果独立支撑。
