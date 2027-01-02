# 整段生成器目录：真实算子、精确费用支配与下一项非链式实验

## 1. 本轮结论

已用仓库既有的 119 个 development-validation 窗口、三个真实检查点记录完成只读 BigInt 有理运算。没有重新运行神经模型、H 逆根、训练或 test 评价。

在共同八槽时钟、相同输出/owner 调度及原价格下，假设给已有 MLP 和 copy_last 函数补上符合该调度的新 owner adapter，则：

- 对每个固定视频前缀 v=1,2,3,4，copy_last 在这些记录组成的有限支持上严格支配 MLP 和 HCSN；MLP 也严格支配 HCSN。
- 这是对同一支持任意共同概率权重的保守证书，不只比较均值。它不依赖挑选某个条件 bin，也不因向下封闭硬资源预算而逆转。
- 该结论属于“已有真实质量记录 + 明确的新 route 合同”的条件证明。新 MLP/copy owner adapter 尚未执行资格，不得把 counterfactual 报价当作 R4/R5 已经执行过的动作。
- 119 个窗口是已用于历史 checkpoint 选择的 validation，不是新的 holdout；也不是 21 行 shared-capture train bank。本轮不能据此认证未来总体或生成反馈后验。

因此，简单把 HCSN、MLP、copy_last 整段选择塞进原价格目标，仍很可能得到廉价基线。这是应该保留的负结果，而不是事后调低计算价格来让 HCSN 获胜的理由。下一项真正非链式研究应预先固定任务与目录，收集同 context 的配对训练返回，再判断是否存在真实条件交叉。

## 2. 已有工作和读取来源

审计基线为 da321d218b4bb5444322873aa05080b9a8cb50c5。以下文件属于仓库已有实证，不是本轮新实验：

| 文件（均在 natural_inputs/video_prediction_v2 下） | Git blob |
| --- | --- |
| source/video_metrics.py | 554551189d94df594eb6060e8709306f07659031 |
| source/train_video_v2.py | a9620250af98088947a67ee38945a190f5b06546 |
| source/patch_models.py | 5cc92c815dad2eb0e10495e2363f1908c6f86846 |
| actual/results/hcsn_2993/validation_0400.json | 915b7c7d4d93d239732341b82973284b4200ad90 |
| actual/results/mlp_2993/validation_0400.json | e6d29376bf85062e4844a9f39178d1a53d610c1f |
| actual/results/hcsn_2993/validation_0000.json | 05bb56744bf381ee479b95e3f2d7c5a0d9bef4f0 |

source/patch_models.py 已有四种完整序列函数：HCSN、MLP、copy_last、clipped_constant_velocity。不是本轮发明新的网络。video_prediction_v2/README_ZH.md 已报告实际两 seed 比较及状态资格；shared_capture_copy_catalog_v1 已实际研究过 image copy 的 15 计划扩展；compute_choice_prefix_fraction_v1 已有一般 prefix 有理过滤资格。因此，重复这些一般架构不算新增结果。

video_metrics.windows 先按共同冻结 manifest 的 capture 顺序，再按 start=0,...,16 构造窗口；score 按固定 batch 顺序追加四个 horizon MSE。train_video_v2 把同一 validation_data 传给各 arm。这核实了三个 119×4 矩阵的逐行配对，而不是仅凭数组长度相同来假设配对。

第三个矩阵来自 HCSN 的 step 0。最后一层 head 权重和 bias 严格为零，predict 为 clamp(last+0.1*tanh(0),0,1)，advance 将该 prediction 设为新 last。对 [0,1] 内的输入归纳得每帧严格等于原 last，因此它提供 copy_last 的已有质量记录。历史 initial_qualification 也检查 exact_zero_head_copy。本轮使用的是记录中的 binary64 MSE 标量；没有把这些机器舍入后的值冒称为从原像素无限精度重算的 MSE。

完整 repository 路径前缀为 research/ndu_portfolio_continuation_20261229/。本文件不包含私有 train bank 的逐 capture 原始 loss rows。

## 3. 为什么先选整段，而不任意逐帧拼接

HCSN 和 MLP 都实现

prediction = clamp(last + 0.1*tanh(decode(neural)),0,1)，

随后 advance 把自己的 prediction 作为下一个神经输入，并令 last=prediction。现有 VideoAdapter 的 READOUT_READY/ADVANCE_READY 状态与 pending/history 校验也要求 advance 消费刚刚发出的那一帧。

