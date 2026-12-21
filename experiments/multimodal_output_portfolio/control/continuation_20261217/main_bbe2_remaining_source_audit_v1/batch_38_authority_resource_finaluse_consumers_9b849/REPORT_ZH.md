# Batch 38：真实数值head、资源账本、最终使用与类型绑定审阅

## 结论和范围

本批完成固定主线 `9b849ab60cb26677831b3fcac409317093e9585e` 上50个此前未记覆盖的完整文件：555,814字节、15,925行，其中49件位于Hepta目录。完整可见阅读139段；4个真实截断显示保留为零信用，并分别以140–143号完整段替代。没有根据Git抓取、目录计数或摘要给全文信用。

本批确认了一段真正的数值head forward消费者，发现一项可直接修复的checkpoint临时文件清理所有权问题、一项旧nonce源/测试与当前模块树不一致的维护问题，以及一项生成JavaScript数值profile查表的运行时合同差异。F38-01已附精确原件、最小postimage、patch和三项正常回归草稿。所有代码、测试和科学执行数均为零；补丁没有应用到共享工作树，也没有写ref。

截至作者冻结，收到的最后正式ROOT接受是B33：固定树1643 / DD25树1645。B34检查通过但尚无本代理收到的正式接受通知，不以进行中的验收增计。沿已冻结B34–B37候选1843加本批50，当前候选并集为1893，DD25同blob迁移候选1895。ROOT是唯一正式接受者。全仓12,636个blob仍有10,743个唯一原路径未列入该候选覆盖；全仓审计未完成。

## F38-01：按实际所有权清理checkpoint临时文件

原 `codex-rs/hepta-authbus/src/host.rs` Git `fe6c50a8f0922bd39340fe83d5c7ba36ea81ca46` 第549–600行中，创建、写、同步、rename和目录同步放在同一会失败closure。任意错误后原逻辑都remove临时路径。创建失败时当前尝试尚未拥有临时文件；rename成功后当前尝试又已经交出该名称。这两个阶段不能使用同一无条件cleanup。

最小修复把原create_new移到closure之前，成功后设ownership标记；rename成功即清除标记；最后释放文件，仅在错误且仍拥有临时文件时清理。序列化字节、owner/generation、mode0600、rename/fsync、原错误类型和恢复合同都不变。原权限/资格/UNKNOWN逻辑没有放宽，不添加重试。

候选postimage Git `48f087afdb301bbfd573cc6b82e8f5a69663ce6f`，22,149字节，SHA256 `bc644ebfe6bf6d2b4b015a772c6b28d30986562271acffc0deef507de7a152ba`。patch Git `67c565033c6acf30894ce8e34e8ccd54d8815fe6`。三个普通Unix回归草稿覆盖既存临时fixture保持、成功发布的精确payload/权限、普通rename错误的本次staging清理。未编译、未执行、不声称真实断电/fault-injection覆盖。完整理由见 `FIX_REVIEW_ZH.md`，原门见 `GATE_PLAN_ZH.md`。

## F38-02：80-byte旧nonce源不是当前生产路径

完整模块树确认：

- `hepta-contracts/src/lib.rs` Git `400b3d98a5090024765b264f2ecb765c98f84c8c` 第22–23行声明当前final_use/control。
- `final_use.rs` 第25–30行声明claim、controlled和store；第986–987行连到final_use_tests。
- `final_use_store.rs` Git `6515ffb33977160ba63dbceaa452cdca3fcbeb8b` 第29行定40字节，第303、330–342、371行读写 `authority.claims`；第530–531行连到current store tests。
- `final_use_tests.rs` 第864–912行是当前40-byte journal及部分record冷开拒绝回归。

另两件完整读过的 `final_use_nonce_log.rs`（Git `c48de06e77387a3cef9cdd71a85a144d035954de`）与 `final_use_nonce_tests.rs`（Git `5f13b950a423d421ff2d1220d9f5fa1af06fed69`）描述80-byte `authority.nonces`，但当前完整Rust模块树未引用。B38阅读过程中的早期逐文件说明保留为原观察，最终notes另加准确接线澄清，不重写历史进度。

这不构成“当前40-byte格式有缺陷”的证据。不要为了增加测试数量把旧模块接回；应将所需正常生命周期断言对照当前wired套件，再决定是否迁移断言或归档旧源。此批未改变格式、文件或测试接线，两个旧文件没有实际测试信用。

