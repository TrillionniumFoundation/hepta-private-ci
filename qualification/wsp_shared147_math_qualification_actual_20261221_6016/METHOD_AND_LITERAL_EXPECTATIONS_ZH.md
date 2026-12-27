# 一般 F32 投影与共享逆像：新21组合成资格

## 状态和边界

**SOURCE_ONLY / NOT_STARTED。** 六个原数学模块从已保全Library原包逐字恢复。两个用例模块、父子封套与本文在环境断连后从本轮工具文本重新整理，属于尚未执行、尚未冻结过的准备；不冒充遗失草稿的既有SHA。旧18/25/6/2不重跑，任何旧失败或证据缺口保持。

新 key：`wsp601614-shared147-math-qualification-20261221-v1`。固定一次子进程：16个一般F32输入、3个共享构造、1个集合真值表、1个界限拒绝组。没有随机追加、试跑、基于结果改期望或再选用例。本任务不读取真实checkpoint/H/world/策略/价值，不产生优化候选。`admit_real_saved_inputs`仍抛出NotImplementedError；不构造`BoundPlanningProblem`，不调用`compile_bound_world`，不把手填SHA/布尔值当准入。

## 1. 独立F32端点期望

数值rank合并±0。令K=0x7f7fffff，rank范围[0,2K]；负字为符号位或(K-rank)，非负字为rank-K。不存在的ceil为2K+1=0xfeffffff，floor为-1。每输入固定检查`ceil≥,ceil>,floor≤,floor<`四值，均是有向端点，不是RNE最近舍入。

| 输入 | ceil≥ | ceil> | floor≤ | floor< |
|---|---:|---:|---:|---:|
| 0 | 7f7fffff | 7f800000 | 7f7fffff | 7f7ffffe |
| 2^-150 | 7f800000 | 7f800000 | 7f7fffff | 7f7fffff |
| -2^-150 | 7f7fffff | 7f7fffff | 7f7ffffe | 7f7ffffe |
| (2^24-1)/2^150 | 7fffffff | 7fffffff | 7ffffffe | 7ffffffe |
| 1 | beffffff | bf000000 | beffffff | befffffe |
| (2^25-1)/2^25 | beffffff | beffffff | befffffe | befffffe |
| (2^24+1)/2^24 | bf000000 | bf000000 | beffffff | beffffff |
| 1/3 | be2aaaaa | be2aaaaa | be2aaaa9 | be2aaaa9 |
| -1/3 | 40d55555 | 40d55555 | 40d55554 | 40d55554 |
| M=(2^24-1)2^104 | fefffffe | feffffff | fefffffe | fefffffd |
| -M | 00000000 | 00000001 | 00000000 | -1 |
| 2^1616 | feffffff | feffffff | fefffffe | fefffffe |
| -2^1616 | 00000000 | 00000000 | -1 | -1 |
| 1/2^1075 | 7f800000 | 7f800000 | 7f7fffff | 7f7fffff |
| 2^-126 | 7fffffff | 80000000 | 7fffffff | 7ffffffe |
| 2^-149 | 7f800000 | 7f800001 | 7f800000 | 7f7fffff |

表内除-1外均为十六进制rank。期望全部作为源码字面整数预写，不调用target编码函数生成。独立推导：最小正F32是2^-149；最大subnormal与最小normal中点是(2^24-1)2^-150；1前后间距分别2^-24和2^-23。对1/3，字3eaaaaaa代表11184810/2^25，3×11184810=2^25-2；后继3eaaaaab的分子11184811乘3是2^25+1，故严格夹住1/3。负值由数值集合对称得到。恰好可表示时严格端点移动一rank，不可表示时开闭相同。

最大M由normal最大尾数和指数确定。两个1617-bit输入先比较有限范围，不能先左移149位。分母2^1075是闭上限，具有1076个bits。所有这些是整数手推，不调用参考或目标算法计算期望。

## 2. 三个共享构造

每构造是一行48乘积、48顺序加法、最后一次bias加法。只用F64原字0、±1、-0及少量明确阈值，不建立模型工件、实际state或all147条件问题。

**A：零阈值和零H。** 权重49全+0，H仅第7项+1。48乘积、49前缀、score全+0；共享T1..T48全0。feature7获胜恰w≥0，即[K,2K]；feature0的H=0，任何w都产生数值0，故全域；bias同为w≥0。H0必须先分支，不制造零分母。

