# main 固定增量审计：fc449899 → ecbec8d2

## 结论和覆盖边界

本次完整增量为 **3 次线性提交、6 个新增文件、3 个新增目录、75,627 UTF-8 字节**。全部新增项位于一个研究文稿目录，没有修改或删除既有文件，没有 mode/type 变更，没有新增可执行实现。六件文档/JSON 已全文阅读。

新增内容推进真实生成分布约束下的训练和改进判据，补明延迟标签的分析过滤族、预测叶值范围和整轮共同覆盖。它没有实现或运行新的 encoder、Hepta neuron/cell、NDU trainer、output portfolio、Agentd 或 HIA 路径。本审计核理论进度与实现关系，不重复另一独立数学 peer 的完整证明，不把纸面 PASS 当成实际训练通过。结论只绑定本次固定截止，旧 fc449 审计保留。

## 1. 全树差异的证据

| 提交 | 根 tree |
|---|---|
| fc44989916a2832869db235845924ad403825b2d | 3761e64f103152d267521914e425b8270e01a65c |
| 12a07e3dd25872755adca30ee4a8cad081e446dd | 51f7f5554c9d332ae09ff1edd5c9dfbf7d29bac8 |
| f88d01d294482d3c8b238d22170d833c30edaf88 | b09a4b372bd461dec5565a0e38d1aa1b74ef5eed |
| ecbec8d2b56780f706d6e0d5b44fc528086f6700 | 6f4da34c15b1275e89e46c18b99150fa15441845 |

四份完整 commit 确认 fc449→12a07→f88d→ecbec 的唯一父链，各步新增文件数为 2、3、1。不是仅根据最终差异猜测线性历史。来源：[commit/root tree 原封套](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/145760beb0ba1d092d4c5c3b9c1ff70e324cc3da)。

本轮读取 **19 个唯一、完整、非递归 direct tree**，全部 truncated=false。每步在根比较 56 项（55 未变）、research 比较 173 项（172 未变）、continuation 比较原 60 项（60 全同），只展开新增 theory_drafts_v1，再完整展开 law 目录和 history。完整 sibling 描述保留 path/type/mode/Git SHA/可用 size。未变子树身份固定其全部后代，证明全仓差异未越出此目录；不等于重新全文阅读了全仓。

完整逐提交和总差异见 [CHANGE_MAP.json](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/2d77ac062c8379855935caec7888b1ed98583e4a)；[research/continuation 原封套](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/64427c4dd54f4672522fdbb506c276089cb8a6b5) 与 [新子树原封套](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/fb0e00e6514b3bf7c6b5dc3f979c09575d13670d) 均完整保存。

旧完整库存为 39,818 非根路径：34,361 blob、5,457 tree。精确 +6 blob/+3 tree 得 **39,827 = 34,367 blob + 5,460 tree**。此数是旧完整库存加本次完整增量，不冒称新执行一次全仓递归查询。

## 2. 六份完整语义读集

共同前缀是 research/ndu_portfolio_continuation_20261229/theory_drafts_v1/law_constrained_ndu_training_v2/，全部 mode=100644。

| 文件 | 字节 | Git blob |
|---|---:|---|
| BASIS_REFERENCE.json | 4020 | [607992b9a64ac2ee09716fe9075f77f43d2e1360](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/607992b9a64ac2ee09716fe9075f77f43d2e1360) |
| INDEPENDENT_MATHEMATICAL_REVIEW_V2.json | 22917 | [59230369ec0fe9c7f09d8d6877f21c69de7022f6](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/59230369ec0fe9c7f09d8d6877f21c69de7022f6) |
| LAW_CONSTRAINED_NDU_TRAINING_V2_ZH.md | 22808 | [ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/ae2c7420ad67ad4a83b8a425f5cb4f118e1e786e) |
| README.md | 3824 | [359f4335e98ef255d82d758e4f4bad3f5cd0d00e](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/359f4335e98ef255d82d758e4f4bad3f5cd0d00e) |
| REVISION_V2.json | 3106 | [fde0eb5b02a2074e18c688be8e8d2efe6ba80319](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/fde0eb5b02a2074e18c688be8e8d2efe6ba80319) |
| history/LAW_CONSTRAINED_NDU_TRAINING_V1_ZH.md | 18952 | [71827fa76b313720e1640520656aa95a8b8f0ee4](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/71827fa76b313720e1640520656aa95a8b8f0ee4) |

完整原文返回与树中长度关联保存在 [GIT_SIX_FILE_ORIGINALS.json](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/628439dada8e9e31ede3ba70d5ab9422ccfc56f1)。引用的外部论文、前置四理论正文和原本地 14 件包不计本轮新全文审阅；原 14 件包不可访问的限制在新 README/REVISION 中仍明确保留。

## 3. 方法推进及适用限制

V2 分开物理生成器/encoder/HCSN/decoder 配置诱导的 P_theta、预测器 Q_phi、完整可观察历史策略 pi。Q 更乐观，可以在物理生成过程未变时提高预测 NDU；有限权重的对数损失也不自动使联合最优预测等于真实条件律。共享权重实现不消除三个统计对象的区别。（V2 §1–2。）

文中使用显式 clip 到 [-M,0] 的均值/正则方差与隐式 logcosh 算子，假设 M>0、rho>lambda>=0、beta>=0、beta*M<=1、完整费用非负。该 clip 属于目标定义；不得与未截断效用、cubic paid J、其他 G+ 或不同费用/时钟的 HIA profile 混用。

