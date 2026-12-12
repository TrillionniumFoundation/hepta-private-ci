# Circuit action contract v4 独立审查结论

## 结论与关闭范围

对执行源码 `c45ac5edf113e18ece692b07078a2733303dfcd0` 的独立复核通过。原先“同一 frozen profile 可用另一套有序 action labels 解释同一 native 输出，而 native 身份不体现这种语义变化”的具体执行身份缺口，已在新的结构化 action contract 和语义 port 路径中关闭。

此结论有三层依据：实际源码和生成器审阅、7 个独立运行的 Python tests 及额外对抗探针、已经执行并完整回收的 Linux native 原件。此次独立复核没有重新执行模型或 native 资格，也没有更改 agent 的工作树。源码完整树标识为 `3abff7ecbbd9453bbfc47be003e214dbca869a7b`；父审计任务已把同一完整 tree 发布为草稿 PR 8286。

该结论限于身份与语义合同的实现一致性，不是学习有效性、生产授权、任务正确率、链上结算、真实分布泛化或恶意主机证明。

## 发现并修复的具体问题

初稿 v3 已把 ordered actions、native route rule 和 semantic action rule 编码进规范 JSON。但独立审查发现 `qualify_native.py` 的 greedy fixture 从 base deepcopy 后更改 selection/margin，未同步更新 output schema。于是其实际 route 是 first maximum、margin 0，而声明仍为 minimum margin、margin 1。该问题在真实 native 资格前反馈修复，未用不一致版本宣称通过。

v4 同时修正生成器，并让 Rust loader 对结构化 JSON action contract 进行实质核验，而不只是计算 opaque 字符串摘要：有序标签必须非空、唯一并与所有 child 的 action width 一致；route rule 必须与实际 selection/margin/U 行为一致；semantic rule 固定为 strict unique maximum 和 native child U；额外字段和相互矛盾的规则均拒绝。

旧的非 JSON opaque schema 仍可被底层 raw loader 接受，以保留旧资格重放；它不认证这些字符串的历史来源，也不等价于结构化语义安全。新的 semantic port 拒绝这种 opaque 接口。报告已据此澄清边界。

## 独立源码与 Python 检查

`V4_PYTHON_TEST_LOG.txt` 记录 7 个 Python tests 通过。`V4_ADVERSARIAL_PROBE.json` 补充检查：固定 schema 下 24 种标签排列只接受原顺序；显式重新生成的 24 种合同均获得不同身份；错误 semantic rule、uncertainty、额外 JSON 字段和冻结后深层 profile/action 变更均在 native 调用前拒绝；caller 输入经深复制不改变 port 的冻结对象。

本审查阅读了 `native_route_rule` 和 `semantic_action_rule` 的不同含义：router 可以在 first-maximum 策略下处理路由平局，child 的语义 action 仍必须唯一最大，child 平局会在 port 层 abstain。router 的 U 先于路由选择生效，不能因为 greedy route 就绕过 router uncertainty。

## 原始证据和独立摘要重算

完整原包 `NATIVE_QUALIFICATION_V4_RAW.tar.gz` 为 635539 字节，SHA256 `4be678009a28bddbf47d1903e6e5ce2d3e448c3b8bc90e178f1c244758214505`。我对本地原包重新计算摘要，并对规范清单中的 **393 个文件**重新核验全部长度和 SHA256；完整 archive 含 394 个成员。

`verify_native_policy_evidence.py` 不复用被审 port 的 digest 计算函数，从原 profile 字节独立实现 head、candidate set、input/output schema 和 route policy 的序列化与哈希。它索引了 **34 份 profile 字节身份**，对有 policy/profile 记录的 **28 行 native 原始记录**完成独立重算，全部匹配。resume 行本身没有 policy 字段，因此没有把它们虚报成额外独立 policy 检查。

`verify_native_semantic_evidence.py` 进一步从原 profile 的 Q24 权重、bias 和特征，用精确有理数重算了五组关键实际调用：

| 原始场景 | 独立重算 | 实际结果 |
|---|---|---|
| positive | router/child logits 均为 `[16777216, 0]` | action A |
| reordered contract | 同一 head、特征、request、logits，标签改为 B/A | action B，policy 与 decision 摘要均改变 |
| greedy router tie | router `[16777216,16777216]`，child `[16777216,0]` | first router branch，action A |
| greedy child tie | router first branch，child `[0,0]` | child 确实执行一次，semantic action 为 null |
| greedy router uncertainty | router U=`33554432`，阈值=`16777216` | native abstain，child 执行次数为 0 |

positive 与 reordered contract 的 policy 分别是 `a773c77ea31f94e84ef38cea6c8591349e0839dc1b37a058483e7f22753391df` 和 `999a4484fc046f8696e04b5acdbc89edb5f09690b22a4ae6ad1cf55cf3a91871`。同一 head/action 原始数字摘要可以保持不变；语义归属必须使用包括 policy/decision 的完整执行身份，不能把仅覆盖原始 head 输出的摘要当成语义合同。

identity 资格的 16 个拒绝案例（旧身份案例 6 个、新合同案例 10 个），均逐个对照了真实进程非零退出码、stderr 中具体拒绝原因，以及没有创建 native 工作目录。实际三资格的总报告均为 passed；port 记录了 9 次成功 native 调用、1 次实际失败 child 调用和 3 次 pre-dispatch 拒绝。首轮缺少源码 literal include 的构建失败被保留，补齐同一 base 的精确文件后重建，未改算法。

## 源码、二进制和证据来源的边界

执行二进制的远端保存摘要为 `c258627989653cf09d4bf4e08be40cb6141c8023f3d282d8147866fd13c39e1c`。该 314697824 字节二进制没有再次下载到本审查目录；其身份来自已回收的 build/source/execution 原件以及执行后的远端重算。本次独立检查验证了原件内部一致性和实际记录所含数学/摘要关系，不声称提供恶意执行主机的密码学 attestation。

所有新结论均限定在冻结的这一条执行路径。HIA、经济结算、学习收益、组织结构自发出现和 foundation model 效果没有因为这些身份 tests 通过而获得证明。

## 可复核文件

- `NATIVE_V4_INDEPENDENT_DIGEST_REVIEW.json`：28 行独立 policy/head/schema 身份复算结果。
- `NATIVE_V4_INDEPENDENT_SEMANTIC_REVIEW.json`：393 文件校验、五组精确 Q24 推导及 16 个真实拒绝。
- `verify_native_policy_evidence.py`、`verify_native_semantic_evidence.py`：只读复核脚本。
- `V4_PYTHON_TEST_LOG.txt`、`V4_ADVERSARIAL_PROBE.json`、`V4_SOURCE_IDENTITY.json`：前置独立检查。
- 原件根目录：`/workspace/scratch/0910c60e5b05/circuit_audit/native_linux_qualification/originals`。
