# 实际F32 tensor预览和host transaction接口要求

## 本轮真实载荷

全adapter为9,988字节，前8字节为header长度，JSON header为464字节；payload从472开始，含2379个小端F32词。两个本轮候选保留header和所有非A3字节。允许的A3为[1,768]，payload词[1610,2378)，file bytes[6912,9984)。完整来源、候选、header/payload哈希和精确changed-index列表见[candidate_metadata.json](candidate_metadata.json)。

## 需要的接口

1. **Tensor binding。** 输入应包含source全文件SHA、header SHA、dtype/endian、每个tensor的shape/data_offsets、允许坐标掩码、base/profile/calibrator身份和activation hook身份。不能仅传“2379个float”或一个未经验证的tensor名字。实际旧scorer_features位于LayerNorm前，而post_ln_z位于LayerNorm后。
2. **逐位预览。** Native接收source/candidate的u32载荷及显式mask；对全部2379词核验source快照CAS、候选有限性、授权范围及所有保护词。F32有限性可由exponent位检查；不必先把任意浮点值转成int。结果至少返回changed-bit-word计数、首个拒绝位置、保护词比较结果和候选身份绑定。
3. **有效模型预算。** HIA位级检查通过不等于满足LoRA预算。宿主或扩展native算子必须按固定slice与scale=1构造实际effective W，使用configured-parent参考、正确的F32构造语义及F64范数累计，检查每层0.005和全局0.0025。不能用source为球心，也不能以A/B因子范数代替BA后的有效权重范数。本轮两个大半径候选仅输出行这一项就必须拒绝生产准入。
4. **私有host事务。** 建议`preview(source_handle, expected_version, expected_source_sha, candidate_sha, manifest, private_destination)`；在同一source快照上核验，再写私有create-only暂存文件并验证完整candidate SHA。禁止把任意路径的写权限隐含进数值验证通过结果，也禁止直接覆盖live source。正式采用须另有明确准入与目标路径授权。
5. **恢复。** 逆向操作应从保存的原始字节或逐位旧值重建source并核验全文件SHA。不要通过浮点减法“撤销delta”，否则舍入和signed zero可能使恢复不精确。header、payload、保护tensor和完整文件都应恢复。
6. **回执分层。** 分别记录shape/finite/mask/CAS通过、预算通过、冻结样本前向一致性、质量验收和实际采用状态。当前实际候选可通过前三者的结构性检查，但预算拒绝；不能因为preview/rollback成功就写production_eligible=true。

## 本轮可复核目标

Direct候选SHA为e877c10853c07dd75aaa77b904c0ea2dc5a820ae6451aafaa29654dfba8c4dc4，677个词改变；CE为37e42e43330040a590598fff9ce530e1404496fdce584e559561b9ee7a8ce273，676词改变。两者期望恢复SHA均为94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。是否已由HIA执行，以原生代理的实际回执为准；本文件只定义本轮需要验证的真实载荷和接口边界。
