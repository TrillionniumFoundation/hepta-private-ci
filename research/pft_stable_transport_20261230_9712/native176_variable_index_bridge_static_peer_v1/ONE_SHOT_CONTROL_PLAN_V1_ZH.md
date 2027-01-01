# 一次 geometry / transport 小型控制方案 V1

状态：PROPOSED_SOURCE_ONLY，尚无harness冻结或执行。必须先由Root全文审阅最终harness/owner再唯一执行。原六件source快照不改；本方案不授权任何Core/ELF/模型调用。

## 1. 固定输入与资源

只用两份原桥接Python、固定6528 B geometry、18432 B Native176新candidate、1536 B parent rows和22224 B已qualified ELF原件。四数据合48720 B；ELF仅hash，不dlopen/执行。两主源合14042 B，按原freeze逐SHA核后才能加载。所有原数据前后SHA必须相同。来源不齐即保留失败，不下载模型、不重建候选、不用旧patch代替。

唯一有效packing采用新namespace明确声明generation字符串 `2`；这与作者下一indexed12 profile设计一致，但控制成功仍不是生产adoption。保留完整6272 B输出、trace和新SHA。另一个高32位case仅复制此body并改变header为测试generation `8589934593`，标明SYNTHETIC_HEADER_ONLY，不能充当生产body。

建议独立单child、单CPU、CPU soft3s/hard5s、AS128MiB、普通wall15s加最多5s绝对cleanup。源码/stdout/stderr/返回报告与wait4完整保留；报告<=262144 B，stdout<=262144 B，stderr<=16384 B，全部产物<=1MiB/32文件。超界/超时/未知均失败保留，不重试。owner总deadline和kill/reap仍须代码审阅。Date/wall不冒充CPU，真wait4含解释器/导入/清理的进程费用单列。

不得import Hepta、ctypes加载ELF、调用run_native_batch、读取checkpoint/NPZ/query历史、触发模型/分词/权重RNE。实际packing只是一次固定geometry格式构造；不查询gate。所有transport返回记录都是显式TEST_ONLY手写schema。

## 2. 固定40个顶层调用

预计16返回、24预期拒绝。仅统计下列顶层入口；packing内部1536次_q16不混称独立1536个资格case。每个入口留输入身份、完整返回或异常code、caller trace和source/input前后身份。

### G1：12个独立literal量化

这些expected在调用前冻结，不从待测返回计算。

| u32位型 | 独立预言 |
|---|---:|
| 00000000 | 0 |
| 80000000 | 0 |
| 007fffff | 0 |
| 37000000（2^-17） | 0 |
| 37c00000（3×2^-17） | 2 |
| b7c00000 | -2 |
| 38200000（5×2^-17） | 2 |
| 43800000（256） | 16777216 |
| c3800000 | -16777216 |
| 43800001 | CENTER_DOMAIN |
| 7f800000 | CENTER_DOMAIN |
| 7fc00000 | CENTER_DOMAIN |

9返回/3拒绝。位型由literal整数提供，非从任何真实anchor选择或调参。

### G2：4个pack_geometry调用

1. 固定原geometry、generation=`2`、fresh trace：唯一有效packing；预期1536 words_returned、8448 coordinates_returned、66 pairs_returned、1536 packed_centers_returned、6272 B，model/HIA/weight construction/RNE全部0。
2. 原geometry少1字节：GEOMETRY_EXTENT，0量化。
3. 原geometry第0字节xor1、长度不变：GEOMETRY_SHA256，0量化。
4. 原geometry、generation=`01`：GENERATION_CANONICAL_U64，0量化。

对唯一有效输出做独立结构核：由原e/f字段用 M×2^(e−134) 的有界整数移位/余数方式求Q16（次正规直接0），不调用待测_q16或旧router；核全部1536 biased center、12原radius及全部header字段。独立从这些中心核66证据与距离，另计8448 verification坐标。原源码的证据平方用任意精度int，不裁到u64。

此验证不执行gate或旧query，不解F64系数，不生成新权重。若固定实际66对未通过，应报告FIRST_HIT_EQUIVALENCE_NOT_ESTABLISHED，不缩R/改center或替换source pin。任意合成重叠roster先被固定SHA挡住，未覆盖该生产失败分支；边界正确性依独立纸面证明，不能伪造hash绕入。