因此，在第 1 帧发 HCSN、第 2 帧发 MLP，并不意味着可以直接取两个既有独立 rollout 的 loss 行继续套用原 successor law。如果 MLP 消费混合输出，其后继状态不是旧 MLP 自己的 rollout；如果保持两个独立 shadow trajectories，则必须持久化并支付两个模型的 prefix 计算，明确这是一种新的输出路由过程。丢掉未发出的 shadow 成本会造成错误的 portfolio 收益。

最小清晰候选是：在首次初始化前选择完整生成器身份，之后按该生成器自己的轨迹输出。所选 kind、checkpoint、参数摘要、状态 codec、clock、报价和 law 必须同一版本绑定。中途切换是后续独立合同，不能借整段 law 免费获得。

## 4. 原价格下的逐阶段费用

令 H、M、C 分别表示 HCSN、MLP、copy_last。每个完整四帧 route 有 initialize、readout、advance、readout、advance、readout、advance、readout 共八槽。已有源代码和原总量资格给出下列神经工作：

| 工作 | HCSN | MLP | copy_last 新 route 的声明条件 |
| --- | ---: | ---: | ---: |
| initialize MAC | 729088 | 248320 | 0 dense MAC |
| 每次 readout MAC | 229376 | 61440 | 0 dense MAC |
| 每次 advance MAC | 182272 | 89600 | 0 dense MAC |
| 四帧合计 MAC | 2193408 | 762880 | 0 dense MAC |
| 四帧 root neural calls | 8 | 8 | 0 |
| initialize events | 256 | 0 | 0 |
| 每次 advance events | 64 | 0 | 0 |
| 四帧 events | 448 | 0 | 0 |
| 四帧输出字节 | 49152 | 49152 | 49152 |

copy 的零是既有四轴报价中 dense MAC/neural/event 的零，不是零 CPU、零读取或零存储成本。clone、索引、归一化、序列保持和输出仍要执行并记录。新 route 必须说明这些有界工作由哪个固定收费项覆盖，保留 host 时间与实际 I/O；不得因这些工作不在 neural hook 中就宣称免费。

保持原价格：每 MAC 10 ticks，每 neural call 1000000，每 event 10000，每 output byte 10，每 owner operation 100000；1 utility=10^10 ticks。相同槽位、相同 prefix 长度和相同输出/owner cadence 的比较中，output 和 owner 费用抵消。四帧逐槽费用节省为：

| 较便宜 route / 较贵 route | 槽 0 | 槽 1 | 槽 2 | 槽 3 | 槽 4 | 槽 5 | 槽 6 | 槽 7 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| M / H | 7367680 | 1679360 | 1566720 | 1679360 | 1566720 | 1679360 | 1566720 | 1679360 |
| C / H | 10850880 | 3293760 | 3462720 | 3293760 | 3462720 | 3293760 | 3462720 | 3293760 |
| C / M | 3483200 | 1614400 | 1896000 | 1614400 | 1896000 | 1614400 | 1896000 | 1614400 |

固定 prefix v 时只保留前 2v 项；余下槽按共同 cleanup/wait 合同抵消。真实 owner adapter 若改变这个 cadence、内存/保留约束或费用，必须重算，不能直接继承表格。input admission 和共同 setup 也须一致；一次新增 route 选择的求值费用不能遗漏。

## 5. 对任意共同有限律的支配引理

沿用原 profile：rho=0.02、lambda=0.005、beta=0.1 的实际 binary64 值，H(u)=(1+rho)u+lambda log cosh u。共同不变域为 [-4,0]，并有 beta M<1。在此域，

1 < H'(u) ≤ 1+rho < 33/32，

故 H^{-1} 单调、1-Lipschitz，且对正增量的斜率至少 a=32/33。Phi 的偏导非负且和为 1，因而单调、平移等变且在此域为 1-Lipschitz。较便宜 route 的阶段费用逐项不大于 HCSN，故原正费用域及其逐项混合费用也保留原不变域资格。

**引理。** 两个 route 具有相同原八槽 clock、共同 atom 权重、相同信息到达结构及有效域。令 E 为较贵 route，L 为较便宜 route。若每阶段 c_E,k-c_L,k≥0，且终值 G_L,j≥G_E,j-d 对所有 atom 成立，则

V_L-V_E ≥ Σ_(k=0)^7 a^(k+1)(c_E,k-c_L,k)-d。        (1)

**证明。** 先固定同一个终值，仅逐项降低费用。第 k 槽减费产生至少 a(c_E,k-c_L,k) 的值增量；经过外侧 k 层，每一层利用单调性、平移比较及 H^{-1} 的正斜率下界，至少再乘 a。因此各项累计给出式 (1) 的正和。再将终值从 E 换成 L。由 G_L≥G_E-d 及各层的单调 1-Lipschitz 性，整个生成值的损失至多 d。两步相加即得。这里使用逐阶段费用，不能用未注明发生时刻的总费用直接替换。