R1 修复完整分析过滤族：它包含过去已实现但尚未揭示的真实标签；控制器可见信息是子集。采样选择可预测，固定行条件律相对完整分析信息成立。只对“已看见的标签”条件均值不变不足。第 n 次访问可能永不发生，证明保留其有限发生事件。部署 actor 未获准读取隐藏标签。

R2 要求预测终端先投影到 [-M,0]；内部节点 clip 无法补救盒外叶值的 Lipschitz 失效。R3 明确共同预算覆盖本轮旧/新 generation、历史/动作/结果行，后选策略可能使用的动作行须已被覆盖。R3 是范围澄清，不将原稿“2 项阻断”改写成 3 项。原 24 项纸面通过和 V2 的 16 项修订检查不是新数值案例。（REVISION、peer 原文。）

确认抽样、未决结果、未知是否发生抽样是不同状态。缺失结果保留全部补全，不对已收回结果重归一；同 capture 多读不自动成为独立样本。Q 位于半径 epsilon 的置信集合时，通用实际误差为 min(1,2*epsilon+未决质量)，不能偷用一个 epsilon。共同有效覆盖事件上，完整新策略 L_new>U_old 给真实严格改进的充分条件；点预测增益须超过双方误差。更换 encoder/checkpoint 后，旧固定行证据需要重新核适用性或另证传输界。（V2 §3–10、peer accepted_proof_scope/limitations。）

六件没有实现新的采样账本、向外概率半径、完整费用 evaluator、全策略区间备份或权重更新。README 的当前 PASS_MATHEMATICAL_SOURCE_WITH_SCOPE 与正文 DRAFT_REVIEW_REQUIRED 是审阅前后原件分开留存；旧稿反例和阻断仍在。

## 4. 既有实现与 canonical 227 的状态

| 实现范围 | 旧新均相同的 tree SHA |
|---|---|
| codex-rs | 899b9ba2c526fecd19c99c462736d79f7cbf3166 |
| experiments | cec5343fc5f6b7c793aacf3e5390a969c704d967 |
| tools | 1a0821e1fa4756331d2f138b7d9b5270e80d8127 |
| continuation/natural_inputs | 4a878346371c28623c2c5a5d9718812e651c8712 |

本增量没有改变 encoder→neuron/cell→NDU→portfolio→HIA/runtime 正式调用路径，没有加入 ordinary Agentd 默认接入，也没有把 opt-in owner 变成已执行部署。旧审计记录的有限 24 次更新/384 次反传、语音不利结果及失败原件未被此 delta 改写；本轮没有重跑或逐条重新验收旧实验。

新增文稿保留 silence baseline 更优、成对全模态总体不足、B07 同 capture 多读不能算独立抽样的边界。固定 fixture 通过不等于真实全模态模型、自然分布校准或总体收益已成立。

从固定 research 提交 f2e1a33219bde7a7f3c988ddbda7807435cea2ea 取回完整 RESTORATION_MAP：227 条唯一 canonical_path 与 snapshot tree a718c596e5143de2c4c42307645efdb8edf16b27 中 227 blob 的 mode/SHA 逐项匹配，source_path 也匹配快照前缀。目标路径为 experiments 3、tools 2、continuation/natural_inputs 222，全由上表未变子树覆盖；目标及快照路径与新增 theory_drafts_v1 交集为空。

所以旧 fc449 的 **53 同字 / 174 缺路径 / 0 不同字** 在 ecbec 保持。这是“本次完整 227 映射 + 本次未变子树 + 旧逐项结果”的继承证明，不冒称本轮重新查询了 main 的 227 叶路径。RESTORATION_MAP 的 133 已同字/94 新补入描述 research 分支恢复，不是 main 的统计。完整映射及原 Git 封套见 [CANONICAL_MAPPING_GIT_ORIGINALS.json](https://api.github.com/repos/TrillionniumFoundation/hepta-private-ci/git/blobs/d19f6494a01e8365f5e006d5441c595a1f9919a1)。本轮未修改 research 恢复分支或 canonical owner 原件。

## 5. 可实现的下一步和未执行范围

下一实现应固定 generation/checkpoint、历史/全部动作行、联合结果 schema、时钟、费用和抽样单位；分开 controller 可见信息与分析过滤族。原件账本记录确认采样、全部未决标签和未知成员资格，同时覆盖旧新候选与可后选策略的行。独立给出向外概率半径、费用及投影后终端区间，分别绑定物理 P 与预测 Q。用部署策略自己的 children 形成可行 lower；需要旧策略或最优 upper 时声明正确的完整动作/策略集合，再保存共同覆盖预算和严格改进门。实际接入还需新模型 generation、opt-in owner 与完整 source/input/normal/ACK 证据。

这是从新增正文可以拆分的工程接口，不是本轮已实现的模块。动态控制合同由另一代理处理，本文不预填其资格。

本轮只做 Git GET、JSON/文本长度/树关系元数据核验，以及获准 create_blob/fetch_blob。没有本地命令、H、项目/数学函数、模型、求根、训练或测试；没有 create_tree/commit/ref/PR。Git 对象 SHA 不冒充新计算的 SHA256。

函数运行时曾替换；原内存失去后按固定对象重新读取并及时分件保存，未假称恢复旧缓存。4 commit、19 direct tree、6 全文和 227 映射原始 content text 均保留。新 blob 全部完整 GET 与提交文本逐字相等。本地目录未写入，本文文件名为建议发布名，root 负责组树提交。

结论：固定全仓增量及六文件全文范围闭合，无本次来源/类型 must-fix；实现和 actual 状态未因文稿通过而升级。新增定理完整数学批准仅引用其独立 peer，外部数据、向外数值实现及部署执行仍需各自验收。
