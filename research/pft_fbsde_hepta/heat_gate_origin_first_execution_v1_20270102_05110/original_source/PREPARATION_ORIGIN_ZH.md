# Heat gate-origin V1：source/static 冻结准备记录

## 当前状态与独立首跑边界

新命名空间 heat_gate_origin_v1；共7个新Python源，每源少于500行。
另复制10个已冻结 common_dyadic_heat_v1 依赖；未改变任一依赖字节。
没有复制旧fixture或旧test，因此不会隐含执行原post-gate测试。
科学导入0、科学调用0、fixture构造0、测试0、训练0、Git ref变更0。

本包必须由root安排新的独立单次执行。
不能加入已经冻结或正在运行的post-gate首跑，使其原ideal inconclusive结论变义。
只有新wrapper重新执行来源核验和reference reader后，才可能给理想目标更新判据。
原reference报告完整嵌套，原状态及原字段不修改。

早期/tmp文件曾因环境清空丢失；此次从functions.store逐字恢复到workspace。
恢复、读回、hash和AST.parse不是科学重跑。
327行v0证明原文保持，另列V1文稿；
V1只澄清“新上界大于自报上界不证明后者为假”和源码阶段状态。

## 冻结依赖

共同reader冻结清单：
018aded87d8707848bcb4a8b5b295d4404e3429c737b2356b118d2b865608f13。

共享范围为strict types/decoder、gate codec、独立budget、
exact posterior/count/reference field reader及有理log基础。
新namespace没有导入producer gate、word posterior、row optimizer或其误差断言。
同一个common包只能加载为同一module identity，避免strict dataclass type失配。

## 三个主要科学接口

- stable_exp_bounds(Fraction_A, exp_bits, budget)。
- verify_gate_origin_bytes(task_bytes,parent_bytes,dataset_bytes,gate_bytes,
  reader_plan_bytes,budget=None)。
- verify_ideal_field_bytes(task_bytes,parent_bytes,dataset_bytes,gate_bytes,count_bytes,
  reader_plan_bytes,candidate_bytes=None,log_terms=32,budget=None)。

reader plan严格为schema、exp_bits、max_joint_tv三字段。
MAX_PLAN_BYTES=4096；p=1..128，最多768个Taylor阶次；
2^-p必须不大于task.exponential_width。
midpoint误差来自实际区间宽度，gate量化误差来自实际保存表，不取TV自报值。

第三接口自己调用第一来源路径及冻结reference reader。
没有提供“给一个已验证TV对象便跳过原数据”的接口。
预算对象可显式传入；否则按task gate limits创建。
建立预算之后的异常附加origin_accounting_at_raise，保留原type、args并bare raise。
建立预算之前的字节解析拒绝不被虚记为已执行数学；其parser/IO真实成本仍须外层记账。

## 六组固定手写fixture

按origin_fixtures.TEST_ORDER各执行一次，不自动发现其他namespace测试。

1. test_01_anchor_origin_and_ideal_gain：
   单中心零指数，eta=0；实际候选(3/4,1/4)相对(1/2,1/2)，
   label0的ideal gain=log(3/2)，断言有理包络位于1/3与1/2之间。
   新wrapper接受不改旧reference报告的ideal inconclusive。

2. test_02_repeated_centers_real_grid_error：
   重复中心mass=(1/3,2/3)，实际gate=(3/8,5/8)，eta精确1/24。
   预定门1/16通过、1/32不通过；改变TV声明不改变独立计算结果。
   来源reader plan与producer自报plan身份差异显式保留。

3. test_03_outer_scale_must_not_disappear：
   centers0和2、x0、t=T、w1、两等质量component。
   局部gate全为1，遗漏外层E使保存mixture=(1/2,1/2)；
   真TV>3/10，门1/10不通过。
   预定3个zero-anchor和1个48阶Taylor调用。

4. test_04_finite_exp_branches_and_refusals：
   A=0、8、1/2，p8固定；负Fraction、int/bool/float、
   p129和超64bit输入拒绝。没有高精度数值搜索或参数调整。

5. test_05_original_bytes_and_plan_binding：
   原dataset、time和gate实际bytes变化；
   新task仍用旧gate manifest则拒绝，尾空白改变gate SHA也会被count binding拒绝。
   ell=2、sigma=T=1、t=0，w必须为5，用于区分长度与方差。

6. test_06_zero_weight_rows_and_spent_refusal_budget：
   零权重查询仍重新核验；work_limit1、4097-byte reader plan、
   不足exp精度以及全零总权重路径保留真实原异常与已耗预算。

所有质量和标签均为手写合成fixture，不读取真实训练/测试数据。
fixture中producer/source digest是显式占位身份，不证明生产历史或encoder真实执行。
候选是实际序列化bytes，经strict decoder读取；这些test没有声称做磁盘I/O。
外层若真实落盘/readback，应单列事实，不改API的disk_readback_performed=false。

## 一次性观察建议

先固定完整源码及outer，再按依赖顺序加载并包装；下游from-import引用不能漏账。
除3个主要接口外，建议观察decode_reader_plan、_point，
以及冻结reference reader的verify_field_bytes、verify_post_gate_counts、_row、
log_ratio_bounds；最少需完整捕获所有真实公共API调用和嵌套exp调用。
不要逐基础乘加写fsync；保持真实budget aggregate、原返回和原异常无损。
Fraction用n/d或等价无损编码；bytes保留base64，不能仅留hash。
原函数返回/异常计数要先于证据编码，编码失败不可抹除真实原终态。

同一OracleBudget被来源与reference接线累计使用。
嵌套报告中不同时间的oracle_accounting快照不能相加。
声明工作单位不是CPU指令或bit complexity；Fraction gcd按明确归约单位计。
JSON/结构检查、循环容器、hash、文件IO和observer自身费用另记真实资源。
内部evidence reservation不是完整JSON或ZIP字节大小的证明，outer需实际硬限额。

## 通过与不通过的含义

数学包含区间和已算出的eta可有效，但来源精度门仍可能不通过。
增大exp精度也不能消去固定gate表自身的量化误差。
来源精度通过后，ideal gain下界仍可非正，此时保留父bytes。
当前parent的ideal gap达到阈值，只表示原floor域一阶条件，
不是candidate的新gap，更不是一般非凸模型的全局最优。

外部原始数据真实性、原文到encoder状态的执行、producer真实轨迹、
原生实现及PoN经济信用均仍未认证。源代码和一次功能通过都不能自动授予它们。
