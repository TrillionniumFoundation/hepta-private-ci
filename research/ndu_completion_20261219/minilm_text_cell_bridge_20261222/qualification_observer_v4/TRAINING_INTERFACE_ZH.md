# 已有真实训练接口与 384 维 downstream 缺口

## 已读来源

| 来源 | 固定 blob | 本次使用范围 |
|---|---|---|
| v6 train_router.py | f3d971516a966c0edd5c3870353d83f01e52b793 | 完整训练/选择/保存控制流 |
| v6/router.py | c29103b3c3897c8f1e80b4d63dad48f1b04f862d | 真 MiniLM/lexical 特征与实际 classifier artifact 接口 |
| v6/training_language.py | afa3b69258f0d3f2710c04774569659df18939be | corpus/split/negative-group 函数；不扩大为逐条语言模板独立语义审阅 |
| 实际 routing-training JSON | 554811c9cbeee57d04571415fd311866a17786b2 | 416 train / 102 selection、各 base 身份、120 fits、已披露局限 |
| 原 sequence reader fixture producer | 6082e934ac4377773f6ad574ce5b0797493bf358 | actual `hepta.sequence-reader.head.v1` 字段及原 provider bind |
| 冻结 MiniLM bridge | 65b8b62099a644c2040b3a7075100862d0eca23b | 全384保留、原 head 维度/身份门、Cell 与 completion |

## 已存在的训练内容

原 v6 trainer 调用 `corpus("train")` 和 `corpus("selection")`，先拒绝 literal text overlap；冻结真实 MiniLM base，只拟合 logistic coefficients 和可选词法特征。完整训练记录给出 train SHA `b10505af1b48e29bc98b9a6b33cec4f235b1d947d294ce00e1c16abd1f319c59` 与 selection SHA `d8bf1213d10d17c346a80402ebeb941298ab79acbefa99ce31533a1f41913e1f`，作者为 training assistant。该原件的 held_read=false 只限定这次训练，不是所有后续历史都未暴露的证明。

目标为 current/history/semantic/procedure/change/apply 六种 memory operation 加 reject。原代码已有 semantic、hybrid、lexical 以及 split-negative 变体；semantic dense 部分是 384 维 F64。hybrid 还接字符 TF-IDF，不能静默截去词法维；split 先在更多类上计算再聚合，也不能把矩阵按七类硬改。

历史 5 seeds 各 24 fits，共120，选择结果全部是 multilingual base1 的 hybrid_split-c8。English base0 的真实 digest 为 `8c9ab4a8c2402315d9720099f7e72559da6af12ea1440b030029ef3cd9ab75d2`；base1 为 `fe7932ac0aba4b1d9fe3edaea863b822b5c40922acab24ac56050e0b6ed7853d`。两者即使同为384维，也不是同一 tokenizer/model/profile。原记录明确 seeds 是确定性复核，语言 corpus 不独立，population risk 未认证。本次不重跑120 fits、不用这些已见 selection 分数声称新质量。

## 与现 Cell reader 的精确不兼容

现 reader artifact schema 是 `hepta.sequence-reader.head.v1`，除了完整 encoder/tokenizer/normalizer/quantization/preprocessing/adapter identities，还有 attention=causal、query_q24/key_q24/value_q24/local_q24 四个 width 维整数向量及 bias_q24。其实际加载器和 provider 逐个核 width 和绑定。协议用例构造的384向量只是定值 fixture；错误64维明确拒绝。

现 Router 保存的是 `hepta.memory.v6.router.v1` 的 F64 分类 coefficients/intercepts、词法词表（若选用）、类别与阈值 metadata。没有证据证明任何已保存英语 semantic classifier 能被直接解释为上面的四向量 causal reader，更不能把 selected multilingual hybrid weights 当英语 reader。也没有现成证据表明任意384→64投影经过训练。两类 artifact 的类型和数值合同必须保持分离。

## 最小诚实后继接口

1. **已支持的真实学习路径**：复用原 trainer/Router 对固定冻结英语 base 的 dense semantic 特征和真实 operation labels；显式固定所用既有 kind、C、train/calibration/held 数据身份及目标，再调用原 save/load。复核实际 classifier 的全 coefficients/intercepts/labels/thresholds 及 encoder digest。调用者需要 memory operation 时，可复用这个原分类输出接口；这不自动给出新 Cell causal-value head。
2. **若目标必须是 Cell reader / NDU contribution**：先给不可替代的监督目标合同。至少需要 feature identity、完整384输入字、目标的语义与单位、label/utility 的可观察时点、data-group 划分，以及 reader 的四向量参数化或显式另一个真实 typed head。仅有七分类类别不能确定 continuation Q、完整 future law 或 g/c。
3. 在监督合同齐备后，新增的最小代码应是训练目标 producer 和 exact typed artifact exporter，接原 LoadedSequenceHeadV1 / SequenceReaderProviderV1；不要复制 owner 或 currentness。应以真实训练后数值作为参数，保留 coefficient→Q24 的误差、溢出拒绝及完整来源；训练和 heldout验收要按所选 operator 重新定义。
4. 语义 completion 还需任务专用真实 driver/validator。当前 uppercase UTF8 fixture 只证明 completion 绑定；训练分类器或 value head 不会凭空产生文本 decoder。
5. 验收先后：本包 build8 + ORT4 + realCell1 → 监督数据/参数化准入 → 单次冻结训练/原 artifact 导出 → exact load/identity/数值对照 → 保留独立任务测试和失败。最后才谈真实任务 utility、closed-loop NDU 或部署质量。

本包不提供新训练结果、伪造 head、自动 hyperparameter 搜索或新数据划分。当前可执行资格证明和后续语义学习是两个明确阶段。
