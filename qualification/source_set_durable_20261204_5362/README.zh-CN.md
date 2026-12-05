# Stage 4：SourceSet 与逐来源保留的独立 durable training profile

本阶段把既有、私有的 SourceSet learner 和严格逐来源 retention 接到真实 original-attempt journal。原始行、规范化来源、精确矩、严格保留组、所需授权覆盖、父模型、数值请求及存储预算共同绑定 admission 与 completion；实际拟合和结果持久化留在强制 ModelUpdate consumer 闭包中。冷启动恢复事实，不重新制造训练 permit。

**原 Neuron 包的唯一完整测试运行通过 428/428，0 失败、0 跳过，显式 retries=0；末次 scoped fix/fmt 没有改变任何已测源码字节。** 它关闭的是这一 Neuron 数值与持久化切片。生产 Memory 来源授权、SourceSet 实际 ModelUpdate 适配、跨用户泛化、Circuit 效益和链上有用工作采用分别需要自己的后续证据。

## 1. 身份及审计入口

| 对象 | 精确身份 |
| --- | --- |
| 原始父提交 | `61361a05ab7e5f57e301d2472ac258a83ff66c62` |
| 原始父树 | `56200b8084bbf7c3db77c147102a39553fc69ccb` |
| 实际通过测试且经末次 fix/fmt 的完整输入树 | `bee3a0bb3f8f9635eccdf076f7e69b9052b69211` |
| 完整输入树条目数 | 11,799 |
| 本阶段输入相对父树 | 24 个 Rust 文件及 7 个冻结资格文档，共 31 个路径 |
| 原生最终源码 receipt | [final.json](final.json)，SHA-256 `85a8a3e113ceaf3df0216fe8ecf0553c4ebccba249c74bb70b559522382c99fb` |
| JUnit | SHA-256 `74cc0cdd62f9058dacc24f8634a6dc5b305e06e585396d8af900a76059cfe44b` |
| 原生归档 | 1,949,980 bytes，SHA-256 `18eaaf94b9d3302bb580bf2c2a4f69c6562a77daec8dc4a93a30ba0bd8c63e37` |

[DESIGN.zh-CN.md](DESIGN.zh-CN.md) 说明 API、域分离、授权接口契约和数值边界；[CHAIN_AUDIT_REVIEW.zh-CN.md](CHAIN_AUDIT_REVIEW.zh-CN.md) 是随原生输入冻结的独立源码审查。[qualification.json](qualification.json) 绑定各原始作业、费用和结果，[runtime-receipts.json](runtime-receipts.json) 保存会话中保留的原始 Runtime 返回对象。

最终出版提交会加入本 README、原始证据分片、恢复记录及测试后的独审说明，因此其 Git tree 与 `bee3…` 不同。这些后加路径都是资格文档或证据；24 个 Rust 文件必须逐项等于 `final.json`。未把后来文档冒充原测试输入。

## 2. 关闭了什么具体缺口

原 raw durable profile 只接受单源、action-only 原始样本，明确拒绝 moments、SourceSet 和严格来源保留。不能把这些 guard 删除后沿用原单源授权字段：多个声明来源的规范化身份、每行归属以及多个所需 grant 都会丢失。

新 profile `CELL_HEAD_STRICT_SOURCE_SET_TRAINING_PROFILE_V1` 只接受 action-only 且启用严格逐来源保留的私有 SourceSet learner。`CellHeadSourceSetTrainingJournalV1` 使用自己的 owner binding、inputs、use、preview、admission 与 permit 类型，保持原 raw API 的语义。新 header 是 `HPTCSS01`；原 raw `HPTCTB01` 及其域与上限保留，没有跨 profile 冷解码 fallback。

主要数值与身份边界如下。

- 私有 exporter 从已有 learner 取得全部训练行、完整 normalized contributions、各来源精确 i128 Gram/RHS、规范 union、row ownership 和严格保留组。调用者不能在 export 时提交一套替代分组。
- 冷 material 验证从原始 scalar 行重新计算每个来源的精确矩，逐元素比较；重新验证来源与 union 摘要、全部行归属、严格组及原数值请求。即使攻击者同步改矩与表面摘要，也不能绕过原行重算。
- 来源身份在等价 resharding 与输入顺序变化下保持稳定。部分 shard、撤销前的旧 normalized contribution、错误来源归属及错误保留组不能被解释成当前完整来源。
- 原训练规则允许不同 row_id 使用相同输入，代表数值权重；冷路径没有另加“所有训练输入唯一”的静默条件。严格保留集合仍沿用原训练与保留输入排除规则。
- 冷 completion 验证保存的父、请求、结果与 artifact 的一致性，不重新求解 ridge 或逐组 SSE；不能据此声称已证明物理训练发生。

