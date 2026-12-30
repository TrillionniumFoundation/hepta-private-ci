# 四臂全局 NDU 训练：真实更新、完整质量结果与两层公开审计

本包保存唯一训练 H1a2c53287b0-49c7-1d024 的完整公开证据。四臂各完成六次更新，功能门通过。质量结论仍是不利的：两种架构中，NDU 臂的 validation/test 共同 U 均略低于对应 mean；original 语音误差在更新后上升，全部终态语音模型也逊于静音和训练均值语音基线。功能 PASS 不替代质量结论。

原 V1 独立公开审计为 208,966 项全通过；随后唯一三联结补审 H1a2c558c644-49c7-1d5b0 完成 3,593 项全通过。补审连接了24次更新、72次实际试探、384次反传与24次全梯度的世代，以及四个公开权重质量计算；它只读同一原 RESULT/事件/已封 V1 REVIEW，0 模型、0 Tensor 反序列化、0 新求根。原科学和原 V1 全审都未重跑。

## 补审完成后的状态与文件导航

下方原读报正文按其冻结时的原字节保留；其中“补审仍 SOURCE ONLY”描述的是读报冻结时刻。实际成功发生在其后，在本节和 independent_review/crosslink_actual_v1 中单列，未回写旧时序。原读报的独立原件为 readout/READOUT_ZH.md，15111 B / e8e42df2997bb9931254785a07f779bcf8111232805a31e24d4cd883daa63841。

| 内容 | 本包路径 | 原件范围 |
|---|---|---|
| 全部公共科学结果 | actual/results/ | RESULT、四臂、16评价、基线、4段事件、trace、源和输入身份 |
| 唯一科学与整树静止 | actual/RUN_RECEIPT.json、actual/SUPERVISOR_RECEIPT.json、actual_resources/ROG_RUN_RECEIPT.json | 与原退出码、资源、540s门关联 |
| 原公开审计 | independent_review/actual_v1/results/REVIEW.json | 208966/0，原件未改 |
| 三联结补审 | independent_review/crosslink_actual_v1/results/REVIEW.json | 3593/0，8510 B / 9ffc51918b69835e58fca03bb26de007c74f49d61002237484823aec0d304f2c |
| 原完整读报与数值表 | readout/ | 全部八个跨臂差值、六基线、不利质量与冻结时序 |
| 33科学源与52包成员 | sources/ | 原公开ZIP每一成员映射到唯一文件 |
| 运输V1/V2及收取失败 | transport_history/、sources/transport/、collection_history/ | 原拒绝/修订保留，不称为训练失败 |
| 当前路线与环境 | routing/、execution_bundle_metadata/ | 2.14迁移未执行，正式云未分配，实际为已审2.9.1 ROG后备 |
| 精确逐文件清单 | PUBLICATION_MANIFEST_V1.json | 原件、SHA、Git blob、分组和95公共成员映射 |

实际14输入、28最终PT、所有媒体与私有归档不入Git。公共95个ZIP成员全部逐字展开，科学源只有一份；重复来源由manifest别名逐字关联。原输入/私有文件只公开身份。原完整公开ZIP与私有ZIP留ROG，通过实际manifest、收取审查、原独审和本发布字节检查绑定。最后保留PT和历史多次覆盖写入量明确分开，不能把已覆盖旧PT身份当成还保存着其字节。

本包按正常fast-forward分组提交，每组手写代码和文本不超过500行。发布只整理已有原件，无额外训练、模型或参考求根。未发布任何lease/session/launch_nonce字段；相关原始云观察继续保存在私有ROG位置。

---

## 原读报正文（冻结时序不改）

# 四臂真实全局 NDU 更新：实际结果与独立公开审计读报 V1

## 1. 本轮完成了什么

唯一实际训练 H1a2c53287b0-49c7-1d024 已权威 succeeded / exit 0，原 RESULT 的功能状态为 PASSED_FUNCTIONAL_UPDATE。original_mean、original_ndu、context_mean、context_ndu 四臂各完成六次实际参数更新。冻结的整分布 NDU → 检查点模型 → 分块真实反传 → 付费回溯试探 → 开发留出评价链已经执行。这个结果证明本次有限配置能完成更新，不证明 NDU 质量优于均值目标。

