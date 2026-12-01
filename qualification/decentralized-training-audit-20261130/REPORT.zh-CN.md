# 去中心化 Hepta Cell 训练、Neural Circuit、HIA 与 useful work：源码和实验证据审计

**最新增量检查点：2026-11-30T21:01:38-05:00。见文末增量章节及[CHECKPOINT_20261201T0201Z.json](CHECKPOINT_20261201T0201Z.json)；以下原主体及旧检查点作为历史证据保留。**

审计检查点：2026-11-30 18:55 America/New_York（23:55 UTC）。这是持续实现中的检查点，不是“全部 blocker 已关闭”的结项声明。后续提交和 CI 必须以自己的源版本与原始结果补证；本文件中的固定提交、运行编号和数据不会因 PR 后续更新而自动改变。

## 1. 结论与目标边界

可以建设一种让用户授权的外部 Agent 可观察轨迹进入本地 Hepta Cell、进行有界在线更新、通过真实任务反馈筛选并在多节点之间交换候选的系统。现有代码和本轮补丁已经提供原生小型 Cell、确定性权重编码与冷载入、授权源检查、训练与保留约束、轨迹账本、一些因果干预试验和受控计费通路。它们支持继续实现可验证的试点。

现有证据还不支持“用户越多就自动得到统一的、更强的 foundation model”。节点数、训练次数、消息边数、可执行算子数都不是泛化能力的替代指标。关键缺口是：真实来源与训练对象的权限闭环、跨任务持续学习的遗忘控制、能够学习的非线性路由和拓扑、全成本与独立未来效用、抗复制与共同控制、原生结算验证，以及脱离在线外部教师后仍然成立的综合能力。更大的网络可能增加数据覆盖，也可能增加重复样本、错误模仿、通信成本、投毒和奖励串谋；净收益必须实测。

对“用权重编辑代替 BP”的结论分三层。固定特征上的线性或小型结构化算子，确实可以用闭式求解、增量统计或受约束参数程序取代这一层的 BP。已知机制、局部技能或可表达的小型变换，也可能用权重程序快速安装。对未知通用能力、可学习表示和大规模基础模型，尚无本仓库端到端证据证明可以全面替代 BP，并在同等任务、保留约束与完整成本下取得训练时间优势。

HIA 对有界算子编译、固定语义、执行边界和成本归集有用。本轮已完成实际 Rust Cell 与 HIA 机器码的逐结果一致性验证；它还不是学习算法、自动组织形成的证据或训练加速的证明。

## 2. 全量清单、语义审查与执行范围

完整路径清单固定在两个主干提交上，并保存每个 Git blob 的路径、对象 SHA-1、mode 和 bytes。Chain 的 evidence 目录体积很大，因此按固定子树完整取回，逐片确认未截断，按路径合并去重。清单文件见 manifests；机器可读范围见 SOURCE_COVERAGE.json。

| 固定对象 | 提交 | 跟踪 blob 文件 | blob 字节 | 范围说明 |
| --- | --- | ---: | ---: | --- |
| Hepta 主干 | b738c187016371a60165fdf82ca2a57112f5082a | 11,162 | 118,324,190 | 12,602 个 tree entries；无 gitlink |
| Chain 主干 | 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88 | 41,834 | 3,999,565,648 | 46,371 个 tree entries；无 gitlink |
| Hepta 训练研究候选 | 3d33174a7d2d50c80b666f86000c10c3aec736f3 | 11,220 | 120,147,320 | 比固定 Hepta 主干新增 58、修改 4、删除 0 个 blob |

Hepta 主干中 codex-rs 为 9,993 个文件，docs 242，scripts 187，qualification 151。225 个 Cargo.toml 是全树数量，含夹具和历史材料，不能直接称为 workspace package 数。Chain 主干 evidence 为 36,222 个文件、3,804,721,963 字节；非 evidence 为 5,612 个文件。formal 为 2,576，trillionnium 为 1,700，scripts 为 557。历史证据文件很多，不能将文件总量当作独立验证数量。

**清单覆盖是完整的路径与对象身份覆盖，不等于对每一行源码、每个依赖、所有硬件和所有攻击面都完成了独立安全审计。** 本轮语义审查集中在与目标直接相关的授权源、Memory Replay、学习账本、Cell/Encoder owner、Q24 codec、拟合和保留、Cell 间消息、HIA、完整进程成本、admission 与 settlement。执行结论严格绑定下文列出的实际源版本；未合并 PR 不能记为主干已有能力。

Chain 主干的 config/pon/module-maturity-v1.json 将 M00–M17 全部标为存在文档、原生成分和可执行契约，同时全部 native_product_integrated=false、independent_accepted=false，production_activation=false。其责任语义也说明：对象身份不等于新执行、传递闭包证明、产品集成或独立验收。这是仓库自身成熟度声明，不能当作额外的独立安全证明。[C1][C2]

## 3. 从授权轨迹到 Cell 的实际运行边界

### 3.1 应当采集什么

训练入口应消费用户确实有权提供的可观察信息：任务输入、可见回复、工具调用与返回、用户明确反馈、运行结果和时间。外部服务没有暴露的内部思维过程、隐藏状态和权重，不会因“模仿轨迹”自动变得可获得。轨迹的可见性、来源真实性、使用授权和训练价值是四个分别需要验证的属性。

