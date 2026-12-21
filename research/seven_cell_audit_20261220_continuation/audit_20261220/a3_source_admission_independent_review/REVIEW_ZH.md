# A3 当前来源接纳到 scalar credit：独立审阅

## 结论

**PASS_SCOPED_REVIEW：A3 已建立有界 head 来源关联链路，没有发现阻止该限定切片验收的必要源码修正。** 该结论覆盖真实产品 owner 已接纳的 current bundle、实际从文件读回的 pinned payload、当前 registry view、A1 严格 head 解码与 A2 scalar-credit 端口之间的数据一致性。它不关闭 durable attempt、完整 cell owner 接纳或 deployment/adoption。

审阅读取了格式化前后四份 A3 Rust 源、fixture、实际三项测试日志，以及相关产品 owner / bundle / pinned candidate 和 A1/A2 实现。另写只读 CHECK.py 核对保留文件，没有改源、编译或重跑测试。

独立检查任务 `1a2965d8ead-d253-1b20` 退出 0，主体耗时 0.032656837 秒；结果在 `/home/qian-qi/hepta-seven-cell-4f93-a3-independent-review-v1/`。作者 delivery 为 `/home/qian-qi/hepta-seven-cell-4f93-a3/delivery/`；Git 子树为 `b29ffbf0601c0d1368ea405e35759f40cbef0528`。

## 来源与版本

| 工件 | SHA256 |
|---|---|
| PROVENANCE.json | `906d4d9d1d0d11dff06687d791236679dfdb548b90ed54fe4bc26d3cf42d6e27` |
| 测试输入 source manifest（解压后） | `74e4346bc21f18884e2b567266c63cfdc096d4800025d28648feb87ea756a7d5` |
| round2 TEST_RESULT.json | `530edc1043a9a1b08fdc25abb2d80c8d203c5bfd8932d8680e9612783c16e214` |
| FORMAT_RESULT.json | `63cd4dddcbba0cb5cde937af1496b5848052f4611c27f495317249b4b7f6d250` |
| 最终 source_admission.rs | `ff7aba0970ca07f14cd566e388d4daf576e6ab3bcc3da78125367efddd876a62` |
| 最终 source_admission_tests.rs | `d51f2cfe729f8868ddc3c056118606b2d9c6b23320c125859327b86ee61fb163` |
| 最终 source_fixture.rs | `3d96b8dc5327e6def17bab351750a44f1c8dbf2cbeca15617e3866d1b06e446a` |
| 最终 lib.rs | `eeef7d16de18f5ba1634b53e8560bd7c5ae06080d1af025e2a1ccb75e92595ee` |
| 本复核 REVIEW_RESULT.json | `acd38bf1ae2159f690e3e12a8b20ef9e92ce2226c31f013239761440dfce7e6e` |

固定 product head 是 `83250cb3ff8fdf7ed0d9eb7a190a1cd7b2af6b9a`。独立检查对照清单核验了 285 个保留产品文件；A2 八个 Rust 文件及其 Cargo.toml 与 A3 副本、原保留 runner 一致。测试 harness 清单共有 302 项；delivery 的 28 个文件完整。复核没有重新从 GitHub 下载全部 285 个文件，因此不把 retained-manifest 检查描述成再次远端逐文件取回。

A1 codec、A2 credit_update 与 outer owner test 的固定 SHA256 分别是：

- codec.rs：`262a7594360143e828b56d3ce255e99ed3e5c2a9b03cd91af7047899f0129aef`
- credit_update.rs：`cb8e6bfed2d5b024b7578eaf82cdf137f49a3da5030176ec41399e236b3e9f08`
- outer_update_tests.rs：`ff67c60190aa8b338a2bc7b4aa83545c88aee1c11a5a2f8f1b49acd67a3ee69b`

最后执行的是 just fmt，之后没有重跑测试。格式记录中的 before pins 与已审阅、已实际测试版本一致，after pins 与最终读回版本一致；四个 Rust 文件之外没有 source drift。应分别保留测试输入与最终格式版本，不能称它们字节相同。

## 实际接线核验

### 1. 当前 bundle 与完整 head 引用

入口从真实 CellParameterBundleOwnerV1.current() 取得记录，没有用调用者自报 bundle digest 代替 owner。代码核对 owner scope、bundle scope、cell、generation；head manifest 必须是 Policy 并使用声明的 HEPTACH1 profile。

bundle.head 的完整 CAS reference 与 retained ValidatedArtifactManifestV2 相等关系包括 artifact ID、payload digest、manifest digest、compatibility、encoded byte size，以及 head component compatibility。LoadedPinnedCandidate 的完整 registry manifest 必须等于同一 V2 manifest 的产品 projection。

审阅单独读取实际 product owner_host.rs 的 publication projection，确认 A3 字段映射一致，包括仅一个 predecessor 时保留 predecessor_id，以及 support_digest 绑定 validated manifest digest。fixture 虽用 A3 projection 预构造请求，实际 publication 仍经过产品实现，未只在研究代码内部自我比较。

### 2. 当前视图与同一 payload 的消费

retained manifest 先经真实 withdrawal_registry.admit_manifest(now) 重验，并比较完整 canonical 值；随后同一真实 service 获取 current_registry_view，并调用 revalidate_current_registry_view。当前视图失败时保留 owner 错误，且通过既有 with_current_result 关闭原消费缓存。