**B：严格正阈值、负H和-0。** 权重全+0，H仅第47项-1。最后乘积是-0，但从+0相加后的所有前缀和score都是+0。使用最小正F64字1作为严格大于数值0的阈值，共享T1..T48全字1。feature47产生-w，获胜恰w<0，即[0,K-1]；零H查询为空；bias获胜恰w>0，即[K+1,2K]。非零F32乘±1在F64中精确，故没有隐藏的乘积下溢分支。

**C：非零前后缀与bias。** H全+1；w0=+1,w47=-1,bias=+1，其余+0。乘积为(+1,46个+0,-1)，前缀为(+0,47个+1,+0)，score=+1，threshold=+1。RN64到1的下中点是1-2^-54且闭；逆bias+1给T48=-2^-54。其向下邻距为2^-106，逆最后乘积-1的精确切分为1-2^-54-2^-107，有向ceil64为1。继续逆零项不变，因此T1..T47=1，T48字bc90000000000000。

feature0的F32获胜下界为+1；feature47的下界为-1；bias下界+1，rank分别beffffff、3fffffff、beffffff，上端均fefffffe。资格核对完整缓存原字和48个共享阈值，不只检查最后区间。

三构造合计144 RN mul、147 RN add、144共享逆add、6前缀逆add。六个特征查询含4个非零H与2个零H；另3个bias直接切分。bias不先ceil64再量化F32。独立HIA同行已对上述字面和调用源码做纯手推静审，未运行参考/函数，未核底层计数；它是补充静审，不代替本次实际资格。

## 3. 集合与拒绝组

在[-1,+1]域中w>0对应[K+1,rank(+1)]，补集为[rank(-1),K]。自由动作2、固定竞争者1，允许集{1,2}/{0}/{2}/{1}分别返回全域/空域/获胜/补集。再核全域补为空、空域补为全域。这是两动作半线集合真值资格，不伪称检查真实mask/first-legal接口。

无效输入组固定仅三项：D=0、D=2^1075+1、|N|=2^1617，均必须抛ValueError。拒绝后不扩大容量或再次查询。

## 4. 原始证据与完整通过条件

每组先写STARTED，原始OBSERVATIONS写在断言前，完成才写COMPLETED。成功路径是42个用例事件＋1TERMINAL，共43条，40个观察记录。预冻结调用为64端点、3缓存、3后缀、6特征、3bias、4成员真值、3拒绝。高层结构计数和原参考细粒度计数分开；两个cap均10000，参考规范化分子/分母各≤8192bits，投影magnitude≤1664bits。新增大整数操作/计时不冒充实际模型成本。

数学断言、计数、源/解释器字节或资源门、任何未声明I/O/导入/进程尝试均可使整体失败。即使所有数学组完成，ending guards不通过也仍失败。错误保存类型、消息和原代码位置，不用可能额外打开源码的traceback formatter。所有失败前缀、两原流、父终态都保留；硬中断无RESULT时不得补造成功。

## 5. 源加载与资源

固定8模块从完整SHA校验的真实origin字节，经ModuleType+compile/exec按声明顺序加载；不读未绑定pyc，不虚构origin，不放宽audit。stdlib在目标audit之前预载，目标阶段只读冻结源、protocol、解释器、claim；create-only写PROFILE_BEFORE/EVENTS/OBSERVATIONS/RESULT四件。没有NumPy/SciPy/训练框架/SDK、网络、额外进程或native库。

新venue只读元数据确认同Python3.12.16、13363368B、SHA ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796，CPU0可用。当前/tmp为明确源准备/执行位置，因workspace实际0可用；不是科学key变更或已运行任务迁移。

父CPU8/10秒、AS512MiB、FSIZE8MiB、wall30秒；子CPU5/6、AS256MiB、FSIZE1MiB、NOFILE64、CORE0、单CPU/nice15。子硬上限全部≤父硬上限。子最早源位置设置15秒alarm，合作CPU4/wall12；父一次Popen后扣除已流逝时间等待15秒余额。Popen构造期若异常且没有返回PID保留unknown；没有文件不能代替控制流证据。无自动重跑。

每子文件≤1MiB；父两流及每小件≤1MiB；raw≤7MiB/16件，ZIP_STORED≤8MiB，不依赖压缩。每事件/观察fsync。成本分child自报、父Popen.wait区间、RUSAGE_CHILDREN差值；后者叫waited-child rusage delta，不是显式wait4。父收条前与归档完成后的成本各自注明范围。

## 6. 此资格不闭合什么

不读取真实147族、H、终端分数，不重算46686，不运行head/Actor/DP/optimizer。完整all147 binder、字节codec和真实运行资源仍须独立冻结。通过有限合成例不证明BLAS单调、全95族能力、全参数最优或NDU收益；当前科学请求数仍0。