同一用户授权一次源读取，不代表授权任意 workspace、任意 Cell、任意参数范围、永久传播或结算。一个可实施的源记录至少应绑定 source owner、revision/content digest、consumer、workspace、用途、参数范围、有效期/撤销与证据 run。重用数据时必须重新检查有效性；缓存内容不能绕过撤销。

### 3.2 已落地的原生结构

主干已经有基础 CellHead 和 SharedEncoder，并非只有占位名称。本轮候选补充了更完整的 Cell 生命周期、编码、冷载入、拟合、保留门与 update owner。共享编码器可以避免每个 Cell 重做同一特征提取；但不同外部模型的隐空间坐标并不因此天然对齐，跨模型交互仍需显式的公共消息 schema、编码器身份和训练目标。

原生 update owner 候选将来源、训练计划、父 artifact、generation、frontier 和 credits 绑定到一次拟合。动作/价值参数的掩码有界，uncertainty 参数保持冻结；实际父模型输出参与保留约束；失败和重试有独立语义，不能重放失败尝试获得采用权限。这里提供的是一个可审查的局部更新事务，不能把返回的候选 artifact 当成已经采用或已经产生奖励。[H1][H2]

### 3.3 Dense source 接入正在补齐的内容

#7715 把真实 CognitiveStore Memory Replay grant 与真实签名学习账本连接起来，按 episode、run、source support、objective、动作集和单位，核对每一条决策和终局结果。Recall 不可代替 Replay。动作投影为 one-hot；终局 FixedQ32 按现有单位规则、round-to-nearest-even 转为 Q24；转换结果有独立 receipt digest。规范 JSON 的字节、行数、特征数、动作数和拆分有显式上限。[H3]

本轮审查发现并修复了两个实际问题。第一版在 source_record_ids 的 4,096 上界之前先调用了 ledger revalidation，可能在拒绝前遍历/编码最多一百万个 record id；上界已前移。第一版从借用的 LedgerRecord 中移动 event，实际 CI 报 E0507，零个测试执行；修复采用借用匹配或显式复制必要数据。不能把编译失败写成测试通过。

还发现公开可构造的 DatasetSnapshotReceiptV3 仅做自洽 hash 和 active-record 检查，不能证明其中 frontier、水位、cut 和覆盖是由实际 owner 导出。修正后的首次 freeze 使用真实 ledger snapshot 重算 receipt；之后在冻结身份下重新检查 active 状态。这个修正仍有两个边界：完整历史 snapshot 的成本不被 4,096 个源记录上界自动限制；它也不是外部 receipt issuer/evaluator 的签名重新认证。

Q24 输入特征目前明确标记 AuthorizedSourceAssertion：原始账本并没有保存外部 Agent 输入特征的可认证原始字节。Memory digest 可以绑定这一份输入文档，但不能凭空证明它就是教师执行时看到的输入。将 run_snapshot 或元数据换个名字不会补齐这个证明。原始 capture 的签名、工具结果绑定、输入变换身份与撤销传播仍然开放。

下一层接入在本检查点仍在实现：由 dense family 与实际 cell_id 派生参数范围，把冻结源送入真实 SharedEncoderOwner、CellStateOwner、update owner 和 native fitter，再经过规范冷载入，在训练、载入、advisory predict 时重新检查权限。输出保持 typed CellHeadOutput；预测、采用、最终效用和支付必须分别授权。本检查点已发布训练会话 #7719（a0e1f4d7ab1837b8793ba42acc9871baad877bac）和独立 cold-load/advisory 消费阶段 #7723，组合 native 路径仍待执行，不能称为已部署 daemon route 或 adoption。[H13][H14]

源投影本身已经取得新证据：59cce2cf 的运行 46538558200 / job 142271815739，在原 workspace 实际执行 2/2、0 skip，随后 scoped fix、显式 base 格式化和 diff check 成功。compile+test 墙钟 433.514 秒，两个方法分别约 0.220/0.975 秒。该结果只覆盖 source projection，不转借给新训练/预测方法。

## 4. 已执行的持续学习试验：保留门揭示的实际失败

#7704 的有界目标可理解为“新样本误差 + 参数偏离惩罚 + 父输出锚点误差”。对固定特征矩阵 X、锚点 Z、父权重 W0 和父输出 P，其浮点理想形式是：
    
    min_W ||XW - Y||² + λ||W - W0||² + μ||ZW - P||²
    (XᵀX + λI + μZᵀZ)W = XᵀY + λW0 + μZᵀP

实际实现还有 Q24 编码、舍入、有界求解、冷载入和运行时 owner 检查，因此数学式不能替代 codec 和真实执行验证。training+anchors 合计最多 256 行、最多 64 features；不能把该小型求解成本外推为亿级参数模型训练成本。[H2]

### 4.1 精确源版本与运行记录

#7707 第一次实际运行 46531793726 固定 4f353d9d：239/239 原生测试通过，3 个 release examples 编译成功，V1/V2 全部执行；最后只因格式检查失败，整体保留为 failed/incomplete。原始 ZIP 为 602,017 字节，SHA-256 f7e3b4c315494d1b601f3be1421254055df4550f9430198d9f8ffc82d5bc6c39，317 个 manifest entries 全部校验。[H4]

