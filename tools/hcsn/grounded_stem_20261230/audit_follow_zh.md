# 主线新增六个提交的独立复核

**结论**　新增成果给出有限部分观测控制的后验状态、更新规则和策略误差界。它能帮助设计 HCSN 的反馈和编辑验收。此次增量没有新增训练结果、可运行后验过滤器、基础模型权重、Hepta Neuron 或 Hepta Cell 接口变更、HIA 运行时或同成本 Transformer 对照。没有证据据此更换事件基座或宣称已解决跨来源自编辑。

## 1. 固定范围与可重放计数

审计仓库 `TrillionniumFoundation/hepta-private-ci`，从 [9665106](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/9665106b544c28e3c32345b34993aaf3250e19b0) 到 [fc44989](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/fc44989916a2832869db235845924ad403825b2d)。前序口径取研究分支 [AUDIT_DELTA97_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/d00e4c13b34ac523e8989f199e893b84dafde09f/tools/hcsn/grounded_stem_20261230/AUDIT_DELTA97_ZH.md) 及其核查器，保持扩展名、Git 对象去重与前三个词项计数一致。

GitHub 只读接口显示基点是共同祖先，后续六个单父提交。逐层比较两棵树，仅跳过模式、名称和对象 ID 都相同的条目。两端共取 17 个未截断的树对象，重组 Git 二进制树条目并核对了树 ID。共比较 14 个目录位置。根目录 56 个条目仅 `research` 变化，其下 173 个条目仅 `ndu_portfolio_continuation_20261229` 变化。目标目录原 58 个条目全保留，新增两个目录。逐提交、端点比较和树差分均为新增 31 个路径，零修改和删除。下表的行数含机械生成的 JSON 和补丁。

| 提交前缀 | 新增路径 | 新增物理行 | 所属包 |
|---|---:|---:|---|
| 3996d1b | 6 | 491 | belief_ndu_control_v2 |
| d067ce8 | 6 | 670 | belief_ndu_control_v2 |
| 53342ab | 6 | 560 | belief_ndu_control_v2 |
| 217493b | 3 | 320 | approximate_belief_policy_v1 |
| 0d2d554 | 6 | 626 | approximate_belief_policy_v1 |
| fc44989 | 4 | 959 | approximate_belief_policy_v1 |

31 份对象各不同，共 217,826 字节、3,626 行。逐份核对 Git blob、长度和 SHA-256，解析全部 18 份 JSON 及 6 份 Python AST，另读 6 份 Markdown 与一份补丁。Python 仅涉及源稿冻结、版本澄清、身份核验和编制审阅。未执行上游代码。新包发布清单列出的 30 个对象共 183,090 字节，其余 34,736 字节为清单本身。引用图的 23 项中，15 项指向已发布包内对象，8 项复用旧提交的 5 个不同依赖对象，已核实其原始字节，未重复计入新增。

此前审计所用 56 份 TSV 共 18,387 行。按旧口径从中重建 16,727 个不同正文对象，与本轮 31 个 ID 零交集。按 `.py/.md/.rs/.hia/.hepta` 口径，本轮只新增 6 份 Python 和 6 份 Markdown，共 79,127 字节、1,039 行，累计 **16,739 个不同正文对象**。累计数限于既有索引覆盖的分支和范围，不能解释为模型规模或独立实验数。V1、V2 及其审阅虽然字节各异，彼此存在派生关系。

| 检索对象 | HCSN | theta 或 θ | 独立 PFT 或 parameter field | HIA | RSI | Neuron | Cell |
|---|---:|---:|---:|---:|---:|---:|---:|
| 旧口径新增正文 12 份 | 3 | 0 | 0 | 2 | 0 | 0 | 2 |
| 全部新增文本 31 份 | 3 | 0 | 0 | 5 | 0 | 0 | 2 |

为命中文件数。后四列以左右均非英文字母作边界。零字面命中不能排除思想上的关联。HCSN 的三份命中含同篇旧稿和修订稿。

