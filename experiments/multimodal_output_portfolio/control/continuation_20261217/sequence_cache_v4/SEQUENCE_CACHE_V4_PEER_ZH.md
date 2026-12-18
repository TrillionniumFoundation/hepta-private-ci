# Sequence cache V4：独立静态审阅

## 结论与范围

**PASS_STATIC_WITH_ACTUAL_BUILD_AND_TESTS_REQUIRED**。在单个存活 cache、可信 owner 提供 fence、原不可变对象接口的声明范围内，未发现新增外借计费、持久 fence 或真实 Reader 接线的静态阻断。
没有执行候选、AST、Rust 编译、测试、fix / fmt、H、VM / native 或 Git tree / commit / ref 操作。文本 / hash 核对不代替真实工具链运行。
固定基线为 `c3955df63675bcfdb759974d914d585e21980731`；本审阅未修改作者六件源码。

## 最终身份与实读范围

| 文件（codex-rs 下） | 最终 Git blob | 范围 |
|---|---|---|
| hepta-infer-core/src/sequence_feature_cache_v4.rs | `24f306931f843c53ea4e2eb1694c735c7f30b2ba` | 全 273 行 |
| hepta-infer-core/src/sequence_feature_cache_v4_tests.rs | `fa1d07aa4075e62f3f1143a78d998f4e1c93bf38` | 全 142 行 |
| hepta-infer-core/src/sequence_feature_v3.rs | `55bf53df54f361d91877c7ebfe34b2fc3a21019d` | 新 5 行及原生产 identity / build / getters / V3 cache |
| hepta-infer-worker-host/src/model_worker_sequence_cache_v4.rs | `cfa4eb239dae885daa679ec279c6d1267e68873f` | 全 29 行 |
| hepta-infer-worker-host/src/model_worker.rs | `ddbf4323e9854f54b23316ea242599d04d35ca79` | 新 4 行及相关 module / exports |
| hepta-infer-worker-host/src/model_worker_sequence_v3_tests.rs | `f28c3fb7ae9ec8773025ecae5ccfc52996fbce47` | 新 20 行及所用原 identity / snapshot / head / fence fixtures |

完整读最终合同 `20cd7c5b39f9efc0a90c060faeade985c8493430`（原全文 + 一处措辞差分），身份表 `83902ed10317ac2e7effeaeff16bc89399b2d2a4`；补丁 `2ceb6427d468bcdb77587440a7515a9b669e1c06` 用于定位增量。
实际取读固定基线原 Reader `898bca71741669dd388f1b8bf5bd68297c3509e9` 全 450 行，核完整签名、预算、计算及 DENY_ALL。
读取研究 S04 `82617b24b7e136e11ec88c6a68a9efd7f91f475b` 的 identity / 退休计费相关段，不把 main 旧 S04 当研究基线；Generation 的 Copy / Ord / 非零语义从 `5dd1c69efc956909c17662932ce08daf973c178c` 相应定义核实。
六源码的 UTF-8 bytes / lines / SHA256 均与最终身份表逐项相同。
删除 S12 新 5 行和 worker 新 4 行，分别逐字恢复 `685d53563195dcee0db482c67fbc1c15c4ffc6b2`、`b4112130bad55a3b2c2e1f5b0f411f96bb40c6c7`；reader tests 前 402 行等于 `b774de47bfc38520b82f67f36c3250936dd87683`，只追加 20 行。
合计新增 473 / 删除 0 行。最终 core 相对 `046829dc463c5cb0042320b5518af445ce9259ad` 仅改一条注释；合同也仅改“提前拒绝不承诺清理”一句，逆替换均逐字恢复。
作者来源表 `c543ef0fc8f1893ef1f177b34cb42c3ae39fc724` 与逆差记录 `64b8b4ecfbd774035aaec3615bed9c0740656cbc` 已读；本审阅不冒领该表其它 Cargo / Bazel / AGENTS 全文独审。

## 外借计费不变量

原 build 校验 shape、mask、坐标、值和 identity 后产生私有字段不可变对象；新增子模块没有增加公共可变数组入口。
活动项只增加一次完整 canonical payload charge；相同 key 且整个对象相等只返回已有 Arc，相同 key 不同内容 / expiry 在未过期时拒绝。
退休先记录 snapshot 与 values / mask / coordinates 四个 Weak，再移除 map 强引用；reclaim 在 retain 完成后执行。
只要任一对应 allocation 强引用仍存在，整项 charge 保留，覆盖 detached snapshot clone 和单独保留构造输入 mask。四者均消失才减一次 bytes，同一活动项不会重复退休。
有效容量计活动项 + 尚存活退休项，bytes 使用 checked_add；过期替换必须同时容纳旧 loan 与新 payload，不能仅删除 map key 就免计旧借用。
`len()` 是活动项数，resident_payload_bytes 含退休项。后续到达清理路径才回收已释放 charge，提前拒绝的调用和只读 getter 不承诺即时清理。
这是保守 per-entry 逻辑计费；共享数组可重复计费，小数组尚存也全额计费。不包括 allocator、Arc / map / 字符串等开销，不是 RSS、GPU、跨 cache 或外部未接收对象的总内存界。

## Fence 与真实消费

epoch 按 (principal, purpose) 持久保存最大下界，空 cache、过期清空或较小更新不回退；generation 则保存单调提高的精确选中值，旧值及未选中的未来值都拒绝。
新 fence key 达容量上限即永久 sealed，并退休所有活动项；外借 charge 保留。此后 get / insert 拒绝，purge 只能回收已消失的借用，不能重新开放。
该持久性只限对象生命周期，没有跨重启恢复或真实 owner 当前状态发现功能。新空实例不是授权；epoch 下界也不是高版本身份认证。
metadata 记录数有上限，不等于物理字节上限。principal / purpose / epoch / generation / now_ms 等仍须 owner 独立验证。
wrapper 确实先调用 V4 get，再直接调用原 evaluate_sequence_heads_v3，没有另写或替换 Q24 数值算法。
Fenced / 缺项 / 过期映射为 StaleFeature，封闭容量为 BudgetExceeded，内容不符为 ContentMismatch，其余 feature 错为 InvalidFeatureIdentity。
原 Reader 仍验证 heads、attention budget、identity、expiry、content、模型兼容、重复 cell 及实际工作量；完整 observation 和 AuthorityPosture::DENY_ALL 原样保留。
该共享借用覆盖本地 lookup → Reader 调用，但不建立跨线程 owner 撤销协议。已借出 Arc 不被擦除，旧直接 reader API 仍存在，后续使用继续需要 current-use / FinalUse。
这是可选真实消费入口，不表示所有 worker dispatch 已迁移，也不增加权限、外部效果或 production completion。

## 测试意义与实际门

五个新 cache 测试分别触及 detached clone、过期替换 / 预期 hash、空 cache fence / future generation、永久 sealed 与 loan、独立 mask 外借。
第六个集成测试复用真实 reader fixtures，比较完整 cached / direct observation，并在 epoch 推进后要求 wrapper 拒绝；不是常量自比。
测试尚未执行，静读不证明编译或所有断言必过。需使用真实受影响 crates、完整 workspace / lock / scripts 实际验证；fix / fmt 若改字节应保留真实 diff 和最终身份。
不借用早先 Bellman / HIA / owner 门的结果宣称这批新 cache 源码已实测；不覆盖原权限分支或已发表实验原件。
未发现需要先改核心逻辑的静态阻断；工具链、编译、测试、fix / fmt 与真实 owner 接线仍是单独待验项。
