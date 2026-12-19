# Joint observation 参考接口与唯一精确验收协议

状态：候选源码已冻结；未 AST、import、运行任一 fixture。只新增研究目录接口，不改现有 Rust V1、消费者或原科学结果。执行仅由 root 在源码独审后授权一次。

## 精确身份与用途

- 核心 `joint_observation_reference.py`：`9995843bae0263dca2ed302b2681c467df689867`；268行、10721B、SHA256 `4fb042eb615dfa69fd4e5babb390ea69b2b79b57c54144e120aeb875450eb18d`。
- 验证器 `verify_joint_observation.py`：`7a65852076344a496ae8316e6037603d7d4a93bd`；280行、14067B、SHA256 `b52d8c858568a94d584b9f7362df76e8e159bbed96ed81390a6631f2fb1c0331`。核心 bytes/SHA/Git 在同次读取后检查并 compile；不 import 外部 Rust、Torch、NumPy、科学源或未知插件。
- 设计与源码范围：`JOINT_OBSERVATION_API_PLAN_ZH.md`，`b95574e04aed3ea98095bb11374fd20098115911`。
- Rust 原世界模型 `556313af114ccfcc3e1215f4da8cd20529f9ae24`；原 tests `290d18a6a5fa4b9c9c16f0bdb8126dcb52ac5a58`；原 wrapper `7ae41bc0310d08ebb7bfb2913c4da60f805b3615`；StableId `5dd1c69efc956909c17662932ce08daf973c178c`；Digest32 `c85e530f710878c4e0bcaaf58b3e0908a19e5b06`，固定8e49 tree，均已实际读取相关全文。未声称执行 Rust conformance。

旧风险中性摘要不是 bug。新接口只填补从原 joint observation 到非线性 target 的数据通路。真实环境/总体置信、可观测充分状态、terminal completion、driver正确性不由此门自动证明。

## 输入、输出与身份合同

1. 参考 wire 与 WorldModelSampleV1 六字段一一对应；`outcome` 必须为原 FixedQ32 整数 raw，范围[-2^32,2^32]，拒bool/float。这不是声称 Rust 已有该JSON serde。
2. StableId采用实读的 stable-v1 ASCII语法与128字节限制；evidence/dataset/contract为非零64位小写hex。row_digest复用实际Rust framing与SHA256；新model/target使用独立research domain，不冒充旧artifact digest。
3. 最多16384 rows；每cell最多1024个(next_state,outcome)联合原子。fit先冻结外层rows，再复制每条字典后验证；target同样先冻结外层及每条四元组。随后保留全局sample/evidence唯一性，排序确定，相同联合键才合并。调用者仍须提供稳定输入；这些局部快照不承诺跨全部rows的并发事务或敌对线程隔离。旧V1接受域与输出不变。
4. 模型/target为不可变dataclass；每次预测核调用者冻结identity及内部完整payload。expected model/target pins须由外部可信合同提供；重算hash只验证本次payload一致，不证明原rows/provenance或continuation语义。此处非安全沙箱。所有backup明确synthetic=true/authority_mask=0。
5. target table逐原子给精确Fraction上下界，绑定semantic/continuation/operator身份，必须恰好覆盖查询cell的全部联合原子。partition下界严格正；phi可为负。retained整数分子/分母各≤4096bit，超界拒绝；不clip、不改目标、不丢row。
6. 没有terminal自动猜测。continuation由冻结profile提供；一般隐藏过去reward须先满足已审信息态合同。这里不加载decoder/外部scorer，也不把任何下游hash称真实quality证据。`phi_expectation`只实现固定经验law上的逐原子变换与求均值；一般非线性NDU若在期望之外另有driver，必须另接该外层操作。

每cell的联合原子质量严格为 count/sample_count，非负且总和1。因此若冻结逐原子真值落在所给区间，backup的两端正好是上下端点的该经验加权均值，覆盖经验备份。该结论不使用总体分布、独立性或估计置信假设；不能据此把经验界提升为部署kernel界。

## 三组固定检查，全部首次冻结

**G1 原三row与联合计数。** 复用原Rust fixture sample-1/state-b/raw10、sample-2/state-b/raw20、sample-3/state-c/raw30；原mean raw20及两个Q32概率words2863311531/1431655765必须保持。按冻结V(b)=1/2,V(c)=1/4，exact empirical affine backup为20/2^32+5/12；旧Q32投影只多1/(12·2^32)，不把其舍入差叫语义错误。输入反序identity不变。同一fixture额外把sample-2 raw改10，专验重复联合键count2/1，避免全部count1掩盖unique-atom平均错误。另对原target施加±1/16外包，精确均值外包同幅宽。G1正backup3次。

**G2 两环境、三个冻结算子。** 两等权rows依次是A:(x,+1),(y,-1)，B:(x,-1),(y,+1)，用合法raw±2^32；样本/evidence标签位置不换。旧数值projection相同，新identity不同。固定V(x)=0,V(y)=1：affine r+V两者均1/2；Phi(r,v)=r+(1+r)v在r∈[-1,1]对v单调，两个备份分别0和1。固定eta=log2、Z(x)=1,Z(y)=1/2，exp因子严格为1/2或2，不调用浮点exp，partitions为3/4、9/8；相对确定回报0的partition1，动作排序翻转。直接逐row求和与联合atom求和及手算常数三方一致。G2正backup6次。

**G3 11个必要拒绝。** duplicate sample、duplicate evidence、bool outcome、超[-2^32,2^32]、unsupported pair、missing continuation atom、semantic contract swap、保持质量但篡改joint outcome、破坏row质量、continuation identity swap、partition lower=0。每条要求准确错误原因；不是任意异常都算通过。

总量：3组；5次成功model构建（含一次原rows反序）；9次正backup；11拒绝。均为固定有理接口病例，不是独立科学重复；没有学参数、样本选择、数值求积、随机性或自然模型运行。

## 有界运行与原件

继承已审一次性框架：whole10秒、CPU软5/硬6秒、共享2秒清理、RSS256MiB观察阈值、完整task输出2MiB；不把观察RSS写成AS/cgroup硬隔离。具体新runner仅适配pins/CLI/schema后再独审，不在本次候选自建新资源框架。输出必须保留失败及partial current group；不得自动重试、删病例或改阈值。

唯一调用形状：`python -I -B verify_joint_observation.py --source joint_observation_reference.py --output verification.json`。父进程固定绝对路径与源快照；验证器检查optimization=0，同次raw身份→compile，结束再复核source。verification最多262144B；完整输入row、结果Fraction分子分母字符串、原projection、错误原因、source前后身份均保留。各target函数和有理常数由冻结源码完整定义；三种不同continuation分别使用不同身份，不把value与partition表混用。源过大/身份变化/输出已存在均拒绝。

通过只表示上述参考接口与固定精确病例通过。它不升级为Rust库已更改、实环境NDU已接入、总体kernel已校准、一般递归driver已实现、或训练带来收益。迁移前仍需owning crate采用并列typed API和相应Rust检查；不改未审消费者。
