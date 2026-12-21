# 五通道整数 norm 聚合：候选源码独立审阅

## 结论与身份

已全文审阅 signed_kappa_restoration_2d_candidate.py 785 行、42312 B，SHA256 ec984b6cfe797d5f186171d297df79bdd628b38763eca3a56a4cc7af0534799f，Git bfd5a3e37535b8bcc21a2decdc333a62d23fc1aa。相对于原773行、41733 B、Git ddfb0cf722002fa83daed9919f73ea9103d30760，完整差异只有两 hunk、15行新增/3行删除。

未见该局部改写的整数等价性或接口阻断。结论仅覆盖这个静态候选与已读官方 CPU tensor API；新版本尚无完整 driver/INPUT/PROCESS 或实际运行回执，本审阅不能代替它们。原科学 job 1a2961a5430-d253-1580 仍为 exit1、INCOMPLETE、0 actual tree，先前失败前缀和接收器继续使用原5次调用字段。

纯metadata检查49f02a exit0，4项：原件身份、新件身份、全量diff逐字等于SOURCE_DELTA.patch、恰为两个hunk。未import、AST、执行Torch/norm/fixture/solver/模型或项目测试。

## 等价证明与实际 API 对应

设 N 为排除正零和负零后的词数。原实现对每个 r=0..4 单独将 part[r][j] 加至 bins[r,index[j]]。新实现把五个同形CPU int64向量 stack成(5,N)，把同一index扩成只读(5,N)视图，沿dim=1聚合。PyTorch 2.14的scatter_add_的逐维规则在二维时正给出：
B[r,e] = Σ_{j:index[j]=e} part[r][j]。
非聚合维r保持原通道，未跨通道相加；src与index形状完全相等，无广播假设。index来自原E∈[-171,127]检查，值域0..298。

源码保留全部18/18/17-bit limb与每项<2^37检查。N≤827123<2^20，因此所有bin的最终值和任意累加顺序的非负部分和都<2^57；原乘法、中间系数、聚合都在signed int64内。这排除了溢出和浮点顺序误差。新增shape/dtype/device门与只读expand用途相容，没有对stride-zero视图写入。

N=0时五个parts都是空向量，stack和expand形状(5,0)，scatter空index保持初始(5,299)零矩阵；1495零bin仍完整导出。value本身仍要求长度1..P，不把空输入向量引入原接口。原signed-zero排除规则不变。

导出五行299整数顺序、Q=Σ B[r,e]·2^(2e+18r)、分母2^446、Q<2^722全部未改。相同输入且两版本均正常完成时，bins/Q/精确平方和相同，因此随后固定292项σ扫描及最小性判定不变。全文字节差分也确认text mask、headroom、2304重新收缩、195行有限模型、49920行访问、cleanup、9312精确模型乘积、direction及全部科学门没有变化。

这不声称两个完整producer的任何失败前缀或计时结果相同，也不把尚未完成的旧proposal变成可对照的正常输出。原算法可能在预算检查处停止；新primitive组织改变了时间分布，必须单独保留实际状态。

## 计数、内存与合同边界

每个norm实际scatter调用5→1。完整原菜单包含48个native norm和8个固定fixture：科学部分240→48，fixture40→8，合计280→56。五通道、1495整数、八fixture十三词、48个原native、2304收缩、三λ及96实际门都保留。新增integer_coefficient_lanes=5、expanded_index_is_read_only=true和additional_stack_int64_words=5*N与源码吻合。

显式stack多分配5*N个int64，一般函数P上界为33084920 B；原parts此时仍存活。源中随后del source/indices缩短这些引用的寿命，但不能据此推断allocator立即归还RSS，也不能排除后端暂存。expand本身为视图，不等于整个算子无暂存。原1GiB、零swap和CPU/wall/service界限必须继续固定；没有放宽预算的理由或授权。

原五次part校验各保留check，新增聚合前check，输出bin和tolist后在每一导出行的原check继续受预算控制；外层alarm/RLIMIT不由本源码改变。不宣称这能解释或解决原wall耗尽，实际阶段计时应另作明确差分审阅。

静态rg17d79b核到旧WORK_BUDGET仍记240/40/280，旧receive_prefix仍严格要求integer_scatter_calls==5。这些历史文件必须保留原字；新完整版本需独立合同和接收身份，明确新的1/48/8/56计数，不能拿旧接收入口认证新记录。新的运行命名、预算、来源pin、计时增量及未完成出口仍待ROOT审核。

## 阅读与证据范围

候选全文读取8294a3后分四段完整阅读0..42312字符；delta全文f4234a；旧完整源继承ccadf840科学peer并在本次再次逐字校验SHA。两hunk只涉及exact_square_sum聚合和其元数据。既有纸面证明原件SCATTER_EQUIVALENCE_ZH.md随包保存，原peer DEL为a770aea768468a7132bd5a98f3a422d966275630。

API依据：PyTorch 2.14官方scatter_add_、expand、stack文档，见PRIMARY_SOURCES.json。只引用形状/索引/空输入与只读视图合同，没有引用性能保证。数学等价为本报告推导；无新测量。

本包为静态源码结论，不预填新任务科学成功、实际CPU/wall/RSS、fixture通过、候选可行或NDU改善。所有模型、norm、receiver、H、云、项目测试和ref操作为0。
