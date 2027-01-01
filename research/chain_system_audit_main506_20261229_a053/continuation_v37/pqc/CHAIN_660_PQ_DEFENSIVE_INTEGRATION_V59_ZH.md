# Trillionnium-Chain PQ 标准库接入、编码与退役状态核对 V59

工作日期：2026-12-29，America/New_York。固定源码：`660e56ddb933c9a30740599d86ea932d07dc6f5e`。本增量审阅现有标准库接入、功能正确性、编码大小、状态区分和历史互操作证据。未进行密码原语分析、困难性评估或量子攻击研究；新密码学或原生程序执行次数为 0。

## 一、结论与实际完成度

**当前有可定位的 ML-DSA 标准库接入、严格的 TPQ1/CPQ1 编码、候选验证接口和配置退役数据结构；整链迁移资格仍未完成。** 关键差距在于真实 Owner 的授权状态、持续预算、激活与历史回放、持久化和端到端验收。验签函数返回成功，并不构成这些条件全部成立的证据。

固定版本的四件核心文件与旧 `53a90ad66b224db9d5095ba3efdadc7319ad8423` 中对应文件逐字相同，合计 79,997 B。这允许确认这四件实现的历史字节身份；旧构建环境、依赖锁定、其余源码、Owner 状态及整个节点的执行资格仍需分别核对。当前全树的新执行数为 0。

| 层次 | 已读到的具体实现或记录 | 本次可作出的判断 | 尚需闭合的条件 |
|---|---|---|---|
| 原语库接入 | RustCrypto `ml-dsa` 验证器；可选 OpenSSL 签名器 | 有具体代码及历史互操作记录 | 当前完整构建与目标环境的互操作执行 |
| TPQ1 边界 | 固定头、签名尺寸、严格 SPKI、网络及 Owner 上下文检查 | 编码与调用前检查可逐项定位 | 调用者提供的信任根及实际权限状态 |
| CPQ1 候选 | 固定外部公钥集合、完整消息签名、预扣预算 | 候选观察接口已实现 | 真实 Owner 的长期预算和消费路径 |
| 配置退役 | 当前与历史类型分离、有限历史表、退役区间检查 | 在已构造状态上的功能语义可核对 | 已授权状态的形成、持久化、重启及升级闭环 |
| TLS 开发入口 | 固定文档描述 loopback 接入及密钥配置 | 有具体设计与待验收门槛 | 本次未独审其全部生产代码，未执行原生或公网测试 |
| 整链资格 | 原记录仍为 HOLD，49 项原生控制未执行 | B27 保持开放 | 同一版本的完整授权面与普通节点验收 |

本报告固定读取 13 件当前文件，共 414,657 B，并读取 4 件历史对应文件。逐文件 byte/hash、完整或选择性审阅范围在 `SOURCE_INDEX_V59.json`。这些字节数包括文档和历史记录，不能当作全仓语义覆盖率。

## 二、标准库接入与 TPQ1 处理边界

`trnm-crypto-primitives` 的依赖声明包括 `ml-dsa = 0.1.1`、`zeroize = 1.9.1` 和可选 `openssl = 0.10.81`；默认 feature 集为空。标准验证入口使用 RustCrypto 实现，可选签名入口通过 OpenSSL 提供实现。外部版本范围声明本身不等于本次完成了依赖锁定或构建。

`pq_auth.rs` 的 ML-DSA-65 验证器接收严格编码的 SPKI：总长 1,974 B，其中固定 DER 前缀 22 B、原始公钥 1,952 B。调用端先提供固定公钥及 key ID；key ID 是查找标识，不是可以替代公钥或授权状态的材料。验证器保留完整 SPKI，签名必须为 3,309 B，签名消息受 65,536 B 上限约束。

`verify_tpq1` 先检查预期网络、Owner 上下文、代次、序号、期限、载荷承诺等帧条件，再调用真实验证器。TPQ1 路径使用 Pure ML-DSA 和空 context。更底层的显式 context 接口受 255 B 长度限制；当前读取的 TPQ1 路径没有自动改用另一算法或另一 context 的分支。返回的观察值采用借用且字段受封装约束，但它仍要求调用者把结果接入权限、重放和结算状态。

签名器保存自有签名密钥，种子由 `Zeroizing` 包装，类型不提供 Clone。可选 OpenSSL 路径检查算法和版本，以无外部摘要的一次性签名接口处理完整消息，并由规范验证器检查生成结果。这是接入契约的源码观察；没有因此证明签名运行环境或所有内存副本均满足额外条件。