质量结论必须与功能门并列：两种结构中，NDU 臂的验证和测试共同 U 都略低于对应 mean 臂；original 的语音验证/测试 MSE 相比其初始检查点恶化；全部四个终态模型的语音 MSE 都高于静音与训练均值语音基线。Context 从较差初态明显改善，但其最终共同 U、图像 MSE、语音 MSE 仍逊于 original。没有删除这些不利结果，也没有按结果修改方向、步长、样本或再跑训练。

本读报依据完整原 RESULT、RUN、ROG 回执，以及已执行的独立 V1 REVIEW。它不是第二次科学执行、不是第二次完整审计，也没有加载任何私有 Tensor。所有显示小数均为原 binary64 值的排版；OBSERVED_VALUES_V1.json 保存对应完整数值。

## 2. 固定目标、模型和数据

每个模态固定 train / validation / test 各 64 例。Fashion 使用原 split 的 rows 0–63；FSDD train 使用四个原训练说话者各首 16 例，validation/test 使用各原 64 例。这些划分已被本项目先前工作访问，属于 development heldout，不是首次开放的确认集。两份数据相互独立，不是同一跨模态语义 context。

每次目标包含 128 个固定等权原子，其中图像与语音各占一半：

- 图像继续值：Y_image = −0.25 − image MSE。
- 语音继续值：Y_speech = −0.25 − 0.5 × valid-sample waveform MSE。
- F_beta = mean(Y) − beta × (sqrt(1 + Var(Y)) − 1)。
- U 由 1.02 U + 0.005 logcosh(U) = F_beta 得到；mean 臂 beta=0，NDU 臂 beta=0.1。
- 为跨臂报告，表中“共同 U”统一用 beta=0.1 计算，数值越大越好；两个 MSE 越小越好。

这是一份明确指定单位及权重的两任务混合效用。波形 MSE、像素 MSE 与它们的系数不是已学习的人类语义偏好；共同 U 的改善不能替代逐模态结果。

原图像/语音模型来自各自原先按 validation 选择的 step100 HCSN 检查点，执行时做 FP64 副本。每个结构内两 β 臂的初始化逐字一致。original 保留 b/ready = 0.5 的固定初态；context 增加已资格的持久 context 路径，并非本轮完成了输入到初态的训练。两层最后一层 gate/out 的 inactive 参数保持冻结；每个模型仍执行的矩阵乘法计入实际 MAC。Context 增加参数及单例前向成本，本实验不声称参数量或实际算力匹配。

每次更新从同一完整 128 原子 law 取得 cotangent，再对同参数世代的分块前向重放，执行真实模型反传。它不是把 16 个小批量 NDU 求根结果平均。每次最多六个固定候选步长 2^(−6−j)，用冻结的 F 增量门选择首个合格候选，所有拒绝试探仍计费。算法用 D∇U = ∇F 构造方向并在 F 上回溯；因此不能据此声称 rho/lambda 独立改变本次精确实数更新轨迹或产生新的递归效用优势。

## 3. 全部训练与开发留出结果

### 3.1 固定训练分布上的共同 U

| 臂 | 初始共同 U | 最终共同 U | 改善 | 最终图像 MSE | 最终语音 MSE |
|---|---:|---:|---:|---:|---:|
| original_mean | -0.279711500552 | -0.279152484052 | 5.590165003e-4 | 0.066220761463 | 0.005446499740 |
| original_ndu | -0.279711500552 | -0.279152664102 | 5.588364501e-4 | 0.066221151950 | 0.005446502619 |
| context_mean | -0.297689712761 | -0.280212391780 | 1.747732098e-2 | 0.068102759570 | 0.005996031536 |
| context_ndu | -0.297689712761 | -0.280218255531 | 1.747145723e-2 | 0.068114748993 | 0.005995961679 |

四臂都提升了本次固定训练分布的共同 U。两 NDU 臂最终共同 U 仍略低于各自 mean 臂；这不是一个质量胜出实验。六次更新不构成非凸全局最优或收敛保证。

