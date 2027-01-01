# API、有限工作与来源合同 V1

状态：SOURCE_ONLY；新模块/资格尚未 import、compile、执行。所有 JSON 中 TEST_ONLY 身份只用于本参考合同，不能冒充生产授权、模型实测或 owner receipt。

## 1. 文件与公开入口

- shared_margin.py：纯 Python 标准库 Fraction 参考核。
- solve_group(problem_raw: bytes, trace: empty exact dict) -> JSON-ready dict。
- verify_group(problem_raw: bytes, certificate_raw: bytes, trace: empty exact dict) -> JSON-ready dict。
- qualify_shared_margin.py：固定 32 次入口的单进程新资格；先核源码/fixture 原 bytes/SHA，再在新 namespace compile/exec。同一文件没有 subprocess、模型或网络代码。
- LITERAL_FIXTURES_V1.json：11 数学实例的手写有理见证，6 非法问题和 4 非法见证。

verify_group 是单独公开入口，不是完全独立实现：它复用解析、折叠、KKT 和 full-margin helper，但不调用 active/Farkas 枚举求解器。独立预期来自随包手算常数，而非 solver 运行输出。

## 2. 问题 schema

顶层精确字段：

    schema, binding, dimension, vocabulary_size,
    editable_rows, group_key, anchors

schema 固定 pft.shared-reduced-margin.problem.v1。binding 精确字段：

    context_sha256, model_sha256, body_sha256,
    parent_head_sha256, router_sha256,
    score_semantics, generation

五个 digest 必须为 64 位小写十六进制串。generation 是规范无前导零的 u64 十进制字符串。score_semantics 固定 RAW_LINEAR_LOGITS_TAU1_UNCHANGED_BIAS。它们声明共同版本，不替代原件来源验证。

dimension=1..4；vocabulary_size=2..8；editable_rows 是递增、无重复的 1..3 个有效全局行号。整数必须 exact Python int；bool 不可充当维度、target、行号或 key。

group_key 为 d 个有符号整数，范围 [-2^24,2^24]。anchors 为 1..3 个对象，每个精确包含 id、hidden、parent_logits、target、margin；id 为唯一 ASCII 标识，hidden 长 d，parent_logits 长 V。禁止只提供选中的竞争词。

科学数值使用 [numerator_decimal_string,denominator_decimal_string]。正分母、约分后唯一表示；0 只能 ["0","1"]，不得 +1、-0、前导零或 2/2。输入分子绝对值及分母均≤128 bit。margin>0；|hidden|≤256；全部 hidden 在精确 Q16 ties-even 下必须对应同一个 key。同 hidden 却不同 parent_logits 明确拒绝；其余父 head 一致性仍是外部合同。

原 JSON 必须与排序 keys、ASCII、无空格、单 LF 结尾的规范编码逐字相同。拒绝重复 key、额外字段、浮点/NaN/Inf、非 ASCII 字符、JSON 科学数字。元数据有界整数也必须满足范围。JSON 每件≤4096节点、深度≤12；问题≤65536 B，见证≤131072 B。byte cap 在解析前；深度预扫描在 json.loads 前；精确 shape 再检查。

## 3. 结果与见证

solve 状态：

- feasible：返回 feasible_kkt 见证，delta 为 q×d，multiplier 长 m，half_norm=||delta||²/2。完整原词表 margin 全部核验。
- infeasible：仅由 outside_conflict 或归一化 farkas 见证建立。
- not_established：位数/工作/结果上限或未完成证明；certificate=null，绝不解释为不可行。

证书 schema 固定 pft.shared-reduced-margin.certificate.v1，并绑定问题原 bytes SHA。kind 决定精确字段；未知字段/partial delta/错 pin 拒绝。可行见证核 λ≥0、原全部 reduced inequalities、stationarity、complementarity、half-norm 和全部 V−1 competitors。Farkas 核 λ≥0、Cᵀλ=0、bᵀλ=1；outside-conflict 核两词都未编辑且原差小于 margin。

verify 返回 verified + conclusion，仅表示该有理见证通过。两入口都不返回 native pass、实际 source ancestry、生产 gate/owner 或历史识别。具体字段名仍为 certificate，是数学见证而非授权凭据或安全沙箱。

