# 安全组合研究工件的采用、冷消费与回滚

这里实现独立的 Linux 单机研究 store。它先完成隔离测试夹具的机械验证，随后使用真正通过预冻结新面板的科学 FINAL，在新的 qualified_research store 中完成采用、三个独立进程冷消费、回滚及迟到精确重试。两条验证分别记账。生产模型和原单模型 `NoUpdate` 均未改动。

模块复用 `PhaseContextOwner`、固定 C4 消费者、gate V2 和安全输出规则。它没有实现 NDU 的三动作原生接口，也没有接入 Rust HeptaCell daemon 或分布式事务。NDU 已有真实 ordinary Cell 研究 store；这里借鉴其中父版本核对、外部评价绑定、cooperative flock、fsync 和冷重开合同，采用不同的工件与状态 schema。

## 两类工件

| bundle kind | 实际参数 | 前向结构 | 采用资格 |
|---|---:|---|---|
| `parent_only` | 25 个原始 F32，100 字节参数 | 原 C4 Model | 初始化和回滚的固定父工件 |
| `safe_composite` | 有序父/候选共 50 个原始 F32，200 字节参数 | 两个 Model、各半先验 Bayes gate、固定 `1999/2000` 安全层 | 完整科学最终执行决定接受，或明确隔离的测试模式 |

JSON、固定程序、状态和先验另占空间；50 F32 不是完整内存，也不是单个 25 F32 模型的新权重。bundle 内嵌真实工件字节、各自模型身份、源码摘要、gate 描述及冻结 safe descriptor。冷读重新核对次序和 F32 字节，不用教师参数选模型。

父工件 SHA256 为 `e26f498a27904255cc8f620e459def05095633b28cb6f008e7c8e434be853b9b`，候选为 `de3f46c59f5470dfb73da3d2428a394981cf5e7011fcfdedcf1bdc5a0a27c45e`。质量协议为 `4288a53940e232fe3809923fdc288142e768bfe96b8a3796f2e7a5d05711179f`；gate 和安全源沿用该协议，不调 prior 或阈值。

## 资格与事务

`qualified_research` 只接受完整原始运行目录。它核对 `FINAL_EXECUTION_DECISION.json` 精确摘要、成功阶段、完成标志、冻结协议、输入/标签/预测压缩原件摘要、实际调用数、完整组数和科学回执，再从已保存 aggregate metrics 核对原先 14 个门。为检查完整性，它会读取标签文件字节计算摘要，但不解析标签、不重评分或重跑任务。逐行预测与标签评分由独立复核器负责。

缺失/失败最终决定、仅有 raw `ADOPTION_RESULT`、错误协议/工件或失败门均拒绝。`test_only` 使用独立 fixture schema；成功回执明确 `scientific_adoption=false`，不能升级为真实科学模式，也不能使测试 fixture 通过真实模式检查。

操作绑定 store id、模式、协议、期望父 bundle、当前 bundle、revision、operation id、目标和评价摘要。同 id 同语义返回旧回执，同 id 改语义拒绝。精确重试先于 stale 判断，因此回滚后迟到的 adoption 重试只返回历史回执，不重新激活安全组合。回执的 `active_bundle_id_after` 表示当时提交状态；当前状态必须另读 snapshot。

唯一权威 `state.json` 同时包含不可变 bundle、revision、活动指针和操作回执。持有 flock 后写临时文件并 fsync，随后 os.replace，再 fsync 目录，没有分开更新的 pointer/journal。冻结历史上限为 8 次提交；满时拒绝新操作，不删除重试身份。若要改变上限，需要新协议，不能改已冻结版本。

该合同要求调用者拥有本地目录、写者合作使用 flock。它不认证远端 provider，不抵御恶意直接改写文件的主机用户，不支持多机共享锁，也没有实际断电验证。replace 后目录 fsync 报错表示持久性未决，必须以原 operation 精确重试核对，不改 id 重提。失败临时文件保留。

## 冷消费

全新进程从磁盘读当前 bundle、重新加载原 Model，构造既有 PhaseContextOwner，从 initial 重放全部普通历史。没有外部 checkpoint 导入。caller context 只绑定流归属；gate 仅按观察似然更新，安全层仅读取父和 gate 概率。

owner token 的 legacy `model_id` 在此桥接中明确承载 bundle 身份；回执另列真实 cell 工件摘要。epoch 等于 store revision 加一。冷消费者在重放前后比较完整 snapshot，版本改变则拒绝输出。回滚也重新 initial 和重放，不沿用候选 posterior。

安全组合要求 Linux 当前线程 fegetround 为 0 且满足 binary64 格式；这不等于所有外部数值库线程的全局舍入保证。`np.log/log1p` 评分、补数舍入和理论界的区别沿用冻结质量协议及其证明。

## 已完成的机械验证

`mechanical_results_v1/MECHANICAL_RESULTS.json` 记录 56 项通过、35 个子进程、22.36 秒。三个实际冷消费进程的 PID 为 22、67、121，依次重放父模型、测试安全组合、回滚父模型。其他子进程只做事务控制，没有模型前向。

| 阶段 | 原有历史重放数 | Model initial | Model observe | Model forecast | 安全层调用 |
|---|---:|---:|---:|---:|---:|
| 父模型冷读 | 12 | 12 | 284 | 12 | 0 |
| 安全组合冷读 | 12 | 24 | 568 | 24 | 12 |
| 回滚父模型冷读 | 12 | 12 | 284 | 12 | 0 |
| 合计 | 36 次重放、12 条不同既有历史 | 48 | 1136 | 48 | 12 |