## 2. 新增数学结果与证据等级

两个目录均位于 `research/ndu_portfolio_continuation_20261229/` 下。引用均以目标提交固定。

1. [belief_ndu_control_v2 主稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/BELIEF_NDU_CONTROL_V2_ZH.md) 第 1–3 节构造有限受控系统。联合核同时给出下个隐藏状态、可见记录和观察。对已见历史形成隐藏状态后验 $b_k$，用预测质量和 Bayes 更新得到新后验。给定时刻、可见记录以及后验即可作最优递归控制，前提是共同合法动作、有限观察、已知核、真实可见时序和固定费用约定。零概率观察不给予平滑后的旧保证。有限时域存在确定反馈，仍可能需要指数规模枚举。
2. [同包修订补丁](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/belief_ndu_control_v2/V1_TO_V2_DEFINITION_DIFF.patch) 可由两版原稿逐字重建。四段改动覆盖状态说明、有限观察、固定概率律和费用下的误差范围、对称传感例。独立复核显示所有展示公式不变。原稿 28 项审阅，增量 6 项，追加接受记录保留在 `reviews/root/ROOT_SOURCE_ACCEPTANCE_V2.json`。
3. [approximate_belief_policy_v1 主稿](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/APPROXIMATE_BELIEF_POLICY_V1_ZH.md) 第 2–4 节将初值、核、费用、终值、在线滤波和规划误差联系到同一有限任务下的策略损失。30 项审阅，追加接受见 `reviews/root/ROOT_SOURCE_ACCEPTANCE_V1.json`。早期冻结的待审标志仍在，后续审阅只接受符号推导。
4. 新增包的 [发布清单](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fc44989916a2832869db235845924ad403825b2d/research/ndu_portfolio_continuation_20261229/approximate_belief_policy_v1/PUBLICATION_MANIFEST_V1.json) 和两份接受记录未报告过滤、求根、模型或媒体调用。审阅项数不代表数值测试、现场交互或独立数据量。

### 可复用的界

沿相同可见历史策略，令 $P_k,Q_k$ 为两模型可见前缀律，$D_k$ 为总变差距离。将每个历史的两侧条件概率先配共同质量再分离边际质量，三角不等式给出

\[
\sum_h P_k(h)\operatorname{TV}(p_h,q_h)\le D_{k+1}+D_k.
\]

因此平均误差无需除以最小观察概率。它没有限制罕见单个历史上的最大条件偏差。若真实模型和近似模型都以概率 $\epsilon$ 产生某罕见标记，且该标记下的隐藏状态分别确定为相反两值，其余完全一致，则联合总变差为 $\epsilon$，该标记处后验总变差为 1。平均量不足以签发逐条授权。

取 $M>0,\rho>\lambda\ge0,\beta\ge0,\beta M\le1$，定义 $C=(1+\rho-\lambda)^{-1}$、$L=M+\beta M^2/2$、$r=C(1+\beta M)$。初始可见信息相同，$m_0=0$。若隐藏初值误差至多 $\delta_0$，各步联合核总变差在所有相关状态和动作上至多 $\eta_i$，则 $m_k=\min(1,\delta_0+\sum_{i<k}\eta_i)$ 对 $k\ge1$ 控制前缀总变差。记 $d_{c,k},d_G$ 为费用和终值统一误差。共同完整策略的模型值误差可取

\[
E=CL\sum_{k=0}^{H-1}r^k(m_{k+1}+m_k)
 +\sum_{k=0}^{H-1}C^{k+1}d_{c,k}+C^H d_G.
\]

若比较模型内规划差为 $\varepsilon_{\rm plan}$，同一真实目标的策略损失至多 $\min(M,2E+\varepsilon_{\rm plan})$。$r<1$ 额外要求 $\beta M<\rho-\lambda$。只有单调条件 $\beta M\le1$ 时，长期界可能退化为整个盒长。重置、同步、观测次数和评分时点要一致，随机成本必须随联合后继建模。