实现按 material、rows、grants、types、codec、journal 和物理 frame store 分开，新的生产模块均小于 500 行。共享物理两帧 core 保留原 raw 路径的锁、witness、先检查已确认历史再处理尾部、完整 lost-ack 恢复和 sequence 边界；这一实际共享改动也是本轮需要回归整个 Neuron 包的原因。

## 3. 来源覆盖与真实权限的分界

context 是内容分组标识，既不是用户，也不是授权 grant。新材料最多包含 16 个独立 grant，每个最多列出 512 个原始训练或保留行归属，共最多 8,192 个 cover entries。一个 grant 可以覆盖多个 context；一个 context 或同一行也可以需要多个 grant。

数值层拒绝未知行、错误归属、遗漏数值行、单一 grant 内重复 assignment、重复 grant 等。每个声明的原始 grant 都在 admission 时读取，在实际 run 前再读取；任何 required grant 缺失或修订变化会拒绝。测试特意包含“数值覆盖已经完整、但缺一个额外共同授权者”的情形，证明实现没有把 complete row cover 当成 complete authority。

**真实 source owner 仍必须认证完整的 required grant 集合。** 一个只拿到行与调用者声明的通用数值 API，无法凭空发现被故意省略的共同授权者。测试 source owner 具备该固定 required-set 检查；它是明确 fixture，不能写成生产 Memory owner 已接通。

ModelUpdate 也有两层：普通 readback 用来绑定同一 use 与授权状态，mandatory `with_model_update` 用来围住实际 propose、completion 校验、编码和持久化。新增独立 consumer-fence 回归使普通 readback 保持相同，但进入闭包时实际授权已撤销；结果必须拒绝，consumer_entries 为零，没有 attempt 或 artifact。不能只比较一个早先返回的 receipt 就宣称当前消费已获许可。

这些顺序 source reads 不构成多个远端 owner 的原子全局撤销。preview 导出、编码与冷解析已经接触私有观察；宿主须先持有覆盖这些操作的真实源许可。这个切片没有替宿主生成许可，也没有让冷恢复铸造新的 live consumer capability。attempt 与 candidate 的权限保持 `DENY_ALL`。

## 4. 大材料预算及它不覆盖的成本

直接继承 raw 的 1 MiB material cap 不足以容纳合法 SourceSet 矩阵。当前维度约束 `p=d+1≤65`、action 数 `a≤16` 且 `ap≤1024`，最多 16 个来源及 union 共 17 份矩阵；合法边界 `p=65,a=15` 的矩阵本身已有 1,414,400 bytes。

新 owner 有可配置的硬上界：material 为 1 至 16 MiB，完整 encoded frame 为 1 至 64 MiB；它们进入 owner/header/use 身份。数值 learner 的既有 working-bytes/steps 请求继续独立核对，不把存储 cap 冒充求解器总费用。

[material_bound.py](material_bound.py) 与冻结的 [material_bound_result.json](material_bound_result.json) 使用实际字段、行数、矩阵维度、十进制字符上限和 grant cover 上限推导：完整 material 的保守 JSON 上界为 4,323,960 bytes；以最大允许 material/frame 字段组合推导的 admission frame 上界为 38,148,310 bytes。这个独立整数上界是格式审计，不是 Rust 性能测试或 RSS 测量。

原生大边界回归使用真实 feature-owner 产生的 512 行、16 个来源、`d=64,a=15` 及 8,192 个 cover entries，确认实际 material 大于 1 MiB 而小于 5 MiB；检验 actual-length 与 one-less budget，以及改变 owner budget 的冷开拒绝。大边界用例只构建与验证材料，没有在该形状开长期拟合实验。

这些上界约束各 retained payload/capacity 和编码 frame。它们不声称覆盖所有 serde 临时对象、allocator 过度分配、恢复两帧时的同时驻留、admission/completion clone、moments 重算、solver 或整个宿主 RSS。扩大存储预算不是免费训练优势。

## 5. 原生资格与实际失败记录

原生工作目录是 `/home/qian-qi/hepta-source-set-durable-5362-v1`。作业限制为 1 CPU、4 GiB、TasksMax 128，无 GPU。构建只使用自己前一阶段 cache 的一次独立普通文件复制，124,575,439 bytes，9.765 秒；没有硬链接或共享写别人的 target。

| 阶段 | 原始作业 | 结果与实际时间 |
| --- | --- | --- |
| prepare 与初始 format | `1a24384be2b-e37d-c3cb` | prepare 12.265 秒；初始 format 1.271 秒 |
| 初次 scoped fix | `1a243857cff-e37d-c3dd` | cargo exit 101；23.509 秒；未执行测试 |
| 仅测试宏 import 修复、fmt、scoped fix | `1a24387cf2f-e37d-c420` | 成功；scoped fix 17.616 秒 |
| 唯一完整 Neuron 测试 | `1a24388fc9a-e37d-c448` | 428/428；完整命令 wall 88.300 秒 |
| 末次 scoped fix 与 fmt | `1a2438b50f6-e37d-c49b` | 16.458 秒及 0.739 秒；源码零变化 |
| 原始证据归档 | `1a243915de6-e37d-c536` | 仅保存、哈希与压缩；没有编译或测试 |

