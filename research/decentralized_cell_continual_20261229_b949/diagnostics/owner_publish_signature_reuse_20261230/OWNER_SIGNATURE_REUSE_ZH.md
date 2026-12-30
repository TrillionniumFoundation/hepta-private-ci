# 真实owner发布准备超时：相同签名输入的有界成功结果复用

日期：2026-12-30（America/New_York）。源码基线b05b25b1fd5481637bcc5d2122c0f88c82228bd7；实现[4f3f4a641b85f9a2eb743bb6a134c04047b56d06](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4f3f4a641b85f9a2eb743bb6a134c04047b56d06)，分支perf/owner-exact-signature-reuse-20261230-b949。本文只处理既有密码库的正确使用和性能工程，不改变算法、信任来源、授权或生产采用路径。

## 1. 实际失败和已能定位的范围

[原生b05检查点](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/4195f9c6841e8089a19ff9c2832b0171c151cda7/research/decentralized_cell_continual_20261229_b949/integration_20261230/native_b05b25_mac)记录learning-artifacts 210执行、209通过、1超时、2既有skipped。唯一失败仍是257次真实发布构造256/257节点边界的case，原60秒规则没有变化。

| 尝试 | 第64次累计prepare / publish / elapsed | 第128次累计prepare / publish / elapsed | 终止 |
| --- | --- | --- | --- |
| 1 | 0.124939 / 21.735428626 / 22.018986208秒 | 0.319016203 / 50.619199832 / 51.09750675秒 | 60.019秒 |
| 2 | 0.142096 / 13.014346958 / 13.191093875秒 | 0.351434464 / 47.187949587 / 47.586089625秒 | 60.026秒 |

两次均尚未进入view_256。密集97节点边界实际通过36.357秒。完整artifacts日志118815字节，SHA-256为389083a437b179d7d4d1ffe8ba62531ce62c68e7079b32f031a58d6d1ca0e5f4；它由provider独立原生队列执行，不是本补丁的测试结果。聚合计时已定位到publish，尚未把各子阶段时间拆开，不能据此声称全部成本来自fsync或签名。

## 2. 真实调用与精确计数

固定源码[owner_service.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-learning-artifacts/src/owner_service.rs)的publish_inner先发现CURRENT并读取前驱，再执行原Prepared→PayloadDurable→RegistryDurable→WitnessDurable→Acknowledged事务。[owner_host.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-learning-artifacts/src/owner_host.rs)在写witness前、写head后以及ACK前继续发现CURRENT。[owner_current_reader.rs](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b05b25b1fd5481637bcc5d2122c0f88c82228bd7/codex-rs/hepta-learning-artifacts/src/owner_current_reader.rs)每次从真实目录读取全部head、重建链、严格验证历史签名、检查最新signer和时间、核对独立floor。

对本case的普通新发布第n项（此前n−1项已完整ACK，无重试、无额外目录项、无独立floor），4次发现分别读旧链2次和新链2次，合计4n−2条head记录及其严格签名检查。257项合计2×257²=132098次。旧代码另在每项发布中验证writer lease 9次、请求head 1次、新head 1次；这些与历史链检查相加是134925次严格验证调用，不包含open和夹具prepare。

recover_registry_by_head每次扫描此前所有五阶段checkpoint。该夹具中合计5×257×256/2=164480个checkpoint读；这不是任意生产目录的全量上限。每项普通新发布写5个checkpoint、full V2 body、payload、registry snapshot、witness和signed head，共10个新文件；Unix路径各自包含文件同步和父目录同步，共20个同步点。257项共有5140个同步点，尚无单次同步耗时测量，不能把调用数冒充墙钟下界。

本补丁只去除相同完整输入的重复严格验签。文件/目录读取、链遍历、checkpoint扫描、snapshot读写、原持久化次序与全部同步点均保留。

## 3. 最小实现与等价性

新增私有owner_signature_memo.rs，接在原ArtifactOwnerVerifierV1的两个严格验签调用点：writer lease与signed head。memo的键包含完整32字节公钥、完整消息字节和完整64字节签名；不以摘要、文件名、调用者布尔值或来源绑定hash代替该键。