### G3：3个verify_stored_weights调用

1. 两原件：返回固定两pin。
2. candidate第0字节xor1：NATIVE176_CANDIDATE_IDENTITY。
3. candidate原件、parent第0字节xor1：PARENT_ROWS_IDENTITY。

这些只hash，未进行有限F32/模型shape检查；该后续loader义务不由控制代替。

### G4：7个make_call调用，真实runner调用0

所有query固定512个零字节，仅用于组装参数，不运行HIA。正例body来自G2；expected signature/kwargs由literal独立列出。

1. 原ELF、原packed body、generation=`2`、timeout=1：返回；两u32参数必须[2,0]，warmup0/repetitions1，memory268435456，captureFalse，两个expected_buffers依原bytes独立hash。
2. 仅复制packed body并改generation header为8589934593，独立算测试pin：返回；两u32必须[1,2]，其余body bytes全部不变。该对象标SYNTHETIC_HEADER_ONLY，不能进入真实owner。
3. ELF首字节xor1：QUALIFIED_ELF_IDENTITY。
4. query长度511：QUERY_EXTENT。
5. body长度6271：BODY_EXTENT。
6. 原body但generation=`3`：PACKED_HEADER_BINDING。
7. timeout=True：REMAINING_NATIVE_TIME（exact int门）。

2返回/5拒绝。不凭metadata成功宣称ELF执行、安装闭包可导入或API授权。

### G5：14个accept_result合成记录

基准literal结构为：顶层termination_confirmed=True、started=True、status=returned、returncode整数0；report schema与ELF SHA固定、complete=True、planned/completed/measured=1、warmup0/repetitions1；唯一row returned/mismatchFalse；两个快照的argument/kind/length/hash均独立从固定query/body计算。原runner成功row没有abi_status，正例也省略。每条记录有TEST_ONLY来源标记保存在控制ledger外层，不污染待测runner schema。

| case | 单项变更 | 预言 |
|---|---|---|
| 1 | Core值0 | route0 / miss |
| 2 | Core值12 | route12 / cell_index11 |
| 3 | Core值0x80000000 | route0 / invalid_query_domain_parent |
| 4 | Core值0x80000001 | INVALID_BODY |
| 5 | Core值0x80000002 | ALLOCATION_FAILURE |
| 6 | Core值0x80000003 | GENERATION_MISMATCH |
| 7 | Core值13 | UNDECLARED_CORE_RESULT |
| 8 | row按真ABI错误形状为abi_rejected/abi_status1，无values | ABI_OR_NATIVE_OBSERVATION_REJECTED |
| 9 | termination_confirmed=False | TERMINATION_UNKNOWN |
| 10 | 顶层status=budget_exceeded | NATIVE_NOT_RETURNED |
| 11 | 顶层post-exit某buffer SHA改1位 | READBUF_POSTEXIT_IDENTITY |
| 12 | measured_calls=2 | NATIVE_CALL_COUNT |
| 13 | values=[True] | CORE_U32_RETURN |
| 14 | values=[4294967296] | CORE_U32_RETURN |

3返回/11拒绝。所有原输入字典与reject trace仍保存，不只留passed计数；正例也必须保same_model_full_head_completed=False、parent_restored=False、retry_allowed=False。不把合成result当实际native receipt或性能样本。

## 3. 成功范围和不覆盖项

预先固定的40调用全部满足各自预言才是控制成功，任何意外返回、错误code、部分输出、源码/输入变化或资源未确认都不能计通过。没有扫描case、调整radius、重试packing或重复既有Variable24/Native176资格。

最多一次有效packing：1536生产量化、8448生产距离坐标、1536中心写入；独立oracle另1536量化与8448距离坐标。12额外literal量化独立计。全部输入有限，units<=2^157、距离<=2^57、分离平方<2^114；这里是静态上界，不是实际计时或完整Python机器操作计数。

成功只关闭两模块的这组固定输入/错误边界。完整Hepta依赖和selectors、真runner child、generation lease/pending/UNKNOWN、13状态full-head/76恢复、同环境模型输出、持续服务/并发与真实CAS仍未执行。下一版本indexed12 Provider必须另交受审source/安装闭包和有界运行合同。
