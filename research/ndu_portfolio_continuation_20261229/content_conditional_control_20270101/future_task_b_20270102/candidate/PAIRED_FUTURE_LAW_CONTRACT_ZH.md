# Task B：同 capture 配对未来条件律与有限目录选择合同

## 1. 本次新增及信息时钟

本稿对应新 `shared_future_portfolio_v1` 的六个纯标准库模块。它把原条件 selector 的「图像损失用 cell 均值替代」改成真正的联合原子：每个训练 capture 同时保留 learned / persistence 两种模式的 image future4 和 video future4–7，共十个原始 binary64 loss words。图像目标为未来 frame4，不能沿用已观察 frame3 的旧 score，也不能把 persistence future loss 设为零。

合法顺序固定为：绑定 past0–3 与原模型参数 → 真实 owner 完成所选全部输出及费用提交 → 独立 scorer 才读取同 capture future4–7 → 保存 score 与执行证据。训练 bank 是事先封存的训练资料；控制时只按 query 中已知 past 的整数特征选择支持，并排除整个 query capture。代码不读取当前 query 的 raw future。它没有实现 generated-prefix 后验更新；输出内容反馈与重新求解是另外的任务。

`pair_full_scores` 只接受已评分的 `learned_learned_video4`、`persistence_persistence_video4` 两份完整结果，每份 52,288 输出字节。逐项核 capture / window / past / model / plan / future / output 关联及新 score identity，再原样保留 loss words。它不生成输出、不读取 future，也不能单凭一串 SHA 认证真实 owner。外层 collector 必须验证真实提交回执及先后顺序，不能自行编造 execution binding。

## 2. 联合经验律

固定原 21 个 train captures、原顺序、window_start=0。定义原四 cell 特征
\[
c(x)=2\,1\{\mathrm{last\_sum}\ge393216\}
       +1\{\mathrm{temporal\_abs\_sum}\ge73728\}.
\]
两种和都仅依赖 past0–3 uint8 bytes。对 query capture \(r_*\)，支持是
\[
S(x,r_*)=\{r\in\mathrm{Train}:c(x_r)=c(x),\ r\ne r_*\}.
\]
支持为空时显式 `UnsupportedCondition`；不得退回包含自身、邻 cell、validation/test 或均值默认值。若 query 属于原 train，既有 row 的 past SHA 与整数特征还必须逐项一致，防止错关联。查询不在 train 时，整数特征来源的真实性仍由外层 paid prepare 验证。

每个支持 capture 权重为 \(1/n\)，保留
\[
(I_r^L,V_{r,0:3}^L,I_r^P,V_{r,0:3}^P)\in[0,1]^{10}.
\]
这里 \(L,P\) 分别是 learned 和 persistence。给定 image 模式 \(m_I\)、video 模式 \(m_V\) 与 prefix 长度 \(k\)，
\[
Z_r=-\frac12 I_r^{m_I}
-\frac18\left(\sum_{j<k}V_{r,j}^{m_V}+4-k\right).
\]
image absent 时 \(I_r=1\)；video absent 当且仅当 \(k=0\)，其余模式要求 \(1\le k\le4\)。因此 \(-1\le Z_r\le0\)。整数终值为
\[
z_r=\lfloor 10^{10}Z_r\rfloor,\qquad
0\le Z_r-z_r/10^{10}<10^{-10}.
\]
同一 capture 内的 image 与所有 video losses 始终共用一行。不能把两个边际独立抽样，也不能把 image 均值当成每个场景中的 image 损失。

例如等概率两行中，image loss 为 \((0,1)\)，四个 video loss 各为 \((1,0)\)：真实总效用恒为 \(-1/2\)，方差为零；把 image 替换为均值会得到 \((-3/4,-1/4)\)，方差变成 \(1/16\)。若 image 与 video 同向为 \((0,1)\)，真实总方差为 \(1/4\)，同一均值替代则错误降到 \(1/16\)。这是代数反例，不是本项目数据的观测结果。

两个完整模式记录可以拼成 hybrid / prefix law 的前提是：模态的生成状态、参数、随机状态和 prefix 输出不依赖另一模态所选模式或后续截断。当前目录按独立 member 路径设计，collector / 实际接线仍必须绑定这个源契约；若存在跨模态共享更新、随机顺序效应或依赖未来 prefix 的解码，必须另采对应联合动作，不能从这十列自动推出其 law。