InputRejected 带固定文字错误码并留下已有 trace；NotEstablished 在公开入口转成有界 JSON 结果；未预期普通异常记录类型后重抛。空 trace 合同在入口检查，传入非空 dict 的早期拒绝无新 trace 承诺。用户中断/进程 kill/资源耗尽导致无法序列化时，由外部 supervisor 保存真实终态，不伪造完整回执。

## 4. 精确操作和位数

Work.op 的每次显式算术/比较先 attempted，再 admitted/cap，再执行，再 returned，最后 observe bit 检查后 validated。失败可能 attempted>admitted 或 returned>validated；不能把计数相等作为所有失败的保证。

每 API cap=8,000,000。规范返回分数/整数 bit cap=4096。输入 128 bit，见证 4096 bit。两受准入分数做加减，约分前 numerator 至多 8193 bit；乘除及比较交叉项至多 8192 bit。GCD、Python 整数机器操作、固定常量构造、循环索引、形状/hash/JSON 不是这些主要 primitive；不提供逐机器指令成本声称。

矩形 full-column solve 最大 r=13、c=9。每列最多 r 次 pivot equality、c+1 次归一化 division、(r−1)[1+2(c+1)] 次消元 primitive；尾行检查≤13，原系统重验≤13(2·9+1)。因此一次系统≤2735。

每个 active 子集的粗界：
2735 solve + 9 multiplier sign + 216 transpose +
489 KKT + 123 full-vocabulary + 25 half-norm =3597。

每个 Farkas 子集：
2735 solve + 9 small sign + 9 full sign + 216 transpose +
12 zero comparisons +19 normalized dot =3000。

m≤9：各≤511 子集；另空集、输入/量化、reduction、structured Gram 的合计远小于 10000。保守总界
511·3597+511·3000+10000=3,381,067 <3,500,000 <8,000,000。
这是源码控制流的显式 primitive 界，不是 CPU 秒数或成功保证。bit cap 可先拒绝；不能通过放宽上限继续同一次调用。

qualification 固定实例满足 m≤3、qd≤3、V≤4、n≤3。
每个小系统≤137；active 每子集≤264，Farkas≤171；
总 solve 界≤3367<4096。独立 verify 与拒绝例≤512；
11 solve +21 verify/rejection 的总粗界≤11·4096+21·512=55808<65536。
harness 在每次返回后核每例≤4096、总≤65536。这是固定 fixture 的 post-call 验收，真正执行中的 pre-operation cap 仍是核的 8,000,000；不能混称两个门。没有扩大或 monkeypatch 生产常量来制造 cap 控制。

## 5. 资格环境与留存

计划唯一 Linux 进程；harness 自设 CPU soft15/hard20秒、AS256MiB、单允许 CPU、SIGALRM30秒。不 spawn child。Root 应在授权后用正常外层 supervisor 限 wall35秒、最多5秒终止清理，取得权威终态/完整进程 user+sys/RSS；总外层截止40秒。源内 whole_process_cost 始终 null。SIGALRM后的异常收尾不代替该外层截止。

--out 必须是父目录已存在的全新目录；mkdir/create-only。读 core/fixture 各 cap+1，返回字节在 with 退出前计入 read_returned/bytes_read，close/身份通过后 completed。自身脚本 cap16384。三源前后身份逐字比较。stdout 及唯一 QUALIFICATION_RESULT.json 都为同一份≤262144 B 完整 JSON，含全部 32 记录、完整结果/异常和 trace、原 fixture 引用及输入前后 hash。source/fixture 自身随包保全。

body 时间从资源门后到 source post-check 后，仅覆盖该区间；最终 JSON 编码/write/fsync/stdout、启动/退出不在 body 计时内。报告是最终文件写入之前的 I/O snapshot，不能把其中 write=0 当作后续没有写文件。若进程在最终写出时失败/被杀，外部终态与可能的 partial 文件要保留，不能只凭先前 passed 字段宣布整个任务成功。

资格不读取旧模型、checkpoint、旧 NPZ、原 anchors、旧 tests、真实 owner；不会下载或安装包。本版的有限成功（若未来实际发生）只检验上述固定新对象，不迁移为生产 CAS、native 准入、模型质量或总体泛化。
