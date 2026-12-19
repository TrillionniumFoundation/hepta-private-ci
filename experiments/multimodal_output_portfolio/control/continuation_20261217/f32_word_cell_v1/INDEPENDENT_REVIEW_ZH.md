# F32 原词接入真实 Cell owner：独立源码审阅
## 结论与精确对象
- PASS_STATIC_WITH_DECLARED_OWNER_AND_CLOCK_BOUNDARIES；未见本候选范围内静态阻断。未编译、运行测试或模型。
- 全文读新 core 302 行、tests 279 行、最终合同 59 行；核 lib 两处插入和完整 patch。基线 e23b6bf48499702960fa1cb75beec870cd175b85。
| 文件 | Git blob | 字节 |
|---|---|---:|
| f32_word_cell.rs | f7ce561a45552df8f075f8ecb0a55ed13b734f96 | 12143 |
| f32_word_cell_tests.rs | d9f46f38dccd78bffe7b373dfddd95df846bba09 | 12892 |
| lib.rs | 9acbe47c3ecc5cfb84fca996335505c2a46dacca | 17386 |
| CONTRACT_ZH.md | 81daac9649a1604e06d01987f39d16ba8ae5ba29 | 7146 |
- 三源码 42421 B、+585/−0；其中新非测试 302 行、测试 279 行、lib 四行。旧 lib 6bc636e122500197b1ce7e5107aa70d43f231bf4。
- 两处 lib 替换正反逐字恢复；两新源从完整 patch 独立重建相同；manifest b9cd17aedcf4e39a10169366d17aeee6a2836f3f 的源码字节与 SHA256 全同。
- 最后两 core 注释、两合同改写按 9d082d53270ccc631dcd1a38a03138ee09c13968 双向重放全同；算法、fixture、lib 不变。
## 同一输入是否真的进入控制路径
- bind 接受私有 F32WordStemOutputV1，比较完整 profile；前 20 特征直接取旧 stem 实际输出，无第二次投影或 missing 极性改写。
- 16+24+24 位时钟拆分没有浮点中介；optional 字节的 presence/length/固定 24-bit 组保 None/empty/zero 区分，容量超限拒绝。
- 20+9+C+Σ(2+ceil(cap/3))≤512；测试 C=3、cap1422 为512，1423为513并拒绝。完整有序 mask 同时与 profile/template/definition 相符。
- 只读私有对象保原 words、profile、state、唯一 template 副本及同一 feature vector；没有可换 program 或外部替代 feature 参数。
- 实读 cell.rs 2ed26e46ec0628a227982d1a57d6879074138361、cell_binding669e52b01affd89b954d8ed099f8b097cf8ea488：BoundEncoder 返回的同值向量进入 prepared.model_request，并参与原 operation 绑定。
- 实读 cell_inference6a3eca4f35dfe570c514836b5faf94dbc6fb665a 和 inference_control4a18bed8ebb8299de2e23001f89924a14a6ecf03：borrowed feature view 及默认 owned fallback 都保同一原字值。
- encoder/schema/维度/generation 先匹配；原 definition/native/calibration/model tuple、scope/frontier/snapshot/完整 mask 与合法 Abstain 检查仍实际执行。
- 新 execute 沿 enter→infer_with_clock→decide→commit；admission 先持久化才联系 control，pending 不允许第二次派发，recover 只读取原 request。
## 时钟、失败与实际 owner 边界
- remaining 是 observation 时刻的 deadline−monotonic，不是等候后刷新过的 live budget；真实 clock/跨重开 epoch 与 control 内部 Circuit/lease/deadline 由原 owner 负责。
- 实读 cell_types712fe850d16abeea3dc859827e0082bf3343c780 与 cell_journal2807a61ca0345820f3ff1f3a43f1812129d2d4e7：后者以传入 now settle，再 persist，随后仍用同一 now。只证明该采样时点的期限判定，不能证明 fsync/ACK/后来 effect 时仍有预算。
- 原晚到 decide/settle 可强制 Abstain 并保已观察成本；committed retry 返回原 receipt，不是新的 effect 准入。
- infer_with_clock 在处理 native result 前 record_host_queue_age(...)?；该写入错误可能先返回。新 wrapper 保原 Cell API Err，不保证所有更深层错误同时外露。
- 完整失败 native receipt/成本仍须 control owner 更早持久保存；未观测成本不填零，pending/unknown 不清除、不重训或退款。
- 原 checkpoint 由 sparse transition 消费，没有进入新 neural feature；无充分 belief 或一般 NDU 最优主张。DENY_ALL 不变。
## 五个必要 fixture
- 全文核实际 support c80938fd9c5d3cef972cb1d44ed56b8da99b3926；witness e9e4e7301a7a244c54afc681befd8796b23e496b 的真实构造/锁/持久接口相符。
- 第一叶用 CellOwnerJournal/FileAnchorWitness，显式核完整整数向量等于 control 收到的 request，queue=3+3、原语义摘要，drop/reopen 后 receipt 重放且 journal bytes 不变。
- 第二叶在唯一 control 调用后返回 Indeterminate，保 pending/原 host queue；变 prefix 在 readback 前拒绝；重开只读同请求，晚到 Abstain 保 fixture latency20/queue6。
- 另三叶分别核 optional/宽时钟/正负零原词区别，deadline/mask/cap拒绝，以及旧16/20布局或 changed frontier 不得派发；最后 control.calls=0 且无 pending。
- 所有 control 输出是明示确定性 fixture，不能把其 latency20 称真实模型测得成本；这些测试尚未执行。
- Cargo dbd650a75e7ebe47d2642bc653468355d42cd2e3 已有 pretty_assertions，无需新依赖。子 test 模块访问父私有字段符合当前模块布局。
## 接收限制
- 这个实际数值接点没有认证原 F32 producer、训练/校准新 head、执行媒体 decoder/effect 或证明自然任务收益。
- 数值相同不等于原词相同；摘要绑定依赖通常的抗碰撞假设，也不是来源授权。零误差的辅助编码仍可被后续 head 合并。
- ROOT 后续固定 whole 工程门才观察旧测试和新五叶；旧已运行 gate 不覆盖本候选，fmt/fix 后内容不能借测试前通过。
- 本审仅原文/纯字符串重建及 UTF-8/SHA256 核对；0 AST/import/编译/测试/H/ref/候选执行。原 owner 范围按实际读取部分说明，不冒称全仓审计。
