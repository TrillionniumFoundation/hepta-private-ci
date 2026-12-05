# Root：one-hot 原 learner Candidate 接入 B1

结论为源码审查接受，所有新增与原始测试仍为 NOT_RUN。Root 全读新 plan/constructor 9,646 B、新测试 8,587 B、十路径完整增量与原 fit/retention/Candidate/缓存后缀；没有发现确定静态阻断。

manifest `0d83b7e5e9ac0d0b418faf59004785532833f4266a0eb25d7d660c6413d749aa`，patch `f7165fe3fc56b5eb9f905b32effc4af9d8745860dfa8b779bdba4f1a2a3f65e5`。独立检查十个 after、八个 before、两个新路径，before 按 V4 加前一数值提案完整表匹配；重生完整 29,910 B 补丁，461+/24−。原 Legacy/Dual 的 fit match arms 逐字不变，原 retention 到 Candidate、propose 和同请求缓存的完整 6,646 B 后缀逐字不变。

新计划只通过显式 `new_for_local_read_onehot` 选择，使用独立 dataset domain。它先对原数值预算和 completion 保留预算准入，再核原 parent/binding/supervision/scope、原真实 SharedFeatureBatch 身份、训练/retention 不相交及代际匹配。训练单热列限 2..17，retention 可含 Initial 0/1。这些是数值域检查，不会创建实际观察 provenance 或 ModelUpdate 权限。

新 binding 和 class helpers 从数值首片抽取，前者保留原条件与错误类型，后者把范围选择显式区分 training/retention。原 proposer 继续传 ObservedTraining，没有因复用 helper 而扩大原训练域。

候选经新数值 fit 后先通过原 artifact codec，再走未改的 retention。新的 `onehot_fit` 是单独私有 observation；Legacy/Dual 构造器仅把它初始化为 None。原数值 evidence 可在 NoUpdate、retention 拒绝或超时后保留，不能把它解释为已通过 Candidate 或有权采用。旧 `dual_fit` 不会收到新算法或伪造的 condition/residual。

两个新增测试是实质边界检查：真实 SharedEncoderOwner 构造代际配对数据，经原 learner 产生两参数变化的 Candidate，并检验原请求重放不再拟合；已经恰好拟合的父参数返回 NoUpdate。另一例训练 action1、retention action0，原父 action0 有 Q/4 优势而新共享 bias 使 action1 更大，原正确动作保持门必须拒绝，即便 aggregate loss allowance 很宽。两个 completion 预算各少一单位、Initial 训练列亦必须拒绝。这些预期在源码层可手推，没有作为已执行 PASS。

owner 的 steps 是分项逻辑计数：proposal feature/乘积/除法、两份原 statistics/certificate 验证、为后继 completion 保留的三次完整材料 feature 扫描及两头 retention affine products。它明示不覆盖构造、编码、权限、落盘等物理开销；peak 字段也不能用来证明 RSS。B2 必须独立核三次扫描与真实调用链，而不能把本层预留数当作执行回执。

本层没有 journal 新域解码、冷证据、Worker 或默认选择变更。B2/B3 与后续原始格式、编译、测试、Bazel 门各自独立。本源码接受不改变原两项 UNKNOWN 进程或当前未合成源的运行状态。