### 3.2 Validation 初态与终态

| 结构 | 初始共同 U | 初始图像 MSE | 初始语音 MSE |
|---|---:|---:|---:|
| original（两 β 共用） | -0.277654618571 | 0.065702871786 | 0.000372393088 |
| context（两 β 共用） | -0.298788453226 | 0.100464071863 | 0.016604378356 |

| 臂 | 最终共同 U | 相对同初态改善 | 最终图像 MSE | 最终语音 MSE |
|---|---:|---:|---:|---:|
| original_mean | -0.277587382239 | 6.723633176e-5 | 0.065308944208 | 0.000897343106 |
| original_ndu | -0.277589019552 | 6.559901879e-5 | 0.065312281392 | 0.000897347193 |
| context_mean | -0.278767648163 | 2.002080506e-2 | 0.067532832582 | 0.001250701458 |
| context_ndu | -0.278777082314 | 2.001137091e-2 | 0.067552019976 | 0.001250706465 |

### 3.3 Test 初态与终态

| 结构 | 初始共同 U | 初始图像 MSE | 初始语音 MSE |
|---|---:|---:|---:|
| original（两 β 共用） | -0.277438524848 | 0.065330023908 | 0.000230342147 |
| context（两 β 共用） | -0.297046277873 | 0.096759986651 | 0.016939896787 |

| 臂 | 最终共同 U | 相对同初态改善 | 最终图像 MSE | 最终语音 MSE |
|---|---:|---:|---:|---:|
| original_mean | -0.277129476876 | 3.090479721e-4 | 0.064447551738 | 0.000752210832 |
| original_ndu | -0.277129919483 | 3.086053651e-4 | 0.064448470267 | 0.000752214748 |
| context_mean | -0.278047655408 | 1.899862247e-2 | 0.066130376556 | 0.001119919936 |
| context_ndu | -0.278050551179 | 1.899572669e-2 | 0.066136271160 | 0.001119951318 |

Original 的测试语音 MSE 从 0.00023034214739253136 上升到约 0.00075221；验证语音也从 0.00037239308774690354 上升到约 0.00089734。其图像改善足以让固定混合共同 U 上升，但不能据此称每一模态都改善。

Context 的测试语音从约 0.01694 大幅下降到约 0.00112，图像也改善；最终仍差于 original。新增 context 路径的随机初始化改变了起点，不能把较大的“相对初态改善”直接解释成架构更优。

### 3.4 所有预声明的跨臂差值

下表按“左臂减右臂”。U 差为负是不利结果；MSE 差为正是不利结果。

| 对比 | split | 共同 U 差 | 图像 MSE 差 | 语音 MSE 差 |
|---|---|---:|---:|---:|
| original_ndu − original_mean | validation | -1.637312972e-6 | 3.337184155e-6 | 4.086985662e-9 |
| original_ndu − original_mean | test | -4.426070531e-7 | 9.185286985e-7 | 3.916725018e-9 |
| context_ndu − context_mean | validation | -9.434151309e-6 | 1.918739409e-5 | 5.006843217e-9 |
| context_ndu − context_mean | test | -2.895770840e-6 | 5.894603873e-6 | 3.138216160e-8 |
| context_mean − original_mean | validation | -1.180265924e-3 | 2.223888374e-3 | 3.533583515e-4 |
| context_mean − original_mean | test | -9.181785321e-4 | 1.682824818e-3 | 3.677091040e-4 |
| context_ndu − original_ndu | validation | -1.188062762e-3 | 2.239738584e-3 | 3.533592713e-4 |
| context_ndu − original_ndu | test | -9.206316958e-4 | 1.687800893e-3 | 3.677365695e-4 |

这些差值来自单次固定配置，并非显著性检验。没有因差值小而改成“等效”，也没有用功能 PASS 覆盖质量差异。

### 3.5 全部公开基线

训练均值图像和训练均值语音只从这 64 例训练子集拟合；silence 为零波形，均无神经网络调用。

