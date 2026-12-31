# 固定 g002 保存节点：输入、输出、失败与预算合同

状态：SOURCE_ONLY；候选未 AST、未 import、未执行。不存在本批 PASS 或新增数值端点。
主证明为 DAG_INTERVAL_AND_POLICY_MIXTURE_ZH.md。严格 H 采用 v2 的2048位外部输入门；
原 v1 的42例实际和 v2 的60例资格由 Root 分别管理，本包不重播它们。

## 1. 唯一输入与唯一节点

三个位置参数分别是完整 METADATA、EVENTS.000.jsonl、RISK_CERTIFICATES.jsonl。
路径由 Root 的独立有界标量 owner 绑定，不猜本地/ROG 当前路径。
固定大小/SHA256、原成员名及741/21行都在 FIXED_INPUTS.json；不接受同结构的替代数据。
三件原字总量2162236 B；每件小于1 MiB，不需 PT、private image/speech 数据或原83 MB ZIP整包。
metadata 来自 immutable blob bd9e9091c7fcab1ef5b6b01e24279ba951282d94。
另外两件须从已保存原 archive 中只读取得；本批没有把未知日志重构为原件。

唯一 selected label 为 stratified_global_only.g001.trial.1。
CURRENT g002 引用同一原完整 trial1；保持原选择，不依据新 scalar 结果选另一候选。
128 Y 字直接取原 continuation，任务键也保持原128项次序。
不从 MSE 重新拼 Y，不把 frozen cotangent weights 当名义概率。

读取函数要求 regular、单硬链接、O_NOFOLLOW、已知大小上限；
打开后的 fstat 前后 dev/inode/size/mtime/ctime相同，完整 SHA 同固定 pin。
完整源与输入结束时再次回读；不修改输入。
这不是对任意不可信 ZIP/pickle 的安全声明；程序不打开或反序列化 PT。

## 2. 源接合

prepare_g002_node.py 按完整 metadata 验8成员与固定原索引133项，
并把 risk/update/runner/evidence/quality_gate_exact/models/passes/law/implicit_ndu 的身份接到实际源条目。
CURRENT→trial→最终 summary→原 forward event→scalar event→gate event→risk row 的链必须全相等。
risk 的 machine_continuation 与 RESULT 的128 words逐项相等；完整 little-endian CPU tensor SHA再核。
这里验证的是原 metadata 和完整科学日志的对应关系；
原 checkpoint 私有payload不由此程序重读，不能把其 metadata 引用称为新字节审核。

已保存 risk row 的精确 mean/variance 用同128词与 p=1/128重新做保存算术校验。
已有 sqrt lower/upper仅以平方关系和原128位宽度验算；不调用新 isqrt。
全部128密度及q区间重新核其原公式、非负性、概率归一化；
保留原 profile binary64 words 与 SOURCE_COEFFICIENT_REAL_LIFT。
原 Risk trace的一次80步forward诊断原样保留，不升级为 outward interval。

## 3. 预声明实际菜单（尚未执行）

命令：
python -I -S -B QUALIFY_G002_STRICT_NODE.py METADATA EVENTS RISK

入口仅把被冻结自有目录加入 sys.path。三依赖逐字 pin，入口本身由 owner 的 SOURCE_FREEZE 绑定。
原 -I/-S/-B 隔离保持；未加载任何 Torch/NumPy/模型源。

3个 q=80 point inverse，次序固定：
G01 = machine summary rhs 的精确字提升；
G02/G03 = 保存字名义law的已有 F lower/upper端点。
每次都使用原 v2 inverse_interval(rhs,rhs,SOURCE_COEFFICIENT_REAL_LIFT,80)。
最终保存字值带为 [G02.bracket.lower,G03.bracket.upper]。
即使该 RHS 带很窄，也保留这3个预声明调用，不运行后再改计数或换精度。

每次 H inverse 使用新 engine，原Grid上限1,000,000触点、内部整数16384位；
q80工作网格104位，最多88次逆迭代。
因此新增 inverse 总数最多3，正常完成恰3；没有新增 isqrt。
原 sqrt 与原 Torch80步计数只记录 provenance，不重复加到本次工作中。
本脚本不运行整个DAG、risk候选、模型、梯度、参数更新或provider。

## 4. 输出语义

stdout 是一份完整 JSON，含：
原 selected forward/scalar/gates/risk 全行；
128保存Y字和固定名义p；
精确保存矩与原sqrt区间；
旧机器rhs/value的原字及其精确提升；
三个完整 inverse journal 与实际 started/completed；
source/input前后身份、主错误和后核错误。

old_machine_value_is_in_*interval 仅是比较结果，不作为必须True的PASS门。
原 torch/libm 80步结果不一定逐位落入新实函数极窄区间；强迫此项True会改写数值目标。
其到两个严格实逆对象的距离上下界可直接从端点给出。
machine_internal_rhs_directly_observed=false，未舍入waveform误差仍false。
保存 summary rhs 与内核内部rhs不逐位等同，除非将来补充真实保存来源。

成功只表示本次三个预声明实逆得到严格包围以及所有来源接合通过。
它不证明训练参数更新更好、全局NN最优、同事件图像语音jointlaw或完整DAG已计算。

## 5. 失败和输出容量

任一 SHA/状态绑定/完整行/数学范围/位宽/预算失败即非零退出；
不改目标、放宽域、降低精度、跳过未完成case或自动重试。
inverse_attempts 在调用前追加，失败时其原 v2 journal保留完成前缀；
started与completed分别记录，不能以0补齐未知内部工作。
source/input后核在finally执行；其错误不覆盖primary_error。
最终JSON编码/4MiB上限失败给出有界结构化失败摘要，明确full journal未输出。
stdout写入/flush失败再向stderr保留有界主错、完整性错和新增输出错，退出非零。
完全不可写stdout/stderr或硬杀不在此脚本能保证的范围内；owner需保留实际进程终态和两流。

本任务可复用既有严格scalar owner的CPU120/墙150/AS512MiB与stdout4MiB封顶，
但是否执行由Root独立审阅决定，不能把该预算建议记成已经分配的资源。
原输入、源、stdout/stderr和source before/after均须耐久保留。

## 6. 本次不扩张的边界

完整DAG宽RHS必须分别点逆两端；不可去掉 strict_h 的窄RHS资格门。
每个继续节点需完整共同单调盒、同事件output+cost law、正确STOP/setup顺序。
原g002是128-task mixture，没有11-state joint表，不能把它挪为R381联合过程实际。
未来R381每个context的节点来源/有限CDF law/费率/完整输出表应另外绑定。
固定policy mixture最优存在确定动作只在完整固定条件law、矩形策略集合和公平费用下成立；
它不是同场景连续portfolio alpha的普遍顶点定理。
