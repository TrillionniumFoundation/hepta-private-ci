# Pythia V3 已存 F32 工件的独立只读核验：数学与证据边界

## 1. 本次对象

本次只检查已经完成的 V3 原生执行所保存的六阶段 NPZ、三行 head 补丁、完整调用记录和原始资源回执。没有新模型实例、权重下载、checkpoint 加载、forward、SVD、优化、旧资格或云动作。源码实现使用 Python 标准库、整数和 Fraction；不导入 NumPy/Torch/Transformers。

V3 原归档固定为 23,020,326 字节，SHA-256 为 d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484。它有 21 份 operator 工件以及一份 ARCHIVE_CONTENTS.json，共 22 个 ZIP 成员；六个阶段 NPZ 和一个补丁 NPZ 合计 21 个 NPY 数组。所有身份由独立请求固定，归档清单再与原 operator 逐项相等核对。

完整原 head 和 checkpoint tensor payload 不在本次输入中。因此不能将参数哈希记录复核写成独立重新加载全权重。直接检查的是保存的原生 F32 logits、hidden、384 项补丁坐标；75 个非 head 字段保持和 76 个父字段恢复属于“冻结代码语义 + 原始全字段哈希记录一致性”这一明确层级。

## 2. IEEE binary32 的整数表示

令有限 binary32 位模式的符号为 s、指数域 E、尾数域 m，S=2^149。定义整数

- E=0 时，U=(-1)^s m；
- 1≤E≤254 时，U=(-1)^s(2^23+m)2^(E-1)。

所表示的精确实数就是 U/S。E=255 一律拒绝，不能将 NaN/Infinity 纳入排序或差值。两个 signed zero 的 U 都为零，但逐位相等检查仍能区分它们。

对有限位模式，正号下按 31 位幅值递增、负号下按其相反数递增，给出与实数值一致的序。signed zero 同序；扫描只在严格更大时替换当前最优项，因而返回最低索引的并列最大值。此处不做 float32 减法，也不以已经舍入的差值转 Fraction。