实际 loaded bytes 只在 RevalidatingCandidate.with_current_result 的消费闭包内进入 A1 decode_head_v1。解码后再核 cell/generation。A2 port 使用同一 payload slice、同一 payload pin 和同一 owner bundle digest，不拿另一个构造的 head 或任意 CAS digest 代替来源。

payload digest 与 semantic head digest 分别保留；contract.model_digest 仍由 A2 对真实 head.head_digest 检查。schema 是 A1 研究编码 profile，不能当作另一个 CellHeadArtifactV1 封装或已部署 inference reader 的证明。

### 3. scope、generation 与三种 frontier

receipt 分开记录 bundle_owner_head、registry_receipt 和 declared_cell_source_frontier，不将三者相互替代。A2 原有请求检查继续绑定完整 scope、源 bundle、frontier 声明、dataset/profile/mask、预算、来源 generation 和 candidate generation。

然而 declared_cell_source_frontier 仍来自调用者，A3 没有查询或接纳真实 CellPartitionOwner frontier。A3 测试直接调用 port.propose；不能把 A2 既有外层 owner 测试与本测试拼成一项已经运行的完整部署测试。

该 scalar profile 要求 manifest、head、bundle 同代。测试中一个实际已 append 的 generation 2 克隆 bundle 被拒绝，是该声明 profile 的限制；不能据此推论所有合法 clone 或 rollback 已获得支持。

## 实际执行证据

| 轮次 / 验收 | 已观察事实 | 可支持范围 |
|---|---|---|
| round1 | offline 模式缺少锁定依赖，退出 101；原日志保留 | 环境依赖缺失，不是三项功能已执行失败 |
| locked fetch | 按同一 Cargo.lock 正常取回依赖 | 没有改变测试目标与依赖锁 |
| round2 | 三项定向测试 3/3，退出 0，测试前后源码未变 | A3 有限 source-association 流程 |
| 正常链路 | 三个受控工件真实 publish；head 文件 readback 在 bundle append 前；随后 CURRENT→A1→A2 | 消费来源为实际注册并读回的 bytes |
| 数值候选 | 一次 credit 调用，weight 1→1.25，真实 head action logit 1→1.125；其他 readouts 不变 | 单参数 temporal-credit 候选可构造与前向 |
| 同端口重试 | 完全相同请求返回同一保留 attempt，不多调用 credit | 仅同一个内存 port 的幂等行为 |
| scope / generation / 非 head bytes | 在 consume 前正常拒绝 | 对应类型与来源边界有定向覆盖 |
| CURRENT 过期 | 不消费，原缓存关闭；再用旧时间也不能复开同一缓存 | 失败后不回用已关闭 cached consumer |
| artifact owner reopen | 原 ACK 与来源可重新读回；新 port 的 attempt 仍为空 | 工件恢复，不是 attempt 或 bundle owner 崩溃恢复 |

成功轮编译与测试 wall 为 10.286691878 秒，child user+system CPU 为 17.246307 秒，peak RSS 为 450,512 KiB。它包含构建，不是单次学习端口成本。A3 文件读取、manifest/current view 核验和 A1 解码也不在 A2 内部计时/内存界限里，产品总预算需要另计。

本轮没有重跑 A2 既有 17 项测试、整个产品 workspace、依赖测试集或 native HIA feature。以上日志数和已有测试数应分别报告。

## “当前”与执行后边界

对这两个实际 Rust owner 的共享借用，使同步消费期间不能通过同一对象进行可变发布。A1 解码和 A2 候选计算发生在当前视图通过后的同一有界本地闭包内；测试验证候选计算后源 bundle 与 artifact registry 都未改变。

这不是跨 owner、跨进程或跨外部 effect 的事务。调用者传入 now，仍须使用真实时钟；现有 pinned consumer 的文档也要求 host 在实际 effect 边界串行化发布与使用。函数没有声称一次 precheck 能授权将来的 adoption。receipt 为信息记录，authority 为 DENY_ALL。

A3 的工件 owner reopen 测试保留了原内存 bundle owner，并新建了无 attempt 的 port。不能把此结果解释为完整 owner 状态恢复或跨重启恰好一次学习。这个区分在最终 README 与 CONTRACT 中已经写明。

## 仍开放及下一步边界

这些事项尚未因 A3 关闭：

- shared-base payload、adapter 与 encoder_digest 的生产语义关联。
- 训练 rows 的来源接纳和实际 CellPartitionOwner frontier 关联。
- A2 attempt 的持久记录、未知结果后的恢复与重试语义。
- CellParameterBundleOwner 的持久化恢复。
- 多 owner / 多进程的 current-to-adoption 事务边界。
- 候选工件发布、独立 EVAL、selection/adopt、下一 run 的实际消费。
- 真实任务损失下降、credit 与任务梯度的关系、其余细胞塑性及 RSI。

原 ridge training journal 使用 learner、permit/run、dataset/attempt/artifact 的具体类型，A3 没有复制或泛化它。下一切片应以实际类型和持久化协议为对象单独讨论；不能用当前受控 DatasetIndependent fixture 的正常发布记录替代训练尝试 journal。

复核所见最终 README_ZH.md 与 CONTRACT_ZH.md 对这些边界表述准确。无需为本次有限验收扩大实验，也不应将本次通过写成所有系统 blocker 已闭合。