修正真实 clippy/fmt 输出后的精确提交 3d33174a7d2d50c80b666f86000c10c3aec736f3，在运行 46534932207 / job 142258238250 完整成功：239/239、0 skip，3 个 examples 编译，V1/V2 执行，格式检查及源码无改动检查均通过。原生测试 wrapper 含编译墙钟 21.059764238 秒、CPU 23.749421 秒，测试主体 3.412 秒。本目录保存其完整 ZIP：601,200 字节，SHA-256 b3a48c084ab9bd2e196d20141fddd9328c7d7bb826664edd8636344baab08d58；320 个文件成员、319 个 manifest entries 全部独立读回校验。**执行通过不等于学习候选通过。**[H5]

### 4.2 V1：父输出锚点不能同时解决当前任务的新增能力与遗忘

输入为固定公开 digits 数据，seed=20261130，按每个类别中的行索引 hash 排序拆分。父训练 125 行、新训练 160 行、旧类无标签锚点 60 行、新类 development 60 行、旧类 development 100 行、历史 all final 250 行、历史 old final 150 行。锚点目标来自实际父模型输出，训练子进程没有旧锚点标签。

预先固定采用门为：旧 development 中父模型原先答对的样本零回退，且新 development 至少 48/60。七个 μ 全部未通过：

| μ | 新类正确 /60 | 旧类正确 /100 | 旧类回退数 | 历史 all /250 | 历史 old /150 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 51 | 88 | 9 | 219 | 139 |
| 0.25 | 47 | 91 | 7 | 222 | 140 |
| 1 | 46 | 95 | 3 | 221 | 143 |
| 4 | 41 | 96 | 2 | 207 | 145 |
| 16 | 28 | 95 | 2 | 181 | 145 |
| 64 | 16 | 96 | 0 | 149 | 144 |
| 256 | 3 | 96 | 0 | 126 | 144 |

没有选择候选、没有 adoption、没有 reward。增大保留惩罚让行为靠近父模型，但同时压低新类能力；这不是通过增加一个 receipt 就能消除的问题。[H4][H5]

### 4.3 V2：精确保留旧动作权重，仍然可能破坏旧预测

第二组权重程序保持旧动作 0–4 的行、value 和 uncertainty 原封不动，只引入子模型的新动作 5–9，扫过 4 个比例与 4 个偏移，总计 16 个候选。Q24 整数舍入和规范冷载入实际执行。采用门仍是零旧回退与至少 48/60 新类正确，16 个全部失败。

一个代表点新类 54/60，但旧类 12 个回退；另一个零旧回退的点只有 27/60。原因是完整分类使用十个动作的共同 argmax：即便旧动作的分数没有变，新动作分数仍能越过它们。参数保留、旧行输出保留和最终行为保留是不同约束。后续应该研究输入条件路由、可信保留集合、选择性更新和表达能力，而不能宣布“冻结旧权重已经解决遗忘”。[H5]

### 4.4 数据独立性修正

原 sklearn 1,797 行与 UCI 官方 test 文件像素和标签完全相同。我们另外取得官方 train 的 3,823 行，检查跨集合无像素重复、集合内无重复/冲突标签，并保留下载身份；官方说明 train/test 分别来自 30/13 个 writer，但文件没有逐行 writer ID，不能声称完成逐 writer 个体审计。[H6][P6]

V1 的“final”在本轮只是历史结果重放：与更早仓库试验的 final 有 116/250 和 93/150 的交集，不能称为新独立终评。新 UCI 3,823 行终评因候选没有通过 development 门，保持未评分。HIA ABI 验证只能使用已用过的训练输入；不得借其检查结果暗中挑选终评候选。

## 5. 如何使 Cell 之间成为高效 Neural Circuit

### 5.1 消息契约与执行图

Cell 间接口应描述数据语义，而不只是一个 float 数组：编码器/词表或 feature family 身份、维度、数值域和单位、generation、mask、时间/frontier、来源与权限、可否缓存、精度界限和成本上限。边应该说明消息承载的是证据、状态、特征还是动作分数。否则两个维度相同的向量也可能完全不兼容。

执行图可以先采用有界 DAG 或有明确时间步的循环图。共享编码、局部批处理、消息压缩、稀疏路由、同机融合和可重用 sufficient statistics 有机会减少重复成本；跨节点边需要把序列化、传输、等待、复制和验证算进去。高频、低延迟的小算子并不天然适合跨广域网逐层 RPC。最先可实现的组织是：同一设备内紧密耦合的 circuit，跨设备交换更稀疏的候选、统计或经过权限筛选的消息。

### 5.2 拓扑必须由收益证据筛选

候选边的存在可由相关性提出，但信用需要有因果干预：同一输入下 intact、cut、错误匹配、打乱、父单独和成本匹配的 flat baseline。候选的选择必须先冻结 development 和独立终评，记录所有尝试；只保留成功边会高估搜索收益。拓扑搜索本身的算力和教师成本也属于训练成本。

现有 native_cell_message 例子确实走原生消息路径，并完成 64/64 因果干预与 64/64 可精确 fold 的控制。intact MSE 约 1.18615e-9，cut 约 0.17528，mismatch 约 0.20626；但具有相同 SparsePair 非线性特征的 flat baseline 约 9.319e-11，反而更好。因此它证明这条消息携带了任务相关信息，不证明分布式 circuit 比平坦模型更优，也不证明 topology 是学习出来的。[H7]

HCSN 固定缓存特征实验在 192 train /64 dev 上，将 concat[A,B,1] 换成固定 sum/product[A+B,A*B,1] 后，XOR 从 32/64 提升到 55/64，AND 63→64，OR 56→56；条件数和残差检查不支持“仅数值精度修复”的解释。但这仍是人为给定的非线性组合、已缓存特征上的诊断，未执行父模型 forward，未产生学习拓扑，也没有独立 final 或 BP 全成本对照。[H8]