同一初始 image 项和同一缺帧项在固定 v 的比较中抵消。未 floor 的最坏 terminal 质量差为

d_v = max(0, max_j Σ_(r≤v)(loss_L,jr-loss_E,jr)/8)。

原 terminal 使用 1/S 网格 floor，S=10^10。无需知道共同 image 项的相位，可安全取

d_v^grid = ceil(S d_v)/S，                              (2)

因为 floor(x)-floor(y)≤ceil(x-y)。本轮以每个记录 binary64 的精确分数计算 d_v、式 (2) 和式 (1)，没有用近似小数作判定。

### 四帧精确结果

| 比较 L / E | 最坏质量优势 d（E 优于 L） | 网格上界 | 费用贴现下界 | 净支配下界 |
| --- | ---: | ---: | ---: | ---: |
| M / H | 0.00047492667281285884 | 0.0004749267 | 0.0016952525467189429 | 0.001220325846718943 |
| C / H | 0.001016935209642584 | 0.0010169353 | 0.003076300685545455 | 0.002059365385545455 |
| C / M | 0.0012986646500143836 | 0.0012986647 | 0.001381048138826512 | 0.00008238343882651226 |

三个净下界的精确分数依次为

17162767878877668653 / 14064086182410000000000，
9654364087794426109 / 4688028727470000000000，
1158647783659370473 / 14064086182410000000000。

H 的纯质量优于 M 的窗口有 9 个，H 优于 C 有 71 个，M 优于 C 有 96 个。质量确实存在交叉；上述费用支配并不是假定质量无交叉。它说明在当前价格和 clock 下，这些已见交叉不足以抵消费用。

### 全部 prefix 的严格净下界

| v | M / H | C / H | C / M |
| --- | ---: | ---: | ---: |
| 1 | 0.000862444968778696 | 0.001320657220936639 | 0.0004172519521579431 |
| 2 | 0.0010941672411350334 | 0.0017707550264488107 | 0.00048521408531377724 |
| 3 | 0.0012291020842873654 | 0.0020015980146439105 | 0.0003506774303565451 |
| 4 | 0.001220325846718943 | 0.002059365385545455 | 0.00008238343882651226 |

12 项均以 BigInt 精确分数为正；表中小数只供阅读。伴随 NONCHAIN_RECORDED_VALIDATION_EXACT.json 保存完整分子/分母、费用项、源身份、阈值与范围。nonchain_exact_qualification.js 是 123 行纯有理核及只读 CLI；CLI 验证输入完整 UTF-8 Git blob 后才计算。算术核已在 functions.exec 执行，CLI 外壳没有在本轮另行启动。

## 6. 硬资源预算为什么不能挽救这里的较贵 route

对相同 v，C 的 MAC、neural calls、events 均不大于 M 和 H，输出字节相同，假设中的 owner cadence 也相同。因此任何向下封闭四轴预算若允许 H_v 或 M_v，就允许 C_v。式 (1) 在该可行子集中仍为严格优势。把资源 cap 改得更紧不会在这三个 route 之间创造新的取舍；它只可能同时限制 prefix 长度。

若新增 copy route 继续采用原 owner/cleanup 规则，增加一个 copy 帧的正阶段增费上界为 322880 ticks（输出 122880，加保守 owner 差额 200000）。在这 119 行记录上，最大 copy 帧 MSE 为

1546967156709845/72057594037927936
=0.021468481946477283...。

故增加一帧的 terminal floor 增益至少 1223164397/10^10，八槽回传并扣上述正费用后的下界为

21006708999507216203/219751346600156250000
=0.09559308429508517... >0。                              (3)

在固定 image 部分、共同输入/setup、原缺帧惩罚及该新 route 合同下，式 (1)–(3)进一步说明最大可行 copy 前缀仍会胜出。这里的 owner cadence 只是明确的待实现条件；它不是宣称旧 R5 已支持 copy 视频。可行性还要实际检查最大 owner operations、retention、成员版本、输出覆盖和 admission，不只检查四轴累计数。

## 7. 价格敏感性和质量—成本前沿应分别报告

令全部有差异的资源价格同时乘 t，且仍在已验证域内。式 (1) 给出充分支配条件 t L_fee>d_grid。对四帧，三个充分阈值为：

| 比较 | 充分条件 t 大于 |
| --- | ---: |
| M / H | 0.28015100223219924 |
| C / H | 0.3305708394430528 |
| C / M | 0.9403471634982152 |

