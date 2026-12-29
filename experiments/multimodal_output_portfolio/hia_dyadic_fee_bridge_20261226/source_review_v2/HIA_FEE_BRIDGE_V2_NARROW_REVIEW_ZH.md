# HIA fee bridge v2 定点独审

结论：在本收据明确的静态范围内未发现新的确定阻断。该结论不是 host50、fresh5 或 native28 的运行结果，也不是执行授权。

## 旧缺口与最小修补

旧 v1 的 save() 在已完成的返回原件保存前检查期限，可能丢掉实际已付的 exp 前缀。v1 原候选和 HOLD 收据保持。v2 对 qualifier 的完整逐字差分仅移除这一次 check() 并加入说明。start、exp 和 prepare 的计算入场期限门继续存在。新 ExactRecords.retain 同样不在返回保存前查期限。

真实写入使用已发布 raw_write：完整 os.write 循环、fsync、原字读回。短写继续写，非正进展失败；失败不当完整。操作返回、原件保存、对照完成分别计数；异常后各封口独立尝试。该顺序不承诺操作系统 I/O 总能成功。

## 数学与实际来源链

此前完整数学审读保持：eta4、cost[0,1]、U/2^128<55、fn<=56320、child ceil / parent floor、d<=256、u64 产品范围。13 个继承成员与 v1 原字相同。十个旧 helper/overlay 与固定原 manifest 身份一致。

新调用链为本次 assemble → emit → compile（内部另一次 emit）→ 对实际 supplied object/final ELF 的独立五义务证明 → 原 sealed_load → 新 memfd/live binding → 28 个真实 entry 调用。item.proof 是本次 prove 的实际返回；ORIGINAL_GATE_PROOF 不作为加载授权。仅校对 arbitrary complete_proof 字段不构成 fresh，当前新 wrapper 的直接调用链补足这一点。

host50 必须先通过。28 个 native 请求复用已保存的正例量化输入，不重算 exp，也不调用旧35/1152/语义 mutant 矩阵。344 typed records 与63 named Store calls 是逐控制流核对的成功计划，不是已观察执行数。

## 成功门与审阅界限

已全文读六个新增执行/记录模块、修改后的 qualifier、原 admission/retention/runtime/loaded-proof 相关 helper，及协议与容量文稿。40 文件包、39 source-manifest 成员、25 executor 引用已逐 SHA 和长度核对。未重新逐行证明两份原 ISA overlay；其原字绑定和此前审读范围明确分开。

outer 除 RESULT 外还要求真实 child exit0、PROCESS、所有 finalization errors 为空、来源/环境/实际 Git publication/job 全绑定、完整成员清单和全 archive 校验。未知或失败仍保持原状态。源静态审不能预先保证 CPU/wall 或文件系统完成。

本 profile 的 n/d 仍须是真实可见 successor law。概率压缩、真实 child bound、parent promise 身份不在本次底层门自身认证范围。0 是未证明保守门，不能判原问题不可行；1 的实数推论仍依赖这些外部语义。任意 F64 p 的风险上界接口将另立源，不修改本轮50/28。

本次仅 Git 读取、原字比较和元数据哈希：0 AST、0 import、0 exp、0 SMT、0 native、0 模型/银行、0 ROG、0 refs。
