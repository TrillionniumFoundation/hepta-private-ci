# F32 原词数值结果接入真实 Cell owner：窄合同
## 固定基线与目的
- 阅读基线 e23b6bf48499702960fa1cb75beec870cd175b85；层 1 数值源已在 925d28ba8460d035da489a6ea8a583b942d1a0a7 应用。
- 本候选只新增 f32_word_cell.rs、独立 tests 文件及 lib.rs 四行导出；不改原 Cell/worker/authority/config 行为。
- 新非测试模块 302 行；三 Rust 新增 585 行，无删除。测试/编译/AST/格式化均未执行。
- 功能是私有 F32WordStemOutputV1 → 显式状态编码 → 现有 Cell owner/control 请求消费；不是新的模型 producer。
## profile 与实际特征
- Host 必须提供实际冻结的四个 768→4 Q24 projector；复用原 F32-word 数值结果，不创建默认投影、权重、calibration 或训练结论。
- 新 profile 固定 stem 全身份、三个字节容量（decoder/context/prefix）及完整有序 candidate IDs。
- 维度为 20 + 9 + C + Σ(2 + ceil(cap_i/3))，C 为完整候选数；总维度最多 512，任何溢出拒绝。
- 每个 cap 最多 1536 B；合计还受上述 512 维约束，不能将较长媒体 prefix 静默截断、只取 hash 或填零。
- 前 20 值是原 stem 实际输出（16 仿射值及 4 missing 位），无改算式或 mask 极性。
- 随后三个 u64 是 template.monotonic_micros、deadline_micros、remaining_micros。
- 每个 u64 以高 16 / 中 24 / 低 24 位存为三个 Q24 raw word；全程整数，不先转 F64。
- remaining 必须精确等于 deadline.checked_sub(monotonic)，差必须为正；下溢/零拒绝，不一致拒绝。
- 该差的时点是 template.monotonic，不是之后真实派发时点。Host 负责原时钟 epoch 与观测来源。
- 每个候选 allowed 位直接进入特征；IDs/order 同时由 profile、唯一真实 CellStepInput 与 CellDefinition 逐项一致校验。
- 每个 optional 字段编码 presence、原 byte length 及固定长度的 24-bit 大端字节组；缺失、存在空串和存在零字节可区别。
- 这些整数 raw word 表示精确有理 Q24 坐标，新的模型必须按此布局训练/校准；不自动继承旧 typed16 或 numeric20 head。
- encoder_digest、state_schema_digest、实际 input_feature_dimension 和 generation 必须匹配新 profile。
- 其他真实 model/head/weights/runtime/device/calibration 束仍由原 owner 和 inference-control 校验，本模块不自签兼容性。
## 唯一请求与身份
- bind 借用原数值结果、状态和 CellStepInput 模板。模板 observation 必须为空，否则拒绝，不丢弃已有观测。
- bind 构造唯一 canonical observation，包含完整数值结果/原词摘要、profile、时钟、mask 与原状态字节。
- 私有输入对象保留完整原 F32 words、Raw/Unit 标签、source/producer 声明、全部冻结 projector 与状态；只提供只读访问。
- 两原词即使量化相同，其原词/结果身份仍进入 canonical observation 与 Cell semantic request；不会因同 Q24 被认作同请求。
- source/producer 摘要和 caller bytes 仍是未认证事实；本模块不把非零/hash 一致当来源签名。
- 原始媒体与原词对象须由真实 fact owner 保留以供恢复；现有 durable admission 保存完整 feature request 和摘要，不声称新增长期 raw-media 存储。
## 真实 owner 调用与失败
- enter 实调原 enter_cell_step，并保留 private PreparedCellStepV1；不公开、伪造或重建其私有字段。
- execute 实调 enter → infer_cell_with_clock → decide_cell → commit_cell_step；原 scope/frontier/snapshot/lease/definition 与 witness 边界不变。
- 原 committed operation 重试返回原 receipt，既不重新编码/派发也不再次提交。
- 原 infer_with_clock 对 admission 等待作实际 clock 测量并核 queue/deadline；该后来等待没有重新写入冻结 feature。
- 此前量化/组包开销没有被伪算入原 model latency 或 memory 字段；本阶段未添加 producer/encoding 成本计量。
- execute 返回旧 Cell pipeline 的 Err，不自行改写；原 queue 持久写失败可能先返回并遮住 native Err，不承诺完整保留双错误。
- 实际已派发或不确定结果仍沿原 pending 约束，不清除、不重训、不把失败改成零成本。
- recover 只沿原 recover_cell_inference 读同一个 request；特征/原语义必须与 persisted admission 全等，绝不调用 execute。
- decide/commit 所给采样时点已过 deadline 时，原流程可强制 abstain 并保原已观察成本；恢复时间不替代原 queue 时间。
- 既有 journal 持久化使用该采样值，不证明 fsync/ACK 或之后 effect 时仍未到期；外部 effect owner 仍须真实当前准入。
- 完整失败 worker receipt 仍需 control owner 先持久保留。这个 wrapper 不新增完整失败成本账或失联清账。
- 原 checkpoint 仍由原 sparse transition 消费，没有并入本神经输入；不宣称这是充分 belief state。
## 五项必要候选测试（尚未运行）
- 原 frozen projector 与精确状态/完整 mask 进入实际 feature-control request；真实 CellOwnerJournal/FileAnchorWitness 重开后原 receipt 重放、无第二次派发。
- 原 control 返回 Indeterminate 后保实际 host queue pending；不同 prefix 拒绝读回；原 journal 重开后只读同 request，过期强制 abstain 且保原 latency/queue。
- None/empty/zero bytes 真改变 feature；超过 2^53 的时钟位准确；同数值正负零仍保不同原词请求身份。
- deadline 下溢/相等、budget 不一致、完整 mask 错序、非空模板、超字节容量拒绝；512 接受、513 拒绝。
- 旧 16/20 布局、旧 encoder 身份及改变 owner frontier 均不得派发；pending 保持空。
- 测试 control 是明确的确定性 fixture，不是生产模型、真实媒体或签名 producer；数值规则/owner 文件与 witness 路径真实复用。
## 仍未闭合的生产链
- 当前审到 shared_encoder29d818、shared_feature_snapshot7edb51、worker stem591df9 只给 Q24/数值读取；没有从这些接口取得私有 F32 producer 原件。
- AgentdNeuronOwner58b196 仍需真实构造/启动来源；构造一个本输入对象不激活 daemon。
- 未建立新布局真实权重/校准、decoder 实际执行、超长 prefix 的合法状态压缩或真实四模态 producer 通道。
- 未把 Cell receipt 的 drive/prediction 随意改名为 NDU value/uncertainty。现有 GroupNDU 是另一条有明确 profile/真实证据要求的 advisory 消费链。
- 无一般 g、动态联合创新、全局状态充分性、自然任务收益或端到端四模态完成主张。
- 无权限放宽、默认 grant、cfg 删除、上限提高；输出数值对象 authority 仍 DENY_ALL。
## 后续验收
- ROOT 在 fresh 前像核对后唯一应用与固定 whole Neuron/NDU 工程门；旧 gate 的 source/result 不覆盖本候选。
- 正式门需运行所有旧测试和五项新叶，保原日志/JUnit/错误及真实 fix/fmt patch；后处理内容不借测试前通过。
- 本包只作源码/纯字符串与哈希静审；不执行候选或派发 H，不写 tree/commit/ref。