| split | 基线 | 共同 U | 图像 MSE | 语音 MSE |
|---|---|---:|---:|---:|
| train | mean_image_silence | -0.290055015668 | 0.088609133714 | 0.004929705530 |
| train | mean_image_mean_speech | -0.290037123915 | 0.088609133714 | 0.004856520916 |
| validation | mean_image_silence | -0.289712989189 | 0.090210654689 | 0.000306504550 |
| validation | mean_image_mean_speech | -0.289734331663 | 0.090210654689 | 0.000393854248 |
| test | mean_image_silence | -0.288694703985 | 0.088208860048 | 0.000162656508 |
| test | mean_image_mean_speech | -0.288715921467 | 0.088208860048 | 0.000249486670 |

四个模型的图像 MSE 都好于相应训练均值图像；全部语音终态 MSE 都差于静音和训练均值语音。Test silence MSE 是 0.0001626565077991375，训练均值语音是 0.0002494866699258588。共同 U 优于“均值图像 + 静音”的组合，不能改写成语音网络优于静音。原 target-copy 参照的 MSE 为零、无神经网络瓶颈；它是直接复制目标的上界参照，不能算作已训练模型性能。

## 4. 实际付费工作与取证

| 臂 | 接受更新 | 实际试探 / 拒绝 | B8 预测完成 | 模型反传完成 | 前向 dense MAC |
|---|---:|---:|---:|---:|---:|
| original_mean | 6 | 25 / 19 | 656 | 96 | 3249897472 |
| original_ndu | 6 | 25 / 19 | 656 | 96 | 3249897472 |
| context_mean | 6 | 11 / 5 | 432 | 96 | 2302967808 |
| context_ndu | 6 | 11 / 5 | 432 | 96 | 2302967808 |

原结构两臂各次试探数为 [5,4,4,4,4,4]；Context 两臂为 [1,1,2,2,2,3]。合计 72 次候选试探，其中 48 次被拒绝且全部保留在原事件流中。Context 总工作较低来自该次固定回溯的试探数较少，不意味着它单次前向更便宜：每图像原模型/context 为 312832/341504 MAC，每语音为 925696/991232 MAC。

全四臂实际计量：2176 次 B8 预测、384 次模型反传、11105730560 dense MAC、1601536 block events、339804160 逻辑输出 Tensor 字节；135 次标量前向、28 次隐式反传、10800 次固定二分迭代，native 调用为零。MAC 只统计冻结声明的稠密前向矩阵乘法，不含非线性、scan、反向、文件 I/O 或完整硬件工作量；反向另计次数，墙钟另列。

内部 active computation 为 87.59366404698812 s，写 RESULT 前 scientific time 为 87.60708648299624 s。独立科学树 supervision 为 88.87365903200407 s，driver 记录的 supervision-inclusive 为 88.94445125899801 s，receipt 前 driver 合计 89.04897050499858 s。没有把日志状态轮询跨度当计算墙钟。

实际环境为 ROG 上原只读 Python3.12.3 / Torch2.9.1+cpu，CPU affinity [0]，Torch threads1 / interop1，逐进程 AS16GiB；H 请求 memory2GiB。原回执实际观测到本任务 cgroup memory.max=2147483648 与 own PID 在其中。该观测和请求分列，AS 不代表 aggregate RAM，全程峰值也不由这次快照推定。540s 整科学树门满足，退出后 subreaper 确认 ECHILD，随后才进行原件哈希与归档，无存活后代、无自动重试。2.14 迁移没有执行，本实际不是云端训练成功。

28 个最终保留 PT 共 58560344 B，只留私有目录。累计私有版本写入为 263966276 B；CURRENT、GRADIENT_POINT、GRADIENT 的旧版本可能已被同名替换，其公开身份历史不等于保留了全部旧 PT。最后 GRADIENT_POINT/GRADIENT 对应最后一次更新的提案前点；不应和接受后的 CURRENT 参数混为同一梯度点。包含公开日志的 physical evidence bytes written 是 272035856 B，和最终保留字节不同。

95 个公共 ZIP 成员、42 个私有成员（28 PT + 14 输入）及完整分卷已由原收取与 V1 审计核对。原 public ZIP 1111164 B、private ZIP 58112108 B；29 件用户交付包括 manifest，共 59275310 B。预声明用户上限 88MiB，另外保守预留平台两件最多 8MiB，合并上界不超过 96MiB。分卷与 unused 空 ZIP 是运输容器，不是额外科学结果。外部交付 acknowledgement 没有被本读报擅自确认为 true。