### 本次审计另推的两个直接条件

- **收紧有限前缀界。** 取各误差上界截断至 $[0,1]$。在之前始终匹配时，本步最大耦合的条件匹配率至少 $1-\eta_i$。连乘条件下界给出 $\widetilde m_k=1-(1-\delta_0)\prod_{i<k}(1-\eta_i)$，$k\ge1$，且 $\widetilde m_0=0$。无需各步独立。它不大于原并合界。每层加权总变差也不超过 1，故原式中的两项和还可替换为 $\min(1,\widetilde m_{k+1}+\widetilde m_k)$。仅当全部统一前提成立时可用。
- **编辑接受余量。** 设两份完整策略均在同一真实任务上评估。若各自近似值与真实值之差分别受 $E_{\rm new},E_{\rm old}$ 控制，则真实改进至少为估计改进减去这两项之和。若估计本身还有数值或抽样误差，也要一并扣除。此结论来自两次三角不等式，只能在共同有效事件内用于自适应挑选。它控制标量目标，不能覆盖未建模的禁行动作，硬授权必须独立校验。

## 3. 对 HCSN 干细胞实验的实际影响

- **跨轮判断。** 还原语义不只靠末句。第二批草稿中 32 对末两句相同而要求不同绑定，限定观测时无法零错提出。后验应表示仍可能的对象、日期、人数等联合候选。可见状态单独记录最新修改、当前服务、撤销与授权范围。按收到的事件更新，旧草稿失效时不复用授权。仅系统文字在这批题中也可逐行区分，查表上限不能代替独立语义测试。
- **多模态。** 同一来源转写出的音频、文字、图像和多语言改写应共用采样身份。主稿第 4 节的复制传感例给出真实后验 $3/4$ 与错乘似然后的 $81/82$。改变揭示时点本身会改变递归风险偏好。由此不能把更早传入答案或增加额外备份造成的收益归给解码器。
- **HIA、θ 和参数场。** 可在 HIA 中表示有版本的联合状态、预测质量、合法动作与费用，保留 θ 演化和自编辑参数的版本边界。现有流导数或参数场连续性不能证明状态是后验，也不能直接提供统一的核总变差上界。模型或过滤器变更后需重新绑定同一完整价值函数的条件一、二阶矩。执行器可见历史和统计校准所用过滤族要分开声明。
- **验收。** 建议另行预先冻结小型联合核、可用动作、同一时钟、代价、稀有及零支持分支，将可见全历史枚举、后验递推、冻结初值和重复证据误乘作对照。对七槽错放、越权、正确提出和拒答保留独立计数。若新模型不具备可信的逐历史后验误差、预测核误差、完整反馈规划差和真实成本，仍应标记未知。本次没有跑该实验。

## 4. 核验办法

`audit_follow.json` 保存六个提交、两端树边界、每一新增路径的 Git 对象与 SHA-256、前序索引标识、依赖及词项计数，不含原文。`audit_follow.py` 为标准库脚本，默认只核内部一致性。可在具备相应历史的本地仓库加 `--repo`，或用以 Git blob ID 命名的 31+5 份原始对象加 `--objects` 校验字节。`--prior` 指向前序研究目录，独立校验 56 份索引并重算交集。

```bash
sha256sum -c audit_follow.sha256
python3 -ISB audit_follow.py
python3 -ISB audit_follow.py --repo "$REPO" --prior "$PRIOR_AUDIT_DIR"
```

此次用 GitHub 插件读取树、提交与字节并在内存核对。脚本的字节核验已在这批对象上运行，树比较逻辑已用插件返回的树及提交元数据回放。未在本地完整 Git 克隆执行 `--repo`，亦未保存前序 TSV 原件或运行针对磁盘文件的 `--prior`。累计数由固定提交的 56 份 TSV 在内存读取并复算。