这些是保守证明的充分阈值，不是实际最优策略的精确切换点。t 低于阈值只能说明这条证书不足，不能说明排序已经反转。当前价格是 t=1；本轮没有修改它。任意价格向量也可用伴随 JSON 中逐资源贴现系数写成半空间

Σ_r price_r Σ_k a^(k+1)Δresource_(k,r) > S d_grid。

owner/output 在相同调度的比较中抵消。价钱改变以后需重新确认不变域、完整 setup 和任务声明；不能直接把数学敏感性图当成已执行实验。

以同一 119 窗口的均匀 development 平均 MSE 作另一描述性指标，H 为 0.0031990256928781527，M 为 0.0030257750299581476，C 为 0.0034545506793817672。就这个“平均 MSE + 四轴资源”描述而言，H 被 M 支配，M 与 C 构成质量与资源的取舍。这个 Pareto 描述和固定价格 NDU 的 C 最优并不矛盾：它们回答不同问题。

若用户需求另行指定质量门、必须完成的语义内容或预算，可建立新 manifest。未知 future 的真实质量不能在动作之前免费验证；在线只能使用已经校准的条件约束或之后独立评价。不得根据上述已见 validation 的数值事后挑一个阈值，再称为事前需求或原目标改善。有限非凸目录的预算最优点也不一定都由线性价格扫描得到。

## 8. 最小真正非链式候选及实际进入条件

已有 copy_last 和 clipped_constant_velocity 都只读取已知 past；后者为 clamp(last+k(last-previous),0,1)，k=1,...,4。它们的预测规则和输出序列不同，属于可执行的真实算子。原训练脚本仅在封存所有选择后对 test 评价这两个 control；目前没有从本次已读结果取得配对 train 条件律或独立 validation 的 constant-velocity 矩阵。历史 test 已经公开，不能把它再当新 holdout 拟合路由。

下一项最小可检验合同可以固定这两个整段算子，必要时加已固定 H/M checkpoint，按如下顺序推进：

1. 在读取新结果之前固定 route 版本、原任务评分、价格、八槽/清理规则、输入特征、支持规则、最大工作量和全部失败处理。若 task 本身改变，则新 manifest 明确记录，旧 R4/R5 不改。
2. 只用合法 train captures 为同一 context 收集各 route 的配对完整四帧返回。target 只在离线训练评分器使用，不得进入在线 selector。21 行旧 HCSN bank 不能凭空变出 MLP/CV 的返回。
3. 保持 capture 级切分和自排除；17 个重叠窗口不能当成 17 个独立 capture 提高置信度。固定初始 cell/feature map，先报告支持、空 cell 和来源一致性。
4. 先做有限目录的费用/质量支配检查。若仍有统一最优 route，就保存负结果，不强行训练反馈策略。若存在同一合法信息集合下的交叉，再做同 clock 固定策略与条件策略比较。
5. 用新的 codec、quote、law/objective identity、四成员 freshness 和真实 owner admission 接线。恢复必须保留 route kind、完整状态及 committed output；不读取 future，不把旧 paid response 重新解释成新目录。
6. generated-image feedback 是之后的一项独立信息边界，必须按 GENERATED_IMAGE_FEEDBACK_DESIGN_ZH.md 计入 target 保留、observer 工作、receipt、额外 owner 操作和 clock。不能把 initial-past route 选择的成功当成已完成 generated-prefix 后验控制。

constant-velocity 的逐像素算术和 clamp 不是 dense MAC，但仍有实际工作，必须计费或明确纳入固定费用覆盖、记录 host/IO。若新报价需要新增资源轴，应版本化并保持原目标结果原样。这个候选不保证正收益；它的价值是用原有真实算子得到可被证伪的非链式目录，而不是为演示 feedback 故意捏造收益分布。

## 9. 本轮闭合和保留的缺口

本轮闭合了一个实际研究判断：在已读、已配对的 119 个历史窗口上，H/M/copy 的原价格整段菜单及其所有四个 prefix 都有明确的费用支配证书，单改向下封闭资源 cap 无法产生想要的条件取舍。当前 fixed-price greedy 全局选择不主动推动被支配模型升级，与独立的训练平台区命题相符。

仍未闭合的是新 route 的真实 owner 资格、配对 train law、generated-output 条件校准、真实未见任务质量与跨期研究价值。新模型训练可以继续改善能力，但这应有明确的训练目标、费用与候选验收合同；不能把九根选择器本身称为 foundation-model 训练算法。本文件没有声称这些缺口已经消失。

