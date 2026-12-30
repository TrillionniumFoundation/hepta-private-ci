# 原 target_write：公开执行范围与缺失闭环

## 固定来源

来源是私有 TrillionniumFoundation/hepta-papers @35e289d32e4ab029975ab1319e954982c2c2f8c4，路径 research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write。其科学源码冻结指向同仓 f48f43e22282303a701be079b75b909efba4e686。原始源码、准备日志、输入路径和完整内部清单不进入公开仓库。[冻结][F]

此公开投影只保留必要范围及哈希，既未运行原任务，也未查询官方同身份请求的现时状态。固定 Git 快照中有 source/launch 准备，不能据此断言官方任务从未启动。

## 原协议确实规定了什么

使用保存的8个目标 hidden rows、32个保护 hidden rows与96维保护核；隐藏维128。两种固定方法 minimum_score 与 centered_target_lift 各构造一次，margin=1.0002，写入两个 F32 head。计划10个合成测试、16项真实数学/存储检查、27个F32线性head batch；这些是预期计数，不是本审计实测。[协议][P]、[审阅][R]

**backbone forward=0、holdout read=0、optimizer/autograd=0。** 原 runner 明确不执行 fresh greedy model decode。27次线性head batch不能改记为27次完整模型forward。

原八项检查包括目标秩/正交性、F64指定score和保护残差、F64/F32 margin、F32保护logit差及argmax保持。实际F32门采用 target margin≥1、保护最大logit差≤2e-4、保护argmax变化0。候选先保存再回读。

**原预算 within 不属于八项 pass 条件。** 预算关系、fit mean/CVaR/KL 另列诊断；没有独立新heldout，质量准入仍拒绝。数学/存储pass不能替代预算或质量pass。[runner][RUN]

## 必要可核身份

| 对象 | SHA256 |
|---|---|
| 六件科学源码冻结 | cc911a2db951c2781777497fbd0e435eeae550695f21cbb730018e337582efa3 |
| 云 wrapper | c6066c3ae6bf4fe6663c2d01e91bb0438ab3c3d03e7f4cbfff45a888d8820f30 |
| 原 PROTOCOL.json | 66c4cb247edc787a25eeb331c59df9acd36b3cd864122e94d8c6c68e9f6df359 |
| 原公开 model.safetensors（28,143,920 bytes） | 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1 |
| Parent F32 head 原始字段 | c462f2f38e71d0502104e52dfe9e51313b3d049e4801149f6105468941be1ed6 |
| 内部完整执行清单 | 25b4091f231ccad51535878792afa2eb7677d336ab8d0ec0acf04f1b76a8c0d4 |

本审计对六件科学源、freeze和wrapper的已有原字节绑定检查通过；没有把“输入SHA写在原协议里”描述为本轮重新读取全部模型/观测输入。旧保存观测文件的完整身份留私有执行清单。

原记录绑定公开 EleutherAI/pythia-14m，revision=f1545025bb394553a7f4e547db0874886f05ef9c。旧协议仅提取head，不需要构建Transformer/tokenizer；完整解码必须另外绑定 config、tokenizer、代码/软件版本和EOS行为，不能只给模型文件SHA。[原公开模型记录][M]

## 后续执行应怎样计数

继续旧保存观测研究，需先核官方同身份已有任务、恢复确切输入、原源码和资源资格，按旧定义执行后取回全部成功/失败记录。旧云路径是否还存在须内部核查，不在此公开其地址。静态ready不等于运行ACK。

若目标是完成prompt到整段答案的实际闭环，应另立公开小规模协议：预声明4个prompt及短target、32个保护prefix；固定untied backbone、eager CPU、use_cache=False、无采样/无logit processor；一个F32候选保存后，逐token自由回放并记录完整EOS/停止语义。前向计数由真实token化长度决定，不能继续填0。已有R17 greedy归纳可复用，故这是新实现验证，不是新定理。[已有定理][T]

这种有限回放即使成功，也不追销旧请求身份，不关闭未知全部权重辨识、未见泛化质量或去中心化效率。

[F]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write/launch_v1/SOURCE_FREEZE.json
[P]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write/source_v1/PROTOCOL.json
[R]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write/source_v1/RUNTIME_STATIC_REVIEW.json
[RUN]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write/source_v1/run_target_write.py
[T]: https://github.com/TrillionniumFoundation/hepta-papers/blob/35e289d32e4ab029975ab1319e954982c2c2f8c4/research/pft_fbsde_hepta/r17_risk_boundary_20261228/target_write/source_v1/DIRECT_TARGET_WRITE_ZH.md
[M]: https://github.com/TrillionniumFoundation/hepta-papers/blob/069256a6a7e427d0cf89558fee4b64d45abd376c/papers/LLM_theory/submissions_20261219/reproducibility/native_memory_extension_20261219/README_PUBLIC.md