连续仿射 Cell 的复合仍是仿射变换，因此仅增加这样的层数不能产生新的非线性表达能力。可以使用稀疏门、乘积特征、状态、条件选择和非线性编码器，但每一种都带来新的学习与验证问题。能够运行许多 Cell 与能自动形成有效组织之间，还差路由目标、干预证据、稳定性与任务收益。

### 5.3 组织的可操作定义

可先定义三个可测层级：单 Cell 专项能力；多 Cell 在固定输入契约下的净收益；跨用户的技能复用与动态组合。组织形成的证据应包括在未手工指定最优边时发现有效连接、在不同用户/任务上复用、对边切断敏感、在延迟和全成本预算下优于竞争方案、对错误节点和撤销能够局部降级。仅显示网络图或统计 edge 数不能满足这些条件。

形成新的 foundation model 还需证明模型的内部参数和可执行结构承担了能力：在不调用原外部教师的条件下，于新的任务/分布上优于各单教师或合理组合基线；形成可复用的表示，并有可扩展训练/服务规律。调用多个现有大模型的 router 可以有用，但不能自动把教师能力记到自有模型参数中。

## 6. HIA：已证实用途与未证实加速

#7711 固定 HeptaHIA 后端 f33d8da316de8fdf27b504371f1a5310997ff548，生成有界 Q24 Cell 算子并真正 emit、link 和运行机器码。初轮数学参照的 51 个标量值、7 个 SIGABRT 负例和 11 个编译/layout/binding 拒绝检查通过。审查还发现 HIA 接受 generation=0 而 Rust Generation::new 拒绝；单独修正并执行 8/8 generation-domain 控制。不能把修正后的域检查冒充重新执行了初轮 native 调用。[H9]

#7714 进一步真实执行原 Rust crate、canonical codec、冷载入和 evaluate，再对照新编译 HIA。首轮 46536199963 实际语义通过，但新增调用器格式不符导致工作流失败。纯格式修正提交 115d42f85b4a8f9d5ad4312446ebf2c6fe18e2dd 的第二轮 46537566144 完整成功：原 Rust 244/244、0 skip；51 个精确标量、255 次预热调用、7 个陷阱输入、4 个 binding 与 4 个 codec 拒绝全部通过；格式检查没有改变源文件。两轮完整 ZIP、原 ELF、日志和原 manifest 已在独立结果 PR #7722 固化（24b2c4df3060b67b49a19a28941a29a1439bd37c），第二轮 90 个文件成员/89 个 manifest entries、首轮 91/90 均校验；结果 PR 的 archive 检查只是只读完整性检查。[H15] 第二轮语义流程含构建约 30.355 秒，包含 crate 检查和格式约 44.944 秒；这些是执行耗时，不是对 BP 的加速比。[H10]

这验证的是具体后端、具体 ABI、具体小型 Cell 和数值域。现用算例的少量参数没有覆盖 64 维标量调用的 stack ABI；源级容量估算不能代替实际运行。后续已安排用本轮真实训练出的 64 维 parent/child artifact，检查宽参数 ABI、buffer/batch 契约是否真实支持、同一 Rust 参照、复制/hash/cold/warm/编译全部成本。未执行前保持开放。

HIA 可以使图编译、内核融合、定点语义、模块验证和可计费边界更清晰。它不能为未经认证的训练输入提供来源真实性，不能自动验证某个权重程序有长期效用，也不能因为运行机器码就免除搜索成本。若 circuit 是 GPU 密集矩阵运算，应与成熟 GPU kernel 路径按同一精度/批量实测；不能由 CPU 小算子结果推出全模型收益。

## 7. 权重编辑、闭式拟合与 BP 的真实关系

### 7.1 本轮 WeightCode 复现的含义

#7700 固定作者代码 297c24db4b63c09a78d3552ac5f90865eaf95c9a 和模型 revision 4c27541829737b8a4c438634d12792043409706d，用 NumPy CPU 真正应用作者发布的权重程序。803,975 个参数中修改 257 个，子模型身份与作者结果一致；新集从 0/2,568 到 2,563/2,568，旧集保持 996/1,000，零 fixed/零 broken。embedding-only 为 0，head-only 为 683/2,568，同支持集的打乱编辑为 0；这些负例支持该结构化编辑本身的作用。[H11]

但这次没有让 LLM 从头发现程序；它是对已发布程序的安装与评估。重放墙钟约 74.7864 秒，下载分别约 53.9367/17.1504 秒，消融约 59.667 秒；editor 内约 50.7174 秒还包含 forward。不同阶段有自己的测量范围，不能简单相加出一个未定义的总量，也不能拿单次参数写入时间与完整 BP 训练比较。

WeightCode 论文展示了冻结 LLM 生成参数程序的可能性；OpenWSP 更广泛的任务报告也显示能力并非普遍成功，尤其涉及技能时有明显限制。它们为候选生成策略提供研究依据，并没有保证在所有网络、任务和数据规模上代替训练。[P1][P2]

### 7.2 不是所有“权重编辑”都免 BP

AlphaEdit 的零空间投影思想有助于减少特定编辑对保留知识的干扰，但其作者实现 compute_z.py 仍创建 requires_grad 的 delta、使用 Adam、loss.backward 和 opt.step。把“最终直接修改权重”推成“整个过程没有梯度”会遗漏目标向量优化成本。[P3]

