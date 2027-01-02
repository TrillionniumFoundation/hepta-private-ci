# 机械差异及静态计数证明

基准是 CI tree 3a8224d09a8a574661a40962c74d0448ba41264c 的原 owner 和 materializer。CONTROL_SOURCE_DELTA.json 保存完整、按顺序、可重放的替换操作；作者已在 V8 对文本执行替换并核新字符串逐字相等。该检查不解析或运行 Python，也不是 target 数值执行。

- entry：只改 execution/schema/输出 namespace、剩余 EWMA PLAN、Root 明确禁止 HCSN 和 fixture 的准入字段、移除 fixture.run_events 段、单 representation 循环及相应成功计数与结果口径。每次 proposer.propose_events 的完整循环和独立 KKT 调用原字不变；max_iterations=64 不改。
- materializer：只改 execution/root/schema、新冻结 bytes/SHA、同一剩余 scope 准入及2/64/0预算。所有路径/flags/create-only/fsync/readback、AST/compile-only、normal route pins、原 ZIP 路径、CPU/AS/FSIZE/deadline 和原15输入限制不改。
- 原9模块均从已核旧 blob 原字复用，未执行作者代码或重新导出。原资料/数学算法/手写fixture原件不改。
- parser：archive_inputs 一次给384混合TRAIN、9216 q值、1 q NPY header、5 NPZ CRC；representation_inputs(EWMA) 一次给354行、354×24=8496旧feature、48RMS、354margin，以及prior/current/posterior prior/train prior/original prior共5 NPY headers，所以总header=6。
- builder 和 independent construction 各一次返回时，各读 current 与 parent 的两个2×48 F32 payload，共192词。两次 proposal 对同一个原EWMA domain，独立 KKT 最多2次；constant_axis另1次。完整函数总标量算术次数不冒充已精确计量。
- 第一次任务的EWMA输入/构造已经返回；新任务为新两项从同一原输入重新构造域，这一重复明确计账。未进入的仅为两个proposal，不把原EWMA全部数值工作写成零。
- private60和output4MiB上限完全保持；减少任务项而不提高预算，不保证在上限内收敛或全部保存。被容量、位宽、迭代或期限门拒绝仍失败/未证明，不能循环尝试。

新局部ordinal1、2对应原ordinal3、4。两次有理连续最优即使都通过，仍不表示新F32字段可行、旧F64消费者结果或真实收益改善。根级原任务失败不因本任务通过而改变。