## 5. 独立审计的覆盖、时序与当前补充门

原 V1 只读审计 H1a2c5408a67-49c7-1d279 权威 succeeded/0，208966/208966 检查通过。它核对原 33 科学源、52 包项、14 输入前后身份，完整事件流、全部四臂轨迹和基线、计量、保留版本身份、原 ZIP 与分卷。它只按字节和 CRC 读取私有归档，没有反序列化 PT 或独立重算私有梯度。公共算术是原件一致性诊断，不是完整 outward rounding 证明。

V1 获批执行与独立源审交错后，补充发现三处连接尚需单独加强：标量记录到 trial/RESULT；重放反传世代到同次完整首遍世代；preflight 公开 alpha/value 到解析质量公式。该发现不是“实际输出错误”，也不撤销或重写已完成 V1。根审明确另做小型补充，不再重跑全审计。

本读报冻结时，补充候选位于 global_ndu_training_actual_crosslink_source_v1，freeze 为 931f23bb020bc6a0e770b38472c8e1e53e5c04ef06873a2fa9e06a3c076bcb6c，状态 SOURCE ONLY，尚不能记为已经通过。它只读原事件/RESULT/已固定 V1 身份，不读私有 PT、不算根；后续授权执行结果应另留附录，不能回写本时序。

首次 collector 猜错 private_inputs 路径的操作失败也保留在 collection_review_v1。V2 collector 按原 scientific argv 取真实 private_inputs 后成功，未改科学源码、原始结果或重跑训练。这里不把收取脚本失败写成科学训练失败，也不删除该失败记录。

## 6. 对原研究目标的实际含义

本轮闭合了一个有限但真实的训练连接：既有 HCSN 内容模型的真实自然数据误差进入同一个明确有限 law，完整 law 的 cotangent 经相同参数世代重放回传，确实产生并保留参数更新。它仍是两组独立任务数据、固定单层内容效用、六步受限优化。

本轮没有建立四模态共同语义收益，没有证明非零条件联合风险模型已经校准，没有证明端到端输入到初态训练解决长序列弱梯度，也没有证明输出组合动态策略和模型权重已经联合全局最优。原先 speech initial-only 长序列弱信号失败、图像/语音重建质量及 MLP 成本对照都继续成立。下一方法变化必须以这些不利证据为起点另行冻结，不能把本功能 PASS 当作剩余 blocker 全部闭合。

## 7. 可核原件

- 原结果：execution/global_ndu_training_actual_rog_v1/global_ndu_training_work/results/RESULT.json，391831 B，SHA256 d0ee406e8cf6815687c17364471b66a2acc812c700e134a5f590fa4dcb9dc080。
- 原 RUN：同 work/RUN_RECEIPT.json，38034 B，fc0d7dbb75f0c56052845ca21217a05482121b974facf20ebf66a82fc9c8ea5f。
- ROG 原回执：actual 根 ROG_RUN_RECEIPT.json，5588 B，80d2cf39a951685eef9ce096f7c435fe7bea84ee52a462747cddab63f23584f4。
- V1 独审：execution/global_ndu_training_readonly_audit_v1/results/REVIEW.json，123366 B，20dde423da6c2ad61d002ba5e8fb5e7e14e05203de21a2101e2b9ff096f32f51。
- Reader 源审：general_solver_reviews_v1/global_ndu_training_reader_source_v1/INDEPENDENT_SOURCE_REVIEW_V1.json，15577 B，c879c82f0a8e08f2bcbba3a7002a66d2d922d9e5480346f6ef577299d6f20fd1。
- 科学冻结：global_ndu_training_round_source_v2/SOURCE_FREEZE_V2.json，8463 B，d2a7ff63d64b1184e15fad59d71b2a96d658e7f37b09f172960c6584fad18cee。

这些路径相对于 ROG continuation-20261229。发布时保留单份科学源与原件映射，私有输入、权重、PT、原始秘密字段不进 Git。