多教师蒸馏可以让一个学生从多个模型获得信号，但常见现代实现仍通过 rollout、teacher log probabilities、优势/损失和梯度更新训练学生；NVIDIA MOPD 文档也把教师计算作为实际流程的一部分。选择教师、识别冲突、验证输出、保护旧任务和计算教师成本都仍然必要。[P4][P5]

### 7.3 适合 Hepta 的混合学习结构

建议让 Cell family 显式声明学习方法和数值契约：固定特征上的 ridge/RLS；稀疏或低秩参数编辑；有界程序搜索；需要时的小型梯度适配；以及单独维护的编码器学习。异构方法都可以输出同一可冷载入候选和证据契约，但采用门不因“无 BP”而降低。

对 ridge family，充分统计量便于分片和增量合并。Chain #1049 补充 raw X/Y 到 Gram、RHS、yTy 的关系检查，能拒绝只修改 RHS 后再解正规方程的伪造；这缩小“求解自洽但输入不真实”的漏洞。它仍只证明所提交的行与统计量相容。成对置换 X/Y 行会保留统计量，所以这种证明不证明行身份、时间顺序或原始用户轨迹真实性。[C3]

真正的加速比较至少要固定任务、输入信息、模型容量、保留门和质量门，并计入：教师 API/GPU、数据捕获与编码、候选搜索、父模型和 anchors forward、求解或梯度更新、全部失败尝试、冷载入、验证、通信和完整后代进程。墙钟、CPU/GPU 时间、峰值内存、能耗和质量分别报告，不能用一个 kernel 的速度代替训练闭环的成本。

## 8. Proof of useful work 与结算：数学正确之外的缺口

可以把证明拆成四个不同命题：某个执行确实发生；它对提交输入计算正确；其候选给独立用户产生未来净收益；该贡献符合当前网络的奖励与抗攻击规则。前两项不会逻辑推出后两项。签名也只能在密钥和权限可信的条件下绑定陈述，不能把“效果好”自动变成事实。

#1049 的 raw statistics reader 使用严格 JSON、有限 binary64、normal-or-zero 数域、重复 key/nonfinite/bool/subnormal/overflow 拒绝，以及包含运算误差的外包界。固定源重放的 192×41→3 材料有 7,252 个关系条目；7 组原始材料控制得到预期结果，包含正常方程仍通过但 raw relation 拒绝的伪造。当前 d193a080 的 paired 与 current-source 工作流实际成功；部分 required-baseline/平台工作仍单独开放。不能把不同 workflow 之间的绿色状态转借。[C3]

完整成本方面，旧的 wait4 路径不能覆盖 detached 或未由直接父进程回收的后代 CPU。已有 owned collector 需要真正进入 funded admission/execution，而不只是输出 operator-only 报告。本轮正在把新 admission 和 COST v4 同 policy/source/ELF/command、墙钟与清理预算在 reservation 前绑定，并记录真实 venv 调用路径、pyvenv.cfg 与实际 ELF 身份。secondary exec 只有执行前后重验而非 held-FD 时，必须公开这个 TOCTOU 边界。

三台操作主机的 unshare -Urn 实际返回 uid_map Operation not permitted；此失败保留原始收据，不使用去隔离、假 launcher 或放宽权限来制造成功。已有 110 项测试和新增的 venv/refusal 控制只能支持其实际范围；新的 funded 成功路径仍需能执行原有隔离契约的 CI 证明。候选已在 Chain #1050 发布；初次 2ce2de1d 的 paired workflow 因 job-level runner.temp 表达式无效而在零 jobs 时失败，实际负载尚未执行，正在修正到 step 环境传递。不能把另一条 archived-consumer lane 的成功代替新 funded 正例。[C4]

需要精确区分已有接线和未完成验证。现有 native_task_operation_v2 的 circuit_evaluation.rs 已实际调用 Python execute，读取 COST.cpu_ns 和 COST 文件 hash 进入 record_costs，随后经过 store.complete/settlement。缺口不是“完全没有通路”，而是新 COST v4/owned proof 的原生独立重验与新的实际 paid 测试尚未 qualified；受控 Python 子进程成功仍是 Rust 的一部分信任边界。把 JSON 可读直接宣称原生支付验收是不成立的。

独立效用还需未来任务、父/候选成对运行、真实 adoption/FinalUse、共同控制排除、失败尝试计入、重复贡献归并及 challenge/撤销。重复教师答案或相同模型副本不能无限获得新贡献信用。开放网络还需要最快攻击者成本、Sybil/多数策略、评估者共谋、延迟与数据可用性、历史增长、崩溃恢复和物理断电等证据；受控本地测试不是这些问题的替代品。[C1][C2]

## 9. Blocker 状态与闭合标准

BLOCKERS.json 保存机器可读条目。closed-component 表示限定成分已有证据，不表示端到端目标完成；implemented-awaiting-execution、in-progress 和 open 必须保留区别。