对于保存的两个 logits z_y,z_j，margin 的精确值为 (U_y-U_j)/S。margin≥1 等价于整数比较 U_y-U_j≥S。对于前后 logits，最大绝对差≤1/5000 等价于 5000 max_j|U'_j-U_j|≤S。384 个保存的权重写入差的精确平方范数为

    Σ_i (U'_i-U_i)^2 / S^2。

以上比较与求和均为整数运算；输出仅在最后约分为有理数。

## 3. 全词表与压缩 margin

编辑集合 J={0,2502,4797}，目标 y∈J，词表 J 补集非空。逐前缀有恒等式

    max_{j≠y} z_j = max(max_{j∉J} z_j, max_{j∈J\{y}} z_j)。

核验器完整扫描 50,304 个有限 F32 logits，得到 argmax、排除 y 的真正最大竞争项以及 J 外最大项，再用上述等式复核压缩竞争值。这不是只检查三个编辑位置或只相信作者的 argmax。目标教师路径 12 个 margin、候选自由生成路径 12 个 margin 都必须≥1；父模型的对应 margin 可失败并如实保留。

四条自由路径必须从冻结 prompt 开始。每一步保存的真实 input_ids 必须等于 prompt 加此前实际 argmax token；随后核对 append、step、call_id、目标前缀匹配标志和停机条件。只有 EOS 或冻结 K=3 的长度上限可以终止；EOS 后不得有调用。四条候选最终都必须精确等于包含 EOS 的三个目标 token。教师 margin 不替代自由路径核对。

## 4. hidden 与未编辑 logits 的完整逐位检查

112 个保存的 hidden 各 128 项必须有限并与逐调用 SHA 相等。同一完整输入前缀在所有可比较阶段中的 hidden 必须逐位相同；相同父/候选权重上下文的重复前缀 logits 也必须逐位相同。

56 个候选调用均须能找到已保存的父模型同前缀工件。逐调用比较全词表全部坐标，J 外任何一个位模式改变都拒绝；不能只跳过或抽样检查错误行。对 32 个保护前缀，此外要求完整 argmax 不变及精确最大绝对 logits 差≤1/5000。这些是本次直接读取数组后可得的事实。

这不自动等于独立证明所有未编辑 head 权重逐位不变，因为原完整 head payload 没有包含在工件中。后者只按原 runner 的 index_copy 写入范围、完整状态命名集合和原始 hash 记录审阅，明确标记为记录支持，不扩大为新的权重重放。

## 5. 每个已观测保护前缀的严格 KL 上界

令 P=softmax(z)、Q=softmax(z+v)，均指保存的有限 logits 的精确实数 softmax。恒等式为

    KL(P||Q)=log E_{j~P} exp(v_j)-E_{j~P}v_j。

设 a=min_j v_j、b=max_j v_j。Hoeffding 引理给出

    KL(P||Q)≤(b-a)^2/8。

证明只用随机变量 v_j 的有限区间；没有计算指数、对数或浮点 KL。核验器已完整证明 J 外逐位不变后，所有 J 外差均精确为零。因此每个保护前缀只需三个编辑差及零，就得到精确的 a、b 和有理数上界。全词表逐位检查仍完整执行，不能被这次缩减跳过。

原结果偶有约 -1.5e-16 的近零浮点 KL，是舍入产物，本次仅作为“原近似值、未作 gate”保留。不能将其视为负 KL 或精确零 KL。本次给出的 32 个前缀最大上界只在这 32 个已观测前缀上统一成立，不是整个生成序列分布的 KL 上界；后者需要父分布下所有相关前缀的条件界与链式期望。输出明确将 sequence_distribution_kl_bound 设为 null。

## 6. 文件、数组与原执行记录

输入来源链包含：25 份冻结原科学源/协议/输入 metadata、固定原 operator、固定完整 ZIP、22 个精确成员身份、输出清单、candidate 清单、每 NPZ 内三个数组的 dtype/shape/raw SHA、112 个 call_id 和 224 条 started/returned 事件。标准库解析 NPY，只接受 C-order、little-endian F32/int64、有限固定尺寸、唯一完整头键和正确 payload 长度；ZIP 名单、重复项、目录/路径跳出、加密、类型与展开量都必须通过门。

LOAD_SCHEMA 中 76 个源名到 expected-state 名须构成双射，仅允许已观察的 embed_out.weight→lm_head.weight；逐 tensor shape 相同、F16→F32 类型复制和唯一已注册 lm_head 模块须与原结果记录一致。strict=True 返回的 missing/unexpected 必须为空，原记录 attempted/completed 为 1/1。这里不重新读取 safetensors，也不声称独立检查未存 payload 的 tensor 内容。

原 fetch 记录须与单次 acquisition、2 次 HTTP open/1 次 redirect、28 次读（含 EOF）/27 次写、28,143,920 应用层字节及原逐块前缀记录一致。旧 fetch 的 UNKNOWN 及可能重复成本保留。记录中的网络线缆字节、TLS/header 流量和未观测物理 I/O 继续为未知，不用文件大小替代它们。

## 7. 成本与失败范围

新审计的 tiny controls、文件 hash、ZIP/NPY 解码和整数检查属于新增成本，不归入原模型科学时间。原 fetch/science 的 wait4 CPU、原 supervisor 自身 CPU、原科学 main 的嵌套时间各自保留；只可将互不重叠的两个直属 child CPU 与 supervisor 自身 CPU 相加，不能把内层 main 再加一次，也不能累加嵌套 wall time。原 V1/V2 失败和已有资格另行保留，不因 V3 成功而消失。

本实现失败时保留普通 Python 异常、已完成/已尝试计数、源与输入后读结果。先运行七组新的微型整数/解析控制（计划 34 个断言）；任何失败立即阻止实际 NPZ 解码。控制与实际输入计数分开。外层只创建一个属于本次任务的 child，超时后有界 TERM/KILL/reap；未知终态 CPU 为 null，不更换请求或自动重跑。

可信边界是本次冻结 Python 源、Python 标准库及 OS。它不是对恶意 Python 扩展或受侵主机的安全隔离证明。Python audit hook 可拒绝所列数值库导入、socket/subprocess 事件，但不将它夸称成全 OS 网络隔离。资源实测为单 CPU affinity 与 RLIMIT_AS；后者不是 RSS/cgroup 配额。

## 8. 结论可到达的层级

即使所有检查通过，也只支持：固定 Pythia checkpoint、固定三行 head 修改、四条合成序列和 32 条拟合保护前缀上的原生结果与保存工件一致。它不回答独立保留集、一般知识保持、多主机性能、原始权重辨识或全参数全局最优。更广目标需要另行定义、冻结和执行实验，不能从本次有限检查推断。