## F38-03：生成JavaScript查表需严格绑定声明集合

`hepta-types/bindings/generate_bindings.py` 第89–96行生成普通Object.fromEntries对象，再freeze；`numericProfile` 用下标与truthiness确认row。实际生成的JavaScript第8–15行相同。普通对象属性查找并不等于“只接受声明的own profile行”，而Python使用字典get；TypeScript的union也不能约束直接调用JavaScript的运行时输入。

这是一项普通typed-contract一致性缺口。最小修复设计是在generator及对应产物中加own-property membership判断，保持所有profile ID、scale、rounding、authority wire不变，并在既有JS verifier加入正常的声明/未声明名验收。当前 `verify_generated.py` 只验证Python，不能作为JS运行时合同已过的证据。此批仅交设计，未运行生成器或任何格式/负例代码。

## 对原全模态NDU目标有何实际贡献

`tools/hcsn/digital_read_followup_20261101/native/policy.rs`（Git `13f4836aa1f830326c13422ad734a16e06e1e90f`）确实读取数值权重并计算48→32tanh→7的FP64head。54–73行将三个终端值变换为0、1−2belief、2belief−1；136–204行是真实矩阵forward。输入为公开观测加cell/history；不是新文字/音频/图片/视频encoder调用。1700坐标、240updates等followup字段是输入metadata检查，不是本模块执行训练的证据。

AuthBus的host/store/quota/settlement/recovery与FinalUse的clock/frontier/lease/entry提供资源和当前owner的实际执行边界。可信时间可在操作最终失败时仍向前持久化，原测试明确要求这一点；不能套用“所有Err都回滚”修复。DispatchAttempted在恢复时转Indeterminate仍占quota，只有合格终态证据才结算。外置checkpoint先发布而DB未promote的相邻generation恢复也已在原函数中明确处理。这里没有对原未知远端任务进行任何状态重分类。

FinalUse的不可克隆token、短dispatch入口和active-effect guard均是实际消费者合同，但guard释放不等于远端effect停止；公开witness结构校验也不能重新生成执行权。qualification聚合器消费外部给定的rejected/digest字段，其三个fixture只验证聚合，不运行四个底层AuthBus场景。authority_bundle读取public bundle并构造已有H7/H89验证器，不载入数值权重，不自动完成AuthBus结算issuer的当前DB视图接线。

因此本批不把这些类型、协议或测试fixture计作全模态encoder→全局NDU→参数更新→checkpoint→冷加载的整体闭环。逐层映射和明确未证项见 `TRAINING_CONSUMER_CHAIN_ZH.md`。HIA没有新执行记录，也没有凭语言/数值profile存在宣称完整张量、梯度、utility/jump运算已经可用。

## 覆盖、分类与下一批

50件分为29件已知implementation、17件test/support、4件bindings/conformance脚本待原classifier合同核对。连同前批9件，分类未决共13件；唯一path并集、字节和完整行覆盖是确定的，精确按类别剩余数不能假定已知。Hepta剩余306个唯一候选未读路径，其中类别表还有4项未分配扣减。补充完整读取的7个模块/构建/绑定context只用于接线，不另增本批覆盖。

下一批固定50件、765,075字节，主要是剩余AuthBus合同、Bao最终消费者、正常信任/owner恢复与生成绑定使用链；完整路径和Git原件针在 `NEXT_SCOPE_PLAN.json`。其中个别文件本批仅作context读过，尚未记正式源码覆盖；下批若接受整文件覆盖只记一次。下一批未执行、未预填语义结论。

## 交付和验证性质

每个原文件和文档都以普通不可变Git blob保全，完整fetch核对原字节。该保存动作不等于研究分支commit/push；本代理没有ref权限。当前本地executor未由本代理重新探测，local_exact=false，保留恢复落盘待办，不伪造本地文件存在。

作者元数据验证只检验已读文本的SHA/bytes、原树身份、逐段覆盖与拒绝替换、候选精确并集、DD25四变更边界、patch重建及声明计数。它不运行Rust、Python或JS项目代码，不替代ROOT独立审查或真实构建。没有做密码分析、攻击流程或漏洞复现。静态补丁和回归的最终生产状态，以ROOT后续正常apply/gates/PR记录为准。