第一次 scoped fix 的真实错误是三个新子测试模块中 `assert_eq` 宏名称歧义（E0659），共 23 个诊断位置。修复仅在三个模块增加显式 `use pretty_assertions::assert_eq;` 并由格式器排序；没有改生产 API、断言期望或测试选择。初次失败和修复前后源快照、stderr、[repair1.json](repair1.json) 都保留在归档中，没有用成功日志覆盖失败。

完整测试命令是：

```sh
just test -p codex-hepta-neuron --locked --offline --test-threads 2 --retries 0
```

JUnit 记录 428 个 testcase、0 failure、0 skipped。新增 16 个注册项包含 15 个行为用例及 1 个 crash child helper；helper 在普通 suite 中缺少专用环境时直接返回，真正父用例要求子进程退出码 42，不能把 helper 的普通返回再算成独立崩溃场景。raw 原有 helper 也保持原有解释。

新用例覆盖真实私有批次、真实 propose 结果与冷 artifact 执行、错误/NoUpdate、所有声明 grant 当前修订、source 不可用、consumer fence、额外共同授权者、规范 reshard/reorder、行归属污染、withdrawal 旧组、合法重复训练输入、同步伪造矩与摘要、最大格式材料以及硬预算边界。共享物理 core 的旧 raw crash/lock/UNKNOWN 等回归也在本次包级 gate 中。

本次命令的 child user CPU 为 57.390479 秒，system CPU 为 6.673046 秒。这是测试套件命令成本，不能当成端到端在线训练的训练吞吐。末次 fix/fmt 各自 receipt 证明源码零变化；按照原仓库规则没有再重跑测试。保留的三个非阻断 Clippy warning 没有被改写为“无警告通过”。

## 6. 证据恢复、分片及验证

原生完成后，临时 scratch executor 重建，旧 `/tmp` 与 `/dev/shm` 中间副本丢失。desktop 上原始 source、receipts 和输入包完整。我们从原目录一次性收集 97 个归档成员，下载后逐成员比对 SHA-256，再从仍保存的 `7b43…` Git 仓库和已发布基线的 83 个增量 blob 精确恢复 `d2b…`、`61361…` 两棵树；原 commit raw bytes 也经 Git SHA 验证。恢复 24 源与 7 冻结文档后，`git write-tree` 精确回到 `bee3…`。

旧临时未发布 commit `f041e6ae0467ef790b052a305e94ea7eff64e95d` 的 metadata 未保存，不猜测它的时间或伪称恢复该 commit。最终 publication commit 使用真实新封存时间。测试资格依赖已保存的完整输入树、源哈希、JUnit 和作业身份，不依赖重新猜出一个历史本地 commit 名。

原归档不重新压缩，只按原字节顺序拆成 8 个最大 262,144-byte 的分片，见 [native-evidence-manifest.json](native-evidence-manifest.json)。原仓库 `scripts/check_blob_size.py` 默认是 `500 * 1024 = 512000` bytes；不修改 allowlist、不放宽门槛、不把超限完整 tar 留在 tracked files 中。

在本目录执行：

```sh
python3 verify_native_evidence.py
```

验证器逐分片、完整归档、97 个成员、测试前后与最终 24 源的哈希；它不执行 Rust、不训练、不解包到任意路径。需要单一归档时可按 manifest 中的路径顺序串接，完整 SHA-256 必须等于上表。归档包含原始输入包、两个 runner、初次失败、修复、实际测试、末次 fix/fmt、完整 11,799 项树清单以及全部冻结源和文档。

## 7. 后续实际 blocker

下一层需要把本 profile 的完整 use/material/cover/budget 接到真实 Agentd ModelUpdate consumer，并以真实 AuthorityRegistry 的消费闭包验证当前许可；source 端则需要将实际 Memory 的原始时序、完整 required grant 集及当前读取许可接入。每一步必须使用新的组合源码身份和自己的原生资格，不能借本阶段的 fixture 结果冒充已完成。

再往后，需要在真实授权的跨用户数据上完成 A 训练、冻结 B 新任务、旧能力保持、固定预算 Circuit 对照、端到端计时与 adoption/final-use 回读。当前持久化与数值一致性保证不会自动产生泛化，也不是全局 foundation model、物理有用工作证明或 BP 可被权重编辑普遍替代的证据。
