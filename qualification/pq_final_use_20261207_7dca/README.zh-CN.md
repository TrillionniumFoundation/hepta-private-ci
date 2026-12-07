# ML-DSA-65 FinalUse：可审阅的第一增量

状态：原 FinalUse owner 的显式 ML-DSA-65 grant 认证已实现，并完成本目录列出的本地验证。它不是整套 Hepta 或 Chain 的抗量子验收，也没有启用任何生产默认路径。

## 源码与构建边界

原基线为 `8e098f84f0c4c135f83d89412012861afc9ef29e`。既有 caller 清单修复单独固定在 `de89ae3d9290281b78b0a41ebbd227bce3be22f4`；本增量只在其上加入显式 PQ grant 路径。精确源文件与 Cargo/Bazel 锁的字节哈希见 `source_inputs.json`。这份清单记录实际输入，不用跨分支结果代替统一候选验收。

依赖固定为 RustCrypto `ml-dsa = 0.1.1`，关闭默认 features，启用 `alloc, zeroize`；没有实现自己的格密码算法。最终 Cargo 锁移除了 21 项与本变更无关的重新选依赖，只保留新依赖、必要 feature 边及 keccak 版本消歧。原 `just bazel-lock-update` 与 `just bazel-lock-check` 均实际通过，MODULE 锁只新增五项包元数据。OpenSSL fixture 已加入原 BUILD 的 integration compile data。

## 实现的权限边界

- 外部 issuer 只向 owner 提供独立固定的公钥，owner 不持有 issuer 私钥，也不接受请求携带的临时信任根。
- 新构造函数显式选择 ML-DSA-65，必须提供原受保护时钟与独立持久 frontier。旧构造函数仍显式选择 Ed25519；没有「任一算法通过即可」的回退。
- 原 grant 的完整规范编码外加新的版本化签名域，使用 pure ML-DSA-65、空 FIPS context。公钥 1,952 字节，签名 3,309 字节；长度、解析、scope/binding、epoch 窗口均受检查。
- 1 至 8 个固定 issuer 公钥按 key id 排序，拒绝重复 id、公钥及无效 epoch 窗口；整组信任配置使用 SHA-512 承诺固定在持久 state。
- PQ owner 使用独立 schema 4。旧 schema/经典 owner 不能静默打开该目录；PQ owner 也不能静默接管经典目录。新增 key 或修改窗口会被原信任固定拒绝。
- 认证成功后进入原私有 nonce/CAS/fsync/撤销/dispatch 状态机。抽取的 `claim_authenticated` 不是公共授权入口。签名失败不消费 nonce；认证后持久化、过期或 dispatch 失败不退款。
- 原 `VerifiedUseToken` 的实际 owner 绑定、撤销与 effect fence 保留。没有把签名验过当成执行已完成或结算已完成。

## 条件性正确性论证

在外部公钥配置与原 protected clock/frontier 正确、原持久 owner 假设成立、ML-DSA-65 验签安全的条件下，新入口先认证完整 grant，再调用与经典入口相同的私有状态转移。成功 token 因而仍需原 binding、当前 epoch/revocation head、时间范围、未消费 nonce 和持久化约束共同成立。独立 wire type、独立签名域、互斥的 owner 认证枚举和 schema 4 共同阻止 grant 路径的静默经典回退。

这不是对原文件系统、时钟或签名库的形式化证明。它也不能将仍为 SHA-256 的 request/payload/frontier/witness 承诺升级为 192-bit 端到端量子安全。原 control approval/feed/ack、其他认证入口、密钥托管及恢复/升级治理仍需分别处理。

## 已实际执行的验证

| 验证 | 实际结果 | 范围 |
| --- | --- | --- |
| 新 owner 原生用例（加入互操作前） | 6/6 通过 | 真实 ML-DSA 与 nonce 文件；测试 clock/frontier |
| 完整 contracts 回归 | 201/201 通过，0 skipped | 5 binaries，含 7 个新增 PQ 用例 |
| 最小 Cargo 锁后的完整回归 | 201/201 通过，0 skipped | 不与上一行或 7 项子集相加 |
| OpenSSL 3.5.5 → Rust owner | 通过 | 独立实现产生签名，实际 effect 写文件；不声称 FIPS 模块认证 |
| 原 caller 闭集检查 | 49 个边界通过 | scanner 未修改，既有漏项按实际 owner guard 登记 |
| agentd 原调用方显式 trait 注解 | locked/offline lib check 通过 | 不声称 agentd 全部行为测试通过 |
| 原 scoped just fix / just fmt | 通过 | 完整原始输出保留 |
| Cargo metadata / Bazel 锁更新与漂移检查 | 通过 | 不是 Bazel native target 已执行的声明 |

新增用例涵盖有效 claim → 真正文件 effect → 重放拒绝 → 冷重开，错误 key/domain/签名/长度/内容，经典/PQ owner 与持久目录双向降级拒绝，撤销及 dispatch 进行中的控制拒绝，完整 key ring 固定与 epoch 窗口，以及外部 CAS 期间过期仍消费 nonce。互操作 fixture 的公钥、消息、签名及命令哈希见 `openssl_public_receipt.json`；一次性测试私钥未保留。

## 失败分母与证据解释

`observations.json` 与 `logs/` 保留每个已完成阶段的原始字节和 SHA-256；日志只作无损 gzip，不修改原文。早期锁解析失败、缺失 SignatureEncoding import、旧测试穷尽 match 缺新 variant、格式化所需 frozen sparse 文件缺失、DotSlash 缺失、Bazel sparse BUILD 缺失，以及最初 caller 清单不全，全部保留。后续修复不会抹掉这些失败，也不会把编译失败称为运行过测试。

首次 caller 只读启动 `1a250973f19-e37d-18248` 的历史执行为 launch_unknown，未获得原 job 目录/结果；没有把它算作 pass、零执行或测试失败。Sparse 文件恢复严格使用同一 HEAD 的原 Git blob；不伪造 frozen fixture，不修改检查器或资源门槛。

## 未由本增量闭合的门槛

真实 E1/E2 consumer 对接、原来源授权全链、独立管理员/故障域、完整系统压力、完整模型分发、一次真实业务结算、全部 PQ 认证入口、控制 feed/ack、动态换根/灾难恢复和合并后独立 CI 都仍需对应证据。已有经典路径仍是其原路径；没有生产切换。

后续统一候选必须固定整个 Hepta/Chain 源码组合、构建图与启用 profile 后重新验收。本目录的单组件结果不能替代该门槛。
