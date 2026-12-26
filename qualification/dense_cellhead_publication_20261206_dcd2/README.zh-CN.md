# Dense CellHead：真实 typed publication 与逐次 CURRENT shadow 资格

## 已完成的范围

本次在固定产品基线 `b93fdebbc7253ac300cc1e8879595bc2bde6b5b5` 上增加一个明确的候选发布与只读数值消费层。它消费真实 CurrentCut Memory replay entry、实际已完成且有独立保留 witness 的训练 journal、真实 Artifact owner 的签名 CURRENT 和撤回状态。公开 JSON、candidate bytes 或历史 ACK 本身不能生成当前训练或消费权限。

一份预先冻结的合成数据只有 6 个不同输入：5 training、1 retention。为修复原有运行器的 60 秒整用例超时，经过事前冻结的独立 harness revision，在新 owner/source/grant 作用域完整执行了一次复核。累计 2 次同一 fixture 的 synthetic fit，0 teacher/provider 请求。两次均产生完全相同的 659 字节候选，SHA256 为 `10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50`。这不是两组独立质量样本。

全部 shadow attempt 保持 DENY_ALL、candidate_adopted=false；selection、effects、Proof-of-Useful-Work 均为 false/0。本资格没有为真实用户的两个已采样任务生成 candidate，也没有调用任何真实模型账号。

## 源与输入冻结

- Git 上游产品基线：`b93fdebbc7253ac300cc1e8879595bc2bde6b5b5`，tree `ea0506a45428f65abfca26c03fb349596a43aeb6`。
- 11,487 个非 qualification 路径逐项检查 Git blob、mode；另外 13 个历史格式冻结源按原 SHA 检查。完整 common780 清单加经逐项远端验证的 25 条 b93 差异确定预期，未把本机 projection commit 冒充 upstream commit。
- 本地诚实 projection baseline commit：`c8bd264f5db17bdfe6373ea35bd1023a0584be8b`。
- 实际受测原 18 文件 pack：`fe0967228d8c34ea0183e3e2c865a03a1cf12209`；harness 两文件 pack：`0d910d22db7126588330c4880c0aa7ea5addc42b`。
- 最终 20 文件 pack：`345c335d8f12f5b3d90c1f64d35003f85f58cfa3`，SHA256 `cb0f2d956ffae4677bb27d84027d7048698d05f6c2aaab2ffe12f9cb0ad878c1`。最终格式化后逐字匹配实测冻结源，post_test_source_changes 为空。
- 原 6 输入、固定 parent、候选预期字节、6 组预期预测、profile/solver/config 均在源码 fixtures 与冻结协议内。没有根据复核结果换数据、调数值门槛或延长来源有效期。
- 更早 freeze01 的两个测试 import 在首次编译前发现依赖不存在，删除后形成 freeze02；原 pack 与更正回执均保留，未新增 Cargo 依赖。

## 原始执行与失败不能合并改写

| 阶段 | 原作业 | 实际结果 |
|---|---|---|
| fit_attempt_01 | `1a24cb3bb94-e37d-14b29` | 编译完成，真实 1 fit、7 numeric callbacks；Nextest 在 60.005 秒 TIMEOUT，原用例 FAILED，最终来源过期检查未执行 |
| fit_attempt_02 | `1a24cc0db5d-e37d-14b8a` | 同 18 文件不变，仅明确该用例超时 120 秒/retries=0；新独立作用域完整 1/1 PASS、0 skipped，用例 61.424 秒 |
| 同一 attempt02 的 scoped fix | 同上 | neuron 与 agentd 的 just fix 均 exit0；scope guard 发现 Clippy 改动两个旧基线文件而使 outer receipt FAILED，原 diff 保留 |
| finalize_03 | `1a24cc68fb5-e37d-14bb0` | 仅恢复两个旧文件到已核验基线；just fmt exit0，意外路径及受测源变化皆为空；0 tests、0 fits、0 fix 重跑 |

第一轮保留实际产生的候选、journal、Memory 数据、各数值 attempt 和双 postcheck。它在过期等待完成前被运行器杀死，不计作过期负例通过。第二轮真实等待原 60 秒来源期限，过期后的 callback_entries=0，原错误是 `Memory(AccessDenied("shared use unavailable"))`；original_expires_at=1796584101，actual_now=1796584102。没有续签该来源，也没有恢复或复制第一轮私有 Use capability。

