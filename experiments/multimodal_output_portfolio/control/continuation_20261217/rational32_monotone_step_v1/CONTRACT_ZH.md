# Rational32 monotone local shadow：冻结实现合同

1. 独立新 Rust 接口准备态，基线 c55ae4afb97681fba69ea9114c91cb8082e2d5ed；不修改旧 Signed32 Q32、monotone、affine、owner/生产路由。无编译、Rust测试、fmt、AST、H、CI、模型、solver或ref写入；ROOT唯一apply/launcher。
2. 新core 3710af4a00da94ec6e82fb9f435cf82a7f3f44fc，226行；新tests a4bb1d4f36a354197a411caf0ece7c8022fd5c4e，383行。lib前像d6da3ee19166cb794c66d77e8871badb8f54ed11只加private mod和5个显式pub use，后像27c37e40095a78304653b75ba5ccb355280d40c6；两唯一替换正反d107202076e8e52402f882f5cf49d438bf1318d6。两新路径normal404。
3. 每行D:u128在1..=2^96；父、每原atom子承诺a:i128在[-D,D]，表达a/D。32个D在一个请求内共同使用并逐个绑定identity。Rust整数保持lossless，没有新增serde/JSON/base64/float transport。
4. semantics digest只绑定声明的有序行、原有理κ、单位、scope和settlement；公开信息digest/全部successor bytes也入input。caller须提供真实语义；本模块不读取、舍入、重设实际32κ，不证明terminal truth或observability。
5. 第一条实际求值为原evaluate_monotone_yz_step_shadow_v1。其错误原样包为Step，成功receipt完整嵌入。无另一套概率/moment/fee解析，无修改native输入。native128atoms、dim1..4、history4096、所有费用及域/错误优先级保留；u32概率不能表示负数，超S由native拒绝。
6. native成功后，successors数量须等于原atoms；其history先len+checked_add总界4096，再借用BTreeMap比较。wrapper不clone输入，native原有受限normalization clone不变。
7. D先验界再转i128；父子分子用范围比较，不对i128::MIN求abs/负值。atom_id逐位置核同，含μ=0。checked E=Σp*a、N=E−65536*b；|E|及部分和≤2^112，|N|≤2^113；准确u128分母65536D≤2^112。N<0拒绝，无舍入或容差。
8. receipt逐行返回E/N/65536D。不能把E/65536舍回D格。每D/父子分子原字入input；结果分母/E/N另入evidence。不同D即不同input，即使表示同一个有理数。
9. 同公开successor须32分子和原continuation相同；在right_fee调整前比较。已知hidden right fee可以不同，net continuation相等不能替代原值相等。μ>0、Γ=0仍完整进入physical承诺；μ=0的unknown/pending费用照native先拒绝。
10. 外层DENY_ALL；原native值/RHS/Z/remainder/iterations/digests/authority和四项unknown error None全部保留。无额外物理审计步、策略选择、Bellman求解、共享NN拼接或owner效果。
11. wrapper最多128×32个子项、32父项。identity序列request≤75444B、evidence=1649B；这是序列长度，不是allocator/RSS或未来CI时间保证。native预算原样。两新小模块合609行、lib加6行，共615行，低于800，单模块各低于500。
12. 根AGENTS faa57cc0db48123e1011f1eb47692cd3bbbcfc3a已全文读；3层nested规则normal404。private module/显式导出/独立tests/pretty_assertions/参数名注释遵循规则。ROOT本轮禁执行优先于一般AGENTS自动fmt/test建议，后续统一工程门由ROOT派发。
13. 数学及有限LCM域沿23f6b02c26a1e19d2eb954033ecfea06e9254572，实际报告fd37e482bc99979383e3c9676fb6a8616d2e38c3；已有独立数学/数据peer07292b446b1a4f02a64a59491da9c6bf564c9837不覆盖本新Rust源码。固定D不自动覆盖任意平均、新posterior、连续概率或无限时域。
14. 62/75位fixture使用真实P06 image κ=49133810081/51137740800和677d audio slack=879073/91623172800000。只测参数精确表示，不执行实际训练树。父κ直接质量承诺与signed slack两种合法声明分别测试，不冒称terminal truth。
15. P06 image另从固定73叶按保存quality/count聚11组，count总1024、Σcount*signed_numerator=0。每组独立±1 fixture innovation分成22atom，保原physical质量边际且满足nativeΔ=1 moments；这不是原H2路径时钟。
16. 同P06 fixture精确通过新接口，而逐terminal signed向下Q32送旧接口要求PromiseDecrease(row1)。旧均值为−11008/2^48=−43/2^40。旧接口源完全不改；只展示有损嵌入不等价。
17. D=2^96极值涵盖全32行±2^112期望、2^113 margin及每行负margin；非法0/超cap/u128MAX和i128MIN拒绝。shape/history边界、aliases、μ0/Γ0、严格identity和输入不变均有待执行测试。
18. 36作者检查仅纯文本/字节/解析整数核，绝非Rust测试通过。所附fixture reader只读固定原XZ/ZIP，没加载科学源码；无new model或codec调用。
19. 已报告旧c55的194/55结果不覆盖新模块。新source应用、编译/测试、fmt后像仍待实际门。没有dependency/Cargo/Bazel数据include/CLI/wire schema改动，没有实验接受条件变更。

## 冻结十叶（尚未执行）

- rational32_preserves_native_receipt_input_and_unknown_errors
- rational32_embeds_actual_62_and_75_bit_training_grids
- rational32_preserves_actual_p06_image_tie_rejected_by_q32_floor
- rational32_zero_tilt_keeps_positive_physical_obligation
- rational32_public_aliases_use_original_continuation
- rational32_checks_all_rows_and_exact_2pow96_extremes
- rational32_does_not_round_expectation_back_to_the_row_grid
- rational32_rejects_shape_denominator_numerator_and_atom_mismatch
- rational32_keeps_native_error_priority_and_zero_mass_unknown_fees
- rational32_identity_binds_each_denominator_and_declared_public_data