## 3. 原 NDU 与原费用保持

新 graph 使用原六个 PROFILE binary64 words，\(\delta=1\)。该 native 的实数解释是
\[
H(u)=(1+\mathrm{exactF64}(\rho))u+
       \mathrm{exactF64}(\lambda)\log\cosh u.
\]
不能把这个系数替换成 speech 研究中的 literal \(\mathrm{F64}(1.02)\)。聚合仍为
\[
\Phi(Y)=E[Y]-\beta(\sqrt{1+\operatorname{Var}Y}-1).
\]
每条计划有八个原时槽。最后一槽对同 capture 终值律应用 \(\Phi\)，其他七槽是单后继确定递推；每槽随后扣除该物理计划的实际 fee，再求同一个 \(H^{-1}\)。不把中途已经可见的模型输出自动当成外生 future 观测。

原 \([-4,0]\) 单调盒条件在固定参数下成立：\(\beta4<1\)，且 \(4(\rho-\lambda)>1/32\)。后者与 \(\log\cosh4\le4\) 给出原费上帽下的不变域；前者使 \(\Phi\) 在盒内逐坐标单调。单步对终值 sup 范数的放大不超过 1，因此旧 `select_values` 的额外 \(10^{-10}\) 终值量化 regret 项仍适用。一般均值—方差泛函不能脱离该合法域声称 Bellman 单调。

新图只复用原 `FrozenGroup` 数据载体与严格 `parse_group`，不复用原 runner / BINARY_PIN。原 parser 对 carrier 做精确类型检查，新 graph 因而直接返回该类型；第四 BIND 重新绑定新 source、query、law、score、完整可行目录、批序和每批计划。27 个计划按原顺序每批最多五条，共至多六批，图宽最多 105 个终值原子，不改变原 128 上限。

## 4. 三段 selector 与失败成本

接口为 `prepare(query) -> groups`、`accept_group(index, raw, execution_receipt)`、`finish()`。任何失败使整次选择 POISONED，禁止跳过失败组、重排、重试或仅比较成功子集。外部 native 失败须调用 `fail_group` 保存失败回执身份；未知失败 work 保持未知，不写零。成功解析后严格交叉绑定 source/query/group/input/output/binary/build/qualification/task profile/work/回执，再交原区间 regret 合并函数。

已有「最多三调用」native qualification 不是 Task B 六批执行预算。后者需要新的任务执行 profile，外层同时实施进程/资源/总时间边界与原件保留。本模块只核元数据相等，不认证真实进程、源文件 currentness 或 owner。返回 `DENY_ALL`，且当前 `owner_commit_eligible=false`；真实 paid adapter 后续根据 owner 状态和已核执行证据另行准入。

费用保持原 `PRICE_SPEC`：成功 numeric work 按原单位价加到共同 setup，并保留固定 1,300,000 ticks（原 reservation/coordinator 组合）。图构造、配对校验、解析、bank IO 与 host 时间仍须真实记录；不能把 ROOT work 等同于 CPU 指令或完整物理成本。原共同 outer \(H^{-1}\) 未实际求解，所以 `full_setup_ndu_value=None`，只提供收费后的 argument 区间；其单调性允许共同费用下保留 generation 排序，不等于已得到完整 outer 数值。

## 5. 数据与实现资格的边界

`bank_sha256` 是规范 JSON 的摘要，raw 文件 SHA/bytes 是外层另一个绑定，二者不得混称。public `report()` 不含逐 capture loss；`private_witness()` 明确含私有原子，只可随原子提交的来源链保留。witness 子集不能重新认证完整训练 bank，单一经验原子也不能证明真实未来没有不确定性。

这是固定有限经验 law、27 个声明物理计划的条件性求解契约。它没有证明真实全 past 条件分布已被四 cell 校准，也没有证明 persistence 或 learned 获胜、图像/视频模型能力提升、全模态质量或全局未知环境最优。现有开发集此前已被访问，不称为新的未见验证。

截至本稿，六个新模块仅完成 AST 检查：0 次候选导入，0 新评分、0 Tensor/model、0 native/逆根、0 owner。后续纯合成资格覆盖配对/坏数/空支持/自排除/27 计划图分组和失败状态；真实 21 capture bank 与 native/owner 资格分别完成并保留独立原件后，才可扩展执行结论。