新独立样本为 0；本轮机械验证没有读取任务标签。没有新增参考前向：父与安全输出对照此前保存的性能原件，逐值相同；回滚前后的父输出也逐值相同。失败操作原件均保留，拒绝没有改变 store 状态。

覆盖包括：失败/缺失资格、replace 前故障、同操作重试、冲突操作、过期 parent/revision、错 store、过期冷 snapshot、回滚、迟到 adoption 重试、真实模式拒绝测试 fixture、仅 raw score 拒绝、两个独立写进程竞争仅一项提交、历史满时拒绝新写、满历史精确重试、工件字节变更拒绝。这些是机械检查，不能算成 56 个新的科学实验。

首次冻结尝试因外部历史 JSON 保留原排版而未通过 canonical parser，发生在 STORE_PROTOCOL 建立之前，Model 调用为 0。失败源码、部分生成工件和说明位于 `failures/freeze_initial/`。修复只让外部既有 JSON 按固定原字节摘要读取；store 自有状态、bundle 和回执仍要求 canonical encoding。历史字节没有改动。

机械验证完成后，共享 executor 离线导致首次 README 写入失败。恢复后确认 README 当时没有创建；胶囊、STORE_PROTOCOL、MECHANICAL_RESULTS 原 SHA 均匹配，未重跑任何科学数据。记录保存在 `failures/OFFLINE_README_WRITE.json`。

## 已完成的真实科学资格采用

固定实现 `989b92190e24bc7c2e5e39f52b6a432310139325` 已实际消费完整的 `OfflineCompositeAccepted` FINAL。科学面板是预冻结的新12,000条C4 episode，主方法14门通过；FINAL SHA256为 `e01af9b05f36c21908cf47d62d6fc71b131988e539fa347b10f01469ae0ddc2b`。它与原机械fixture使用不同store，原NoUpdate仍保留。

真实集成程序执行8个CLI阶段、55项检查，全部返回0，实际7.487872613秒。三个冷消费进程分别在父状态、科学采用后的safe状态、回滚父状态重开工件并重放同一组12条无标签历史。模型调用为48 initial、1136 observe、48 forecast，安全层12次；没有新增独立样本、解析标签或重新评分。父模型回滚前后输出逐值一致。

最终store处于revision2、父bundle活动。回滚后迟到的同操作精确重试只返回历史采用回执，未再次激活候选。原test_only store、旧NoUpdate和19件科学运行原件的字节均未改变。独立只读审查另有16项核对通过。

该结果闭合本地单机研究store的真实资格、冷消费和回滚路径；多机一致性、生产部署、原生HIA消费和断电持久性不由本次验证覆盖。新的证据概览见 `VALIDATION_STATUS.json`。完整原件在私有研究归档的 `composite_research_store/qualified_integration_v1/`，真实结果SHA256为 `7c946c9dcc8a68a3a55dfdc041497b700b5c0d8ba74088d97a84de33ed77d592`。

## 固定身份与运行

- STORE_PROTOCOL：`a1e5bf782f9bd58a0b4e29e25ae0ce04a1957ac13cbad62b115faed1ecde8cc1`。
- parent bundle：`e56a63221eb8a99a8cae9c83ddff734dff053d1aa6148ba9704f6cdab7dec58a`。
- safe bundle：`04ef0ffb9cecb1471841195e897ab80e3604734ffda646b12b60844fe3d6a40c`。
- MECHANICAL_RESULTS：`ee2f3f07048bd2d478bd5db6fff733534d8db8cca1147d7c3489a049f68f6ebe`。

`python mechanical_verify.py` 要求输出目录尚不存在；不能覆盖本轮原件重跑。实际研究入口为 `store_cli.py create/snapshot/apply/replay`，操作由 `ResearchStore.request` 构造。本轮科学证据实际来自本地 executor 的新独立质量面板，已接入新的 qualified_research store；没有复用测试 store，也没有伪造科学接受文件。原全局单模型 NoUpdate 保留。

新增实现分为 bundle_io、qualification、research_store、cold_consumer 和 store_cli；冻结与机械验证程序独立。每个新源码少于 250 行，可分批审阅。这里是 Python 研究适配器，未执行 Rust 编译或原生 daemon 集成验证。

## 一手来源与适用规范

原 Model：[hepta-private-ci@565e0daa](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/565e0daa7b861b4f1d2f731a4bc57c58f8fe5570/tools/hcsn/phase_type_stem_20270101/model.py)。已发布 owner/gate 工作：[4c949df3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4c949df34c56fe6cbd03400f3c16b2f24ca917a1)。NDU 合同源：[NDU@0ac7f92c native_edit_store.py](https://github.com/TrillionniumFoundation/NDU/blob/0ac7f92c397b8d2d0935bd4eb447dfc5f411831c/research/ndu_rl_continuation_20270101/cell_integration/native_edit_store.py)，blob `bab499e81b3851d9d52607a131328fe28a09251f`，仅只读借鉴，原实现没有复制进运行模块。

NDU 私有原文只放在 upstream 供私有归档，必须排除在公共源码 allowlist 之外。NDU 根、research、该研究目录和 cell_integration 的 AGENTS 查询均为 404。hepta-private-ci 根 AGENTS 已读，遵循 Python 3 规范；本模块明确为 Linux 专用，不声明跨平台锁语义。