官方 FIPS 204 页面给出了 ML-DSA 标准的正式发布入口。OpenSSL 3.5 的 ML-DSA 接口文档说明一次性签名、Pure 模式和 context 参数的使用方式。本报告只用它们核对接口语义，不从标准名称推导整链资格。来源：[FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)、[OpenSSL EVP_SIGNATURE-ML-DSA](https://docs.openssl.org/3.5/man7/EVP_SIGNATURE-ML-DSA/)。

`pq_frame.rs` 中 TPQ1 固定未签名部分为 176 B；加 2 B 签名长度和 3,309 B 签名，完整固定帧为 **3,487 B**。载荷承诺使用 48 B SHA-384 输出，载荷输入受 64 MiB 上限约束；key ID 使用 32 B SHA-256 输出。这里核对的是现有字段、调用和长度，不评估原语困难性。

期限检查拒绝 `now > expiry`，因此边界时刻 `now == expiry` 仍可通过这一项检查。网络、Owner 上下文和生命周期预期来自调用者。`preflight` 只完成解析及条件匹配，不等同于成功验签，也不等同于权限授予。旧过渡文档中的 2,048 B 原型限制不能套用为当前 NPQ6 或全部 Owner 的消息限额。

源码：[Cargo.toml](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-crypto-primitives/Cargo.toml)、[pq_auth.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-crypto-primitives/src/pq_auth.rs)、[pq_frame.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-protocol/src/pq_frame.rs)。

## 三、CPQ1 候选验签、预算与真实 Owner 的连接

`pq_profile_auth.rs` 接受候选 ML-DSA-65 或 ML-DSA-87 配置，拒绝将 legacy 配置当成候选。固定公钥集合由外部提供，人数范围为 1 至 8；代码按完整配置下的 commitment ID 排序，拒绝重复标识。来包中的材料不能自行决定可信公钥集合。

验证入口先按 wire 字节数和预期验证次数扣记预算，再匹配预期配置与解析消息，随后要求全部固定签名者对同一完整规范消息验证成功。异常或验证失败也消耗已扣记预算。返回类型是 `CandidateSignatureObservation`，不会自动变成 `CurrentProfile` 或真实 Owner 的生效状态。

在单个 `CandidateVerificationBudget` 对象上，可得如下功能性质：

1. 每次获准继续的调用前缀累计验证尝试不超过 64，累计 wire 字节不超过 8 MiB。
2. 首次超限会设置 `exhausted`；后续调用继续拒绝。
3. 计数先扣记再检查。造成超限的那次调用可以使内部计数超过门槛，所以不能写成“任意状态下计数恒不超过 64”。
4. 这个接口本身不能阻止外部 Owner 构造另一个全新预算对象。长期累计预算必须由调用者的同一生命周期状态维持。

因此，预算实现应被保留，并把后续工作集中在真实消费路径：谁创建和持有预算对象、重试是否复用、失败如何结算、重启是否恢复、权限撤销后能否继续消费。当前报告没有这些路径的实际端到端执行，不能关闭相关 Owner 义务。

源码：[pq_profile_auth.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-crypto-primitives/src/pq_profile_auth.rs)、[crypto_profile.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-protocol/src/crypto_profile.rs)。

## 四、统一配置与退役语义

`crypto_profile.rs` 的规范配置编码包括 profile/algorithm、签名模式、编码约定、网络、参数、genesis、scope、协议版本、激活高度及可选退役高度。候选编码还纳入实际消息域、magic、字段顺序约定、purpose 表以及具体资源上限；legacy 编码从现有 account/peer 常量和角色表生成。配置 ID 使用 SHA-512 的 64 B 输出。

这些字段共同参与配置标识，应用程序比较完整规范配置的 ID，而不是仅凭算法名选择配置。本次没有把这种标识用途转述为底层原语性质证明。读取 registry 的序列化代码，也不意味着其引用的每个 account/peer Owner 或 native-work 实现已获得独立语义与执行审计。

配置接收端比较预期 descriptor；来包不能自行挑选一个 descriptor 使自己变为当前配置。legacy account 只允许已注册的 2 至 6 版，peer 允许对应已注册版本；未注册 legacy scope 拒绝绑定。两个候选配置在 `select_current` 中均拒绝成为当前生效配置。

`CurrentProfile` 与历史配置观察是不同的封装类型。使用时重新核对配置 ID、generation 与当前高度。历史表限制为 16 项；检查非零代次、同一网络/genesis/scope、唯一 ID、非重叠区间，以及退役终点不晚于当前激活边界。历史记录允许参数集和协议版本不同，不能错误地要求它们与当前完全相等。

对单条旧 descriptor，可以写出一个有限且明确的退役性质。设旧有效区间为 $I=[a,r)$，没有原退役高度时取 $r=+\infty$；设接纳的有效退役高度为 $e$。代码要求 $a<e$，有原上界时还要求 $e\le r$，因此新的历史有效区间为：

$$I_{\mathrm{retired}}=[a,e)\subseteq I.$$

这个包含关系说明有效退役操作不会延长旧 descriptor 的有效区间。原 descriptor 及其 ID 保留，避免通过修改旧 descriptor 本身改变历史身份。它的前提是：调用者已持有真实且经过授权的配置状态；本包含关系没有证明那份状态的授权来源、事务持久性、崩溃恢复或跨节点一致性。

因而，当前与历史类型分离及有限退役表可以继续使用。上线门槛应要求同一真实 Owner 在授权配置、状态落盘、重启恢复和历史回放中维持这些条件，不能用独立 registry 单元测试代替。

源码：[crypto_profile.rs](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/trillionnium/crates/trnm-protocol/src/crypto_profile.rs)。当前固定源码 41,595 B；4 件历史对照文件均与当前内容相同，身份见 source index。

## 五、编码大小与吞吐核算

从 CPQ1 当前编码器可精确核算消息与 wire 大小。设签名者数为 $m$、载荷字节数为 $p$、单个公钥和签名字节数为 $K,S$。域长 31 B，固定头部合计 207 B，每个 commitment ID 为 64 B，则：

$$M=207+64m+p,\qquad W=8+M+m(8+K+S).$$

其中 $1\le m\le8$，完整签名消息 $M\le65{,}536$，wire $W\le131{,}072$。ML-DSA-65 使用 $K=1{,}952,S=3{,}309$，每名签名者的外层公钥/签名记录为 5,269 B；ML-DSA-87 使用 $K=2{,}592,S=4{,}627$，对应 7,227 B。固定 payload 时还须计入消息内新增的 64 B commitment，完整 wire 增量分别为 5,333 B 和 7,291 B；仅在完整消息长度 $M$ 固定、payload 相应减少时，增量才为 5,269 B 和 7,227 B。

| 签名者 | 载荷 B | 签名消息 B | CPQ1-65 wire B | CPQ1-87 wire B |
|---:|---:|---:|---:|---:|
| 1 | 4,096 | 4,367 | 9,644 | 11,602 |
| 1 | 65,265 | 65,536 | 70,813 | 72,771 |
| 8 | 4,096 | 4,815 | 46,975 | 62,639 |
| 8 | 64,817 | 65,536 | 107,696 | 123,360 |

完整 16 行、两种配置的 32 组整数核算位于 `CPQ1_ENCODING_ARITHMETIC_V59.json`。它们由字段长度相加得到，属于编码核算，**没有执行密码程序或吞吐基准**。CPQ1 的候选限额也不能替代 TPQ1、TRNMCPB1 或其他生产接口的限额。

这项结果对系统架构有直接用途：模型块和权重数据不宜逐字塞入共识签名消息；可将固定模型 manifest、版本、Cell 引用和授权上下文作为控制消息，将实际大文件交给已有内容验证及分发层。具体接入仍须遵守当前协议和 Owner 契约，本文没有改变生产 wire 格式。

性能测量要分别保留 wire 字节、预留的验证尝试、实际进入的库调用、成功返回的观察和完成持久化的 Owner 操作。热验签耗时的倒数不能换算为整链 TPS；同样，候选预算准许的次数不等于成功训练更新数。整链吞吐还受传播、排队、持久化、权限检查、验证、模型分发和最终接纳制约。

## 六、历史执行记录的正确归属

### 6.1 退役实现原记录

读取的 `retirement-53a90ad6/reproduction.json` 固定被测提交 `53a90ad66b224db9d5095ba3efdadc7319ad8423`、被测树 `6e8ed831672296129672df51f814abba05ea3355`。文件完整身份为 231,447 B、SHA-256 `890b3c7cc03f6e027453127e94c82f9ba5f181f029f0171335287778b1b2fc3e`。

在 32 条已记录命令中，30 条 exit 0、2 条 exit 101；两条失败为节点构建 retry1/retry2。原 `m06-integrations.json` 与 `node-build.json` 的不可读/零字节回执仍保留为未知，不用后来成功命令补写它们的终态。

组件测试摘要为 crypto 143 passed，protocol 102 passed、2 ignored；M06 units 为 15 passed、105 filtered，M06 integrations 为 44 passed。这些是原记录中的不同命令摘要，不能把 ignored、filtered 或未执行项计为成功。

更关键的是：原生控制清单要求 49 项，**executed=0、passed=0、complete=false、binary=null**。记录同时保留 `candidate_87_activated=false`、`native_acceptance_complete=false`、`full_node_regression_claimed=false`、`whole_chain_pq_qualified=false`，整体状态 HOLD。旧组件成功没有自动关闭这些门槛。

原 README 还记录了互操作的接受/预期拒绝计数和前端限制。本次读取 JSON 身份与命令/计数字段，没有独立取得并重放该归档全部 raw logs。`HISTORICAL_EXECUTION_PROJECTION_V59.json` 保存了这一区分以及 32 条命令的原日志 pins。

来源：[retirement README](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/crypto-profile-20261104/retirement-53a90ad6/README.md)、[reproduction.json](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/crypto-profile-20261104/retirement-53a90ad6/reproduction.json)。

### 6.2 CPQ1 后续记录

`cpq1-owner-continuation/REPRODUCE.md` 的原被测提交是 `13986046c9c0e0e3d0d1c76b399bea11878e0ab6`。文档记录 32 场景、352 个测量组和 22,528 个原始值，以及单向 Rust→OpenSSL 的 120 接受、360 预期拒绝和独立 context 控制。

这些历史数字属于原文记录，不能升级为本次新执行、双向全部互操作、普通节点验收或同负载下的性能排序。该文档仍保留旧节点构建失败及 Owner 控制未新增执行的边界。4 件文件相同不足以把旧完整树的执行资格转给当前完整树。

来源：[CPQ1 REPRODUCE](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/evidence/crypto-profile-20261104/cpq1-owner-continuation/REPRODUCE.md)。

## 七、授权面、TLS 与下一步实施

`pq_authority_surface_scan.py` 已全文审阅，未执行本次扫描。它把关键路径、关键词和迁移状态作为检查材料，结果条件仍包含 `HOLD_INCOMPLETE_AUTHORITY_TRACING`。关键词命中并不是动态可达性证明，也不能覆盖 Rust 之外的全部授权路径。搜索到 classical、mixed 和 PQ 相关代码，只能作为继续定位调用链的入口。

`NATIVE_PQ_TLS_LOOPBACK_V1.md` 描述了可选开发入口、固定证书/公钥配置和 TLS 1.3 使用方式，包括 X25519MLKEM768、ML-DSA-65、AES-256-GCM/SHA-384、禁用会话复用以及单独的握手和密文字节限制。本文完整读取该文档，未将其引用的每个生产实现都视为已独审，更没有把 loopback 文档当作实际公网实验。文档所列原生门槛仍应保留。

来源：[authority scan](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/scripts/ci/pq_authority_surface_scan.py)、[TLS loopback 文档](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/660e56ddb933c9a30740599d86ea932d07dc6f5e/docs/security/NATIVE_PQ_TLS_LOOPBACK_V1.md)。

工程顺序应围绕现有实现补齐连续消费路径：

1. 固定每个实际 Owner 的当前 profile、可信 key roster、权限与撤销状态，以及它从何处取得这些已授权状态。
2. 把累计预算、请求身份、重试、失败收费和重启恢复留在同一 Owner 生命周期；候选验证 observation 只能经显式消费接口产生后续作用。
3. 先恢复普通节点的完整构建与原 49 项控制，再按同一被测提交、依赖和运行配置记录原始终态；旧未知回执保留原身份处理。
4. 对控制消息与权重数据分别测量：签名/帧/Owner 成本、权重发现/下载/缓存/加载成本，以及二者连接后的实际提交延迟和有效模型更新数。
5. 以真实的完整授权面和节点回归结果更新迁移状态。B27 的原验收条件、生产资格和全链声明保持不变，直到所需证据齐备。

本增量完成的是源码语义核对、历史归属核对与精确编码核算。它为上述工程工作提供可复核输入，未修改任何生产密码学代码或配置。