令原verify_strict对输入x的结果为V(x)。memo初始为空，只有真正执行原严格验证并得到成功后才允许插入x。因此任意时刻，memo中的每项都对应此前成功的同一个完整输入。命中时复用该确定性谓词的成功值；未命中、无锁、超尺寸或容量满时继续调用原严格验证。失败输入永不写入。并发重复miss最多重复工作，不产生未验证项。

原调用中的scope、role/signing key context、authority epoch、issued/expires/revoked_at检查仍先执行；后续witness要求、generation、predecessor、fork、最新时间、独立floor与存储绑定仍照旧执行。签名成功只是既有检查之一。它不等于当前授权、当前来源准入、合法链或采用成功。

具体资源与失败语义：

- 最多4096个成功输入；每个保留键的公钥+消息+签名总字节≤16384。保留原始键字节合计≤64MiB，另有树节点、Vec、同步对象等内存开销；不把64MiB声称为全进程内存上限。
- 使用try_lock；锁忙或poison不阻塞验签，也不成为额外拒绝原因。严格验证期间不持memo锁。
- 超尺寸输入继续原验证，只是不保留；容量满时同样验证，不引入新的协议容量拒绝。
- 克隆同一不可变verifier可以共享memo；新owner/新trust构造新的verifier。实际head/lease角色和上下文从原信任配置检查，不能由memo提供。
- memo不保存文件读取结果、CURRENT、registry、DAG、withdrawal frontier或准入结论。历史文件被删除、签名/消息被改、来源撤回、当前signer到期或撤销时，原拒绝路径仍执行。

在本夹具的单线程、无锁争用、合法输入都可容纳的条件下，host内部首次writer lease和每个新head各需一次严格验证；service.authenticate_head仍独立验证每个请求。这个条件模型下open+257项发布的严格调用数为1+2×257=515，夹具prepare的已验证同一lease也可复用。这个计数是代码路径推导，不是原生耗时测量；争用/满容量/冷reader会增加实际验证次数。

## 4. 已登记的真实回归与验证状态

新增测试均未在本分支运行；源码已经过原just fmt和git diff --check的隔离检查。后续由唯一Mac原生队列对root组合后的固定源执行，不能把格式成功、Rust解析或测试登记写成测试通过。

单元过滤owner_host::signature_memo::tests有3项，调用原严格验证并以独立测试闭包计数：完整重复输入只检查一次；改变消息、公钥或签名必须重新严格检查且失败不入memo；锁忙与单键超尺寸继续严格检查；4096条真实有效输入后，新有效输入仍验证成功且不越过容量。计数不是生产全局计数器。

真实owner过滤owner_service::tests::signature_memo有4项：

1. 两次真实发布后暖CURRENT：历史签名变化、消息变化、历史文件删除均拒绝；恢复真实字节及文件权限后可冷重开；冷开后的历史篡改仍拒绝。
2. 暖签名后分别触发current signer到期、signer撤销时间以及witness到期，全部仍拒绝。
3. 暖writer lease后在新发布中越过租约到期，拒绝且不留下新的Prepared；仍有效的旧signed head可只读读取。
4. 暖真实V2消费后安装原owner的withdrawal frontier，原视图重验和新消费都拒绝；冷重开仍拒绝，历史ACK保持可读。撤回凭据明确是夹具，不证明外部来源同意；本测试不新增生产lifecycle publisher。

所有fixture使用原publish、current_registry_view/current_artifact_view_v2、install_withdrawal_frontier和原持久文件。原257节点边界、97节点稠密边界、完整数量与60秒timeout没有缩小或提高。

## 5. 记录与未闭合项

五个源码文件与逐文件blob、SHA-256保存在SOURCE_AND_FORMAT_EVIDENCE.json。最终格式job为1a2c8ac5f30-49c7-2750b；135697字节stdout、0字节stderr已按全部byte cursor读回且无截断，原完整输出保存在ISOLATED_FORMAT.log。该临时工作树仅供原formatter选择改动文件，不是上游完整构建或发布工作树。

此前CURRENT快照复用与Register索引优化没有解决b05的257次发布setup超时。本补丁也尚未证明解决；只有同样原生条件下重新运行才能判断。外层O(N²)历史文件/目录读取、checkpoint全目录扫描与20个同步点/次的持久化成本仍然存在。生产dataset撤回→signed CURRENT写入口、真实serving adoption、普通在线训练入口和任意Cell circuit端口不因本优化而闭合。