| 编号 | 检查点状态 | 真实剩余闭合条件 |
| --- | --- | --- |
| B01 授权轨迹与原始输入 | open | 在实际 Agent 输入/工具边界认证源字节与变换；错误 owner、consumer、scope、revision、撤销和伪造输入都拒绝；不能只验证自述 |
| B02 原生 dense 训练接入 | in-progress | 同一源经 Replay→ledger→真实 Encoder/Cell owner→fit→cold-load→advisory predict；实际 scoped 权限/撤销与成本控制；原始失败与当前通过分版本保留 |
| B03 持续学习质量 | open | 在预先冻结的门下实现新增任务达标及旧能力保护；所有搜索失败计入；合格候选再开启未观察终评；当前 7+16 全失败 |
| B04 学习到的 circuit | open | 未手工指定最优拓扑时发现可复用结构；因果干预、flat/parent/cost-matched 基线及跨用户终评均成立 |
| B05 HIA 有界语义 | closed-component | 当前 3维 fixture 原 Rust/HIA 精确执行通过；64维 ABI、batch、宽数域和全成本仍是独立开放项 |
| B06 无 BP 训练优势 | open | 任务/信息/质量/保留门匹配下比较完整搜索与执行成本；已知程序 replay 不能代替发现成本 |
| B07 原始统计关系 | closed-component | 当前 raw X/Y 关系及负例已执行；行身份、用户来源、完整学习意义仍分别开放 |
| B08 funded 完整成本 | in-progress | detached/unreaped CPU 实际计入，超预算在原契约拒绝，reservation 与 command/ELF/policy 同一绑定；真实隔离成功与拒绝控制都通过 |
| B09 原生 paid 验证 | open | 在已有 record_costs/complete 通路上执行新收据与真实 paid 测试；明确受控进程信任与独立验证，串联同一候选、用途、消费者和支付身份 |
| B10 独立未来效用 | open | 时间上后来的未观察用户任务、同父同输入成对比较、净收益、共同控制与复制者控制；不能用训练残差结算 |
| B11 开放网络安全 | open | 独立部署/攻击者、Sybil 与最快对手基线、原生共识、完整历史/恢复及当前发布门实际完成 |
| B12 自有 foundation model | open | 不依赖在线教师的跨任务综合能力、新分布、规模曲线与单教师/组合基线；用户数本身不构成证明 |
| B13 仓库 CI 回归 | in-progress | 精确源版本的 skills 夹具修复和平台门；保留首次负例/首次修复错误，不替换为虚构全绿 |

B13 的具体问题是 skills 测试假设临时目录的祖先没有 .git。在真实 CI 目录布局下该假设不成立。修复只为夹具设置唯一不存在的非空项目 marker，保留原断言与生产逻辑；首轮真实重现旧失败，随后新代码在 TOML table 插入处又触发 index not found，175 项中 174 通过/1 失败。#7712 的 d95340d 修正为显式 table.insert，精确第二轮 46538001440 实际 175/175 通过、0 skip，目标方法明确 PASS。之后 scoped fix 和 final format 成功；当前 e4897f46c88b9557cd6d4431a8d751d940dd248c 提交真实工具格式结果与两轮完整 ZIP，未在 fix/fmt 后手动重跑测试，新的提交 CI 按自己的源版本验收。成功 ZIP 56,734 字节，SHA-256 6e82821b2f1ff0fc52bc66ef6d6cbf74979e8e5c680c03ff435857c8559de650，14 个 manifest entries/15 members 全部读回校验。[H12]

PTY 回归 #7703 的原 Linux 28/28 与真实 Intel macOS 工作流也分别取得证据。Intel run46528128980/job142234777946 测试的是 d85f0346 合入固定 b738 的实际 merge 源：421 个执行 target 全通过，175 个按平台跳过；PTY target 4.3 秒，clean-worktree 通过。ARM job 的取消不是通过；当前平台状态分别保存。[H16]

## 10. 继续实施的顺序

当前最高价值工作是把真实 source owner、dense projection、native Cell update、cold artifact、当前授权和真实 advisory 输出接成可执行链，同时把 Chain 的 owned cost 接入现有 funded/paid 通路。这直接减少“各成分都有测试，但产品路径仍未连接”的距离。

科学路径并行推进：针对已观察到的旧/新 argmax 冲突，下一实验冻结独立二路 router 根据输入选择父旧头和子新头的候选预算，再验证保留门，而不是放松旧门；用固定候选预算、因果干预和完整成本比较 circuit；在明确可用的 family 上检验 weight-space program。新的实验不能悄悄修改既有采用门来把失败变为通过，也不能反复看独立终评进行选择。

所有新提交、运行、失败和拒绝要继续入账。没有创建每小时续研任务；本报告也不是把尚未完成的工作转成自动提醒。持续工作应以实际源代码、执行结果和可复核的 blocker 状态推进。研究性目标的闭合必须以证据为准，不能凭持续时长宣布得到 foundation model。

## 引用与原始证据