第二轮 Nextest run ID 为 `83865b3d-19ee-4c58-aa41-80f29b0f1e10`；第一轮为 `f3601c60-2285-4f69-b814-2a9a361ed28f`。完整 argv、环境白名单、原 stdout/stderr、外层 wall/child CPU、input mtime 前后清单均在 raw archive。第一轮全本地 regular build inputs 刷新 mtime，并确认字节/mode 完全不变，以消除跨 checkout 的旧 Cargo cache 风险；第二轮使用同一已编译的私有 source/target，只核验全部输入，没有重复刷新或换 cache。

## 测到了哪些权限关系

发布接口必须将 journal 中真实原 request、全部 rows/grants、parent、source profile、ordered candidates 和 candidate bytes 一起核对。CurrentCut 在原 Memory elapsed 窗口检查之间安装真实额外 current 检查，外部不能传一个任意 bool verifier。原有 additional_current 字段不是本次新增；本次补的是其 crate-private 实际接线，以及要求 publication 路径确实带该接线。

父链采用至多 32 个声明完整的 V2 节点，逐个与签名 CURRENT 的原 projection/digest 相符；严格检查 predecessor、generation、缺失、循环和孤立节点。子 manifest 继承全部声明祖先 dataset commitments。每次使用都重查 child 与祖先资格、所有 dataset 撤回，不能只记住发布时父节点曾有效。这里的完整性限于真实 issuer 承诺的有界谱系，不声称证明了发行者从未隐瞒数据来源。

每次 shadow 先真实执行并 fsync 宿主 admission，再进入现有 FrozenCellActionHeadV1/identity encoder。实际数值尝试、source postcheck 与 Artifact postcheck 分开保留；授权后变为不可用不会抹掉已经发生的计算。缓存因拒绝被取出并永久关闭，恢复文件后也不会自动重开。

完整成功用例覆盖：正确的 6 组固定预测；错误 parent/profile/order；缺失与循环祖先；真实 durable admission 失败且不执行；CURRENT snapshot 缺失、恢复后 stale consumer 仍拒绝；父 dataset 实际撤回后，child 使用与重新加载拒绝；已发生 ACK 的事后 current 拒绝仍保留 ACK；已经发生的数值计算遭后置 clock 拒绝仍保留数值结果及两个 postcheck；最后真实 60 秒来源过期后 0 callback。generic Revoke 发行接口尚不存在，此处不能把 dataset withdrawal 或 CURRENT 文件不可用描述成已实现该接口。

## 成本与计数解释

每轮实际只有 1 次 fit，每次记录 8100 个既有 solver executed_steps；累计 2 次，数据内容完全相同。每轮有 6 个 oracle 数值读出加 1 个后置拒绝场景的已发生数值尝试，累计 14 次 numeric callbacks。每次都保存原测时，不删除失败尝试成本。

第二轮 test 命令外层 63.150883583 秒，其中用例约 61.424 秒，包含真实过期等待 53.110577042 秒。scoped neuron fix 13.996329459 秒、agentd fix 102.822055792 秒，最终 fmt 0.936078125 秒。第一轮 test 命令包括本地编译，外层 210.085038666 秒。数值算子局部时间不包含所有持久化、owner 检查和编译；本次没有 BP 对照，不能据此宣称优化器速度优势或系统训练吞吐。

POST_TEST_ARTIFACT_INVENTORY 只记录测试结束后实际产物和 dep-info 的 hash/mtime；不伪称运行前取过同一 hash。原生测试平台为 macOS arm64、Rust 1.96.0。独立 COW source/target 不改原 live agent、旧四 binary 或旧 cache。后续 common 分支的其他合入尚需其自身组合资格，不能由此自动推得。

## 残余边界

本次是合成 source、同一 controller 下真实 owner API 的限定资格。OS 随机 signer 的私钥只留在进程内，归档只保存 verifying key、签名和公开 source/control state；目录名 independent-control-domain 不代表有独立行政主体或跨用户安全证明。

当前不包括真实新任务的已授权预测采用、公共奖励、独立 usefulness Observer、多用户 Sybil 抵抗、独立 custody 托管、全主机联合回滚防御、真实模型泛化、完整普通 agent 自动 bootstrap，或 Chain 的 13 项联合共识证明。仅能说：这个 typed Dense candidate 在当前真实 Memory/Artifact owner 材料支持下，能够进行有来源约束的发布与逐次 CURRENT 只读 shadow 消费，并按所测失效边界拒绝。
