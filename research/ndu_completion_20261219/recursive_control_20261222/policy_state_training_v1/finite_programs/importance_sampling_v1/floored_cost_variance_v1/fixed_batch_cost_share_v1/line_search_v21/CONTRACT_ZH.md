# 成本份额线搜索 V2.1：最后完整 trial 的保留

状态：源码候选。新 V2.1 求解器及本专项检查入口均未运行。父V2的21例/636检查已有Root实际结果，原源与结果保留，不把其改记为V2.1。

## 1. 唯一实现修正

父件为commit c8dd7131fd1c82d3319a63f397bb22dda78d4805的COST_SHARE_LINE_SEARCH.js：12,237 B，SHA256 256de55fe25d486c1d4673f1ab67e2fae537e87930fbfdc2a381941cf5f4dad3，blob e174e1e8a846498679b36e6f6b8da333097b3d3c。

继任只做两个hunk：

1. 结果schema由v2改为v2.1；
2. trial完整得到gamma/point/H/value/derivative后，在trial_returns增加和return之前，把五者的标准分数字符串写入pending_step.last_returned_trial。

补丁+4/−1；新增记录是全新对象，未原地改旧history中的对象。反向删除该记录并复原schema后，父源码逐字完全恢复。没有改变任何Q/cmp/GCD操作、步长、比较顺序、标准gamma、原21个输入、工作帽或失败分类。文字编码和保留数据增加了真实运行及持久化开销，但不会冒称零计算。

原bracket仍表示“已完成符号接纳”的导数区间。derivative_upper=null只表示右端符号尚未接纳，不能推断导数未计算。last_returned_trial可在该字段仍为null时保存已完成的右端返回。这个记录不能提高global bounds，也不等于实际选中的下一点。

work.evaluations的准确口径是accepted_history_evaluations，即history已保存并准入的完整点数。它不是全部evaluate函数返回数。此命名口径在本合同明确，原字段和原计数操作不变。

## 2. 固定五次调用

base严格为A=(1,2)、c=(1,3)、l=(1/10,1/10)、D=0、tolerance=1/10000、iterations=128，initial_q省略。base是输入说明，不另作第六次solve。

| ID | 覆盖 | 固定状态与返回计数 |
|---|---|---|
| operations_179 | tolerance=0，operations=179 | rational_operations；1接受点、1trial返回 |
| operations_180 | tolerance=0，operations=180 | rational_operations；1接受点、1trial返回 |
| operations_2000 | tolerance=0，operations=2000 | rational_operations；2接受点、52次trial尝试、51次返回 |
| normal | 原base | optimal_within_tolerance；2接受点、1更新、26trial返回 |
| history_bytes_1 | 原base加history_bytes=1 | history_bytes；0接受点、0trial返回、无checkpoint |

首次执行如果不符这些固定预期，应完整保留真实失败，不得事后改数或换输入使其通过。没有调用旧21例入口。

## 3. 179/180断点的静态操作追踪

计数口径是父源码Q与cmp入口。根据N=2与固定控制流，源码逐段计数：

| 累计operations | 完成位置 |
|---:|---|
| 59 | 输入、顶点和初始t准备完成 |
| 137 | 首个evaluate返回 |
| 140 | 首个global-gap非负检查完成；history_bytes=1在此拒绝 |
| 141 | 首个点准入并检查未收敛 |
| 149 | 首次线搜索的low对象完成 |
| 179 | trial(1)完整返回 |
| 180 | low.derivative<0的比较完成 |
| 181 | high.derivative符号比较完成 |
| 997 | 首次24次二分完成 |
| 1036 | standard点及选步保证完成 |
| 1120 | 更新后的完整点准入和收敛检查完成 |

所以179或180帽都会落在右端完整返回之后、bracket符号接纳之前。新记录必须保留gamma=1、point=(3/4,1/4)、H=5/6、F=76/3、方向导数424/9。旧global lower=28/3、upper=12、gap=8/3保持不变。