- [H1] [Hepta #7701 原生 update owner](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7701)，固定提交 82aa397c77bd1f26aefec0303d66e5ae4c6f29da。
- [H2] [Hepta #7704 父输出保留拟合](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7704)，当前 3c0569bd8c6886a98c542acb7af2a330db1217d3；[owner 扩展 #7708](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7708)。
- [H3] [Hepta #7715 Dense source projection](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7715)，本检查点 59cce2cf303869610d0470b62e5479313387612d；[首次真实编译运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46537078498)。
- [H4] [Hepta #7707 原生重放和 V2 程序](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7707)；[首次实际运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46531793726)。
- [H5] [精确 3d33174a 完整成功运行 46534932207](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46534932207)，完整 ZIP 在本目录。
- [H6] [Hepta #7705 UCI 数据身份及历史重叠](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7705)，固定提交 84b0c94271a07d4cd2b1ee43d6e153dd451f6cfa。
- [H7] [Hepta #7654 原生 Cell message](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7654)，固定提交 13eac9bad03ff068b788bd903971be57e63f5eb0。
- [H8] [Hepta #7702 HCSN 缓存特征诊断](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7702)，固定提交 4eab2086a5403a6ef7f45de24d4f64ea2684d7b6。
- [H9] [Hepta #7711 HIA Cell lowering](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7711)，generation 修正提交 844f2272620510b06f08fdc9d5551bb8a65e6fc9。
- [H10] [Hepta #7714 原 Rust/HIA 对照](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7714)；[第二轮成功运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46537566144)。
- [H11] [Hepta #7700 WeightCode 独立执行](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7700)，固定提交 4b1d4402b7ddc96b1e8d989264c9392dadaf2a3e。
- [H12] [Hepta #7712 skills 夹具修复](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7712)；[首次失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46535945079)；[第二轮](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46538001440)。
- [C1] [Chain 主干模块成熟度](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/config/pon/module-maturity-v1.json)，blob 06cc64fc6a3f7041d779e09fa73f5ef597ff528a。
- [C2] [Chain 主干固定提交](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)，RELEASE_READINESS.md 与唯一开发计划中的发布门。
- [C3] [Chain #1049 raw statistics reader](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1049)，固定提交 d193a080ebb98e170a2ecbee329d53e6957d1114；[paired](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46533077008)；[current-source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46533076934)。
- [P1] [WeightCode 论文，2026-11](https://arxiv.org/abs/2611.25476)。
- [P2] [OpenWSP 论文，2026-11](https://arxiv.org/abs/2611.36676)。
- [P3] [AlphaEdit 作者实现 compute_z.py](https://github.com/jianghoucheng/AlphaEdit/blob/main/AlphaEdit/compute_z.py)；[ICLR 2025 原论文](https://proceedings.iclr.cc/paper_files/paper/2025/file/29c8c615b3187ee995029284702d3f43-Paper-Conference.pdf)。
- [P4] [NVIDIA NeMo RL MOPD 官方算法文档](https://docs.nvidia.com/nemo/rl/nightly/about/algorithms/mopd.html)。
- [P5] [CaMOPD 原论文，EMNLP 2026](https://aclanthology.org/2026.emnlp-main.2044/)。
- [P6] [UCI Optical Recognition of Handwritten Digits 数据说明](https://archive.ics.uci.edu/ml/machine-learning-databases/optdigits/optdigits.names)。

- [H13] [Hepta #7719 原生训练会话](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7719)，固定首提交 a0e1f4d7ab1837b8793ba42acc9871baad877bac，执行待验。
- [H14] [Hepta #7723 冷载入与 advisory consumer](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7723)，执行待验。
- [H15] [Hepta #7722 原 Rust/HIA 两轮完整结果](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7722)，固定提交 24b2c4df3060b67b49a19a28941a29a1439bd37c。
- [H16] [Hepta #7703 PTY 回归修复](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7703)；[实际 Intel macOS 运行](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/46528128980/job/142234777946)。
- [C4] [Chain #1050 funded owned-process cost](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1050)，初始源 2ce2de1d0ef412755bd5e3dd07ea2195b2a6a2ce；精确源变化和实际 CI 结果以该 PR 后续证据为准。

## 增量检查点：2026-11-30T21:01:38-05:00（2026-12-01T02:01:38Z）

这一增量继续区分实际运行、源码准备、开发集调参和最终效用。原始检查点及失败记录保留；所有更改仍在隔离分支和草稿 PR，未合并或激活生产。当前没有证据支持“全部 blocker 闭合”，也没有验证连续二十小时已完成。机器可读状态见 [CHECKPOINT_20261201T0201Z.json](CHECKPOINT_20261201T0201Z.json) 和 [BLOCKERS.json](BLOCKERS.json)。

### 持续学习与路由：已定位网格遗漏，尚未证明泛化

原线性路由的 56 个候选在本地和 CI 两次实际运行中全部失败；224 个干预模式、每模式 160 行的预测逐行一致。零旧退步时最佳新任务正确数为 37/60；达到至少48/60时最少退步3个旧样本。完整原始 ZIP、实际ELF、全部拟合和干预成本已保存并从 GitHub 全字节读回：[线性结果 #7737](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7737)。

训练输入限定的整数 Cauchy 路由使用相同160条训练数据、相同父/子模型和相同门槛。原定56个候选仍全部失败：零退步时最佳47/60；达到新任务门槛时至少1个旧退步。本地和CI每次均实际通过239个原始包测试及3个编码器例程控制，零跳过，工具检查后源码不变；224×160行原始预测跨主机精确一致。开发研究耗时分别2.018682秒和2.267253秒，不能与父/子训练、编译、全部前处理或网络费用混同。

对已保存 margin 的事后精确整数分析发现：线性8组即使允许任意整数阈值仍不能达标，零退步新正确数上限41；核路由8组中两组有被原七点网格漏掉的区间：

| 固定已拟合路由 | 可同时满足原门槛的整数阈值 | 区间中最佳新正确数 | 旧正确数/原已正确退步 |
| --- | --- | ---: | ---: |
| ridge0.1/full | [1089809,2468311] |49/60|96/100；0|
| ridge1/full | [-611399,-159620] |50/60|96/100；0|

这些数字只描述已观察开发集上的已拟合头，不构成独立验证，也不能将旧56个候选的失败改写成成功。两套独立整数实现核对了16组全部区间关系；完整原记录共71,680条模式预测被核验。[新协议 #7756](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7756) 明确承认事后调参，冻结±Q24内的区间枚举、全部候选与失败保留、排序和向负无穷取整的中点。必须先用新的独立原生命令确认开发预测并发布唯一候选的完整哈希，再单独打开UCI3823最终池。最终主门槛仍是父模型原本正确的旧样本零退步，新样本至少1522/1902正确。读到最终结果后不能换候选、重拟合或调阈值。此检查点尚未运行新的校准推理或最终评分。

### 授权输入、Memory与实际Cell路径

真实UDS/内核对端→AuthBus→持久RunStart→观察器路径已经执行，修复了两个实质问题：可选缓存满不能阻断已经合法受理的普通任务；当前运行代次不能错误地等同于Agent出生代次。确切测试源通过2个目标方法，另外219个库测试被过滤，此计数不能称全包通过。[完整输入捕获证据 #7745](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7745)。

显式用户所有者动作可把观察结果保存为新的私有Memory；不会自动创建Replay授权。发现并修复了“Memory文档只含部分RunStart，但读取返回完整记录”的权限扩大问题：现在授权文档覆盖全部返回字段，顶层及嵌套结构采用穷尽解构，后续加字段会要求同步更新；持久化前有64KiB实际序列化上限。确切测试源4/4目标方法通过，另外219个库测试被过滤。[完整桥接证据 #7747](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7747)。这些改动仍不等于第三方Agent的完整token/tool轨迹或真实文本模型编码器已经接入。

### HIA与权重编辑的结论没有被数值验证扩大

[HIA64结果 #7736](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7736) 已实际完成本地与CI：每次239个原始原生测试；128次首次Rust完整head及640次重复；2520个首次标量结果及12600个重复标量结果；8次首次buffer调用及40次重复；8个真实trap和4个入口拒绝。三个机器码ELF跨主机完全一致。部分写入后trap的情况按整个batch拒绝，保留与Rust相同的前缀证据。

Buffer方案减少FFI调用，但当前测量没有提供训练时间优势。原生Rust完整head的观察值明显更短；执行与包装范围不同，不能机械转换为严格加速比。HIA64关闭的是有界ABI与数值语义组件，不关闭通用BP替代、基础表示学习或更大模型训练效率。

### 计费实际通路与独立校验

[Chain #1050](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1050) 保留了Ubuntu24及本地主机原namespace失败，随后在Ubuntu22不改原unshare -Urn、预算或断言完成真实正例。原资格运行通过123个开发控制、67个PFT控制、真实原生付款路径和已签名模型不匹配拒绝；完整3,575,541字节原始归档已保存。当前2584d44版本的native、paired和current-source三条运行全部成功。

实际开发合同支付2000单位，escrow归零，计量CPU为13,400,504,000ns，wall为12,140,992,357ns。结果明确为NoGain，actual_consumer_use=false、learning_bonus=false、chain_work=0。这不是学习收益或生产PoUW奖励。

[Chain #1051](https://github.com/TrillionniumFoundation/Trillionnium-Chain/pull/1051) 在受控原生consumer的record_costs前加入独立Rust声明关系校验：递归重复键拒绝、整数域、编译时源文件、签名合同与预算、原始冻结模型成员、attempt/measurement/collector事件和日志绑定。旧源码版本实际编译及3个新控制、4个兼容控制完成，最初UNKNOWN启动回执已经同键核实，没有重复运行；新family绑定差量仍按自己的精确head等候实际资格。

下一计量epoch已完成真实libc wait4整数timeval及本机C结构布局控制，避免从浮点秒反推“原始”微秒；尚未接入付款路径。独立声明关系校验、独立整数重构和恶意宿主下的物理执行证明是不同层次，当前没有把后两者伪报为已完成。

### 回归与联合验证：绿灯仍需核对覆盖范围

TLS原失败中，证书准备占用了已经启动的origin接受期限。保持原5秒期限及所有TLS/请求断言，调整准备顺序后，完整HTTP-client包Linux93/93、ARM95/95通过，零跳过、零重试，工具检查前后源码一致；原始两份归档和全文日志均完整读回，[证据 #7755](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7755)。原ARM Bazel的419通过/2失败/175平台跳过及flaky记录仍保留在[#7752](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7752)。

证据历史追加优化仍在同一事务中解码原来有界的非IndependentDecision历史，只省去普通新增收据不需要的排序、序列化与digest；原exact retry早返不变。新控制证明篡改旧行会拒绝新追加，修复后同一签名序列可重试；真实512正边界和513拒绝都保留。实测123通过、1个原始ignored崩溃子进程；父崩溃控制仍实际调用该子进程。单次串行513边界57.091→48.375秒只是本机观察，不能代替原ARM300秒超时闭合。[#7746](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7746)。

保留主干全部历史的联合源已在[#7751](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/7751)建立。其首轮Linux实际690通过/6跳过，但命令选了codex-skills，而本轮skills修复位于codex-skills-extension，因此不能称五个改动包已全部覆盖。当前正在修正包映射，并加强失败后的完整源码差异封存和超时子进程组回收。本地首轮是Clang标准头搜索路径造成的编译失败；修正路径后的第二轮被runtime以SIGTERM取消，未报告原因且非timeout，两轮均保留，不计测试成功。