tolerance=0时第二轮继续：第二次线搜索high返回1158，符号完成1160，24次二分后1976，standard gamma比较后1979，standard trial的F完成1996。其方向导数第二分量乘法达到2000，下一Q入口耗尽。因此应保留第二轮最后一个完整二分trial；正在尝试的standard trial尚未完整返回。总trial attempts=52、returns=51、bisections=48、updates=1。这些是静态控制流预期，不是新V2.1实测。

原正常V2已经由Root报告1120操作和一次更新；该事实只作为父算法的对照来源，本继任还须实际验收。新增序列化记录不调用Q/cmp，不能改变以上算术计数。


## 4. 独立检查方法

新检查器不导入父21例或旧LP，也不调用其复核器。它用自己的有理算术重新计算：

- 每个接受点从t到q的逆变换、mass、全部floor，以及原概率空间C(S+D)；
- 完整显式顶点点积的线性最小值、gradient、gap和逐轮global lower/best upper；
- 保存step的来源iteration/vertex、实际selected gamma与下一点、标准步长比较；
- last_returned_trial对应的point、H、原目标及gradient·direction方向导数；
- bracket端点的真实值与导数；null的“尚未接纳符号”语义；
- 最新checkpoint是否仅来自完成history，而没有把pending数据提升为已接受界。

解析最优值7+2√6通过有理数的符号与平方和6比较；不依赖本求解器生成的期望值。初始trial的76/3和424/9等使用固定字面期望，另由独立点/梯度重算接合。正常和2000帽保存的首次更新gap应为父实际原值
50614009465174753280/17906476224227569806487305387。
该对照不替代对新q和全局界的独立检查。

history_bytes=1例明确区分“一个evaluate实际返回”与“零个history准入”；last_complete=null不是零值最优。本次修正仅保留最后完整trial，不新增保存所有evaluate未准入局部变量的承诺。

## 5. 预算和实际范围

继任保留父HARD和DEFAULT全部原字：32branches、1024updates硬帽；默认128updates、24line bisections、1000000 Q/cmp操作、5000000 GCD steps、512位约分、262144 history bytes。五例只使用表中明确的较低ops/history帽；没有提帽。

checker最多5次solve、1000断言、30000 rational constructions、30000 comparisons、1000000 GCD steps、4096位约分/8193位临时。它有独立计数，不能与核心工作合并冒作一个共享meter。核心5次operations帽之和为2002359；GCD帽总和25000000；实际工作应由完整返回另报。未执行前不预填总通过数、耗时或实际GCD量。

history_bytes是canonical entry加一的记录预算，不是整个结果对象大小。新last_returned_trial会增加实际entry字节数，预算检查仍按真实新entry计算。完整五结果及checker记录按8 MiB canonical JSON外包上限准备保存；它不是现有宿主RLIMIT或provider配额的替代。本请求在当前V8运行一次，不请求H、模型、RNG、网络或文件写入。

若返回失败，全部实际调用结果、完成断言、checker计数和错误原样保留。禁止自动重试、重新执行旧21例或改tolerance。成功后也仍仅是记录协议和有限数学实例的实际资格，不是训练或模型收益。

## 6. 来源与状态

base完整字段由Root按原FIXTURES.jsonl给出；原文件5069 B / SHA256 f55f90aec673ed4e085c5d8c9e8bd4654058eded8e176d36a64bd9ec4c4174d6，本作者未另取该文件全文，未冒称全21例重新审读。

父V2独立peer正文blob3078d8856eb057c5b42b91ea68bf83a2c3a1ef81，6370 B / SHAb431b81c47c49001bf3b8204f292cd6eae3772fc84805a401466ef7d6e3755aa，保留了原记录盲点和Root报告的实际摘要。V2.1与父V2分开保存，patch、父全文、继任全文都进入自然包。当前新入口调用数为0；由Root先审源码，再依固定请求唯一执行。
