# N32 源码的 Work、步骤、位宽和原件容量 V1

所有数额均从固定源码推导，非实测。作者只做文本/身份元数据；0 AST/import/fixture/求值/测试/provider/ref。
原Work最大100M、同一绝对deadline≤原300s、既有消耗、累计library counters和真实owner费用账保持。以下是一次公开入口的最大新增量。

## A. 总新增预留93,353,062

原source129的91,875,856不能直接套用。最终JSON账列42个不重叠项，保留原费用/读取/owner成本和全部新增费用。
保守参数：N=2478、E=7844、T=2415、C=31、当前合法k≤5、路径d≤36、旧READY历史s≤35、当前TAIL额外≤36。
原固定项合计17,957,110，包括原50源两遍8,388,804、两次capture外层4,194,304和内层22、原graph/history重核3,662,069及完整原门/返回。
下表是最终JSON的聚合；每项均指实际调用代码的预留，已用预算不会退还。

| 追加或替换项 | 上界单位 |
| --- | ---: |
| 原9源两遍 | 1179720 |
| 新11源两遍 | 1441880 |
| 原affine完整sweep | 3128638 |
| 原current含TAIL版本 | 1172 |
| 33×(200064原h1+256记录) | 6610560 |
| 33×64输入准备 | 2112 |
| 33×6144完整h1编码 | 202752 |
| h1聚合及其身份2×262144 | 524288 |
| prepare/derive两次4096 | 8192 |
| inverse表编码及身份2×65536 | 131072 |
| 45848×128区间查询 | 5868544 |
| 45848×6 rhs相减 | 275088 |
| 10260×2 affine交集 | 20520 |
| 2479×32查询索引事件 | 79328 |
| 完整policy：128N+2(608N+4096) | 3338624 |
| node编码4608N | 11418624 |
| chunk已存长度检查4N+256C | 17848 |
| chunk实际拼接字节4608N+N+512C | 11436974 |
| 原74行P/S表编码 | 65536 |
| query binary：2×3025968+4×45848 | 6235328 |
| query index编码 | 65536 |
| retain元数据与manifest长度检查各4096 | 8192 |
| 已retain原件在hash前的已知字节和 | 23069184 |
| 新嵌套scope编码与身份 | 262144 |
| 独立counter总量审核 | 4096 |
| 上述项加原固定项 | **93353062** |

fresh100M时余量6,646,938；不是任意已有Work都保证能完成。原deadline、源/域/owner等其他门也可失败。
设计93,711,630到源码93,353,062的delta：11源代12源−131080；chunk常数头+7936；binary使用真实长度上限−239520；counter单列+4096；合计−358568。
这里的单位是既有逻辑预留，不等于CPU指令、浮点运算或物理报价。单次h1的200064沿原已审合同，不用计数reset掩盖实际数值工作。
capture/observe的真实继承take继续累计，四次observe的4(s+6)≤164已在固定项；没有被外层reservation吞掉。
counter_after必须等于before加全部真实33份delta；构表失败不会继续下个结点或自动重试。

## B. Meter.step的精确上界206,271

旧完整图同一Meter的上界为101704。新增项：2Q=91696（query及rhs）；E+T+1=10260交集；N+1=2479索引；
2·33+4=70构表/记录stage；retention1；新source2·(11+1)=24；新scope1；policy长度1；chunk长度31；query原件2；manifest长度1；counter1。
合计206271<硬门260000。原h1的直接Work.take和旧common.step不属于这个Meter计数，但它们的全部费用已列在总Work。
旧read_inputs trace≤4959、source trace每次16、capture trace≤11、policy trace≤38，保持原5200门且都共享同Work。
每个primitive/query组的partial_operations≤16；当前service旧5+新增rhs1，查询后另保留query/交集/节点Interval；TAIL逐真实槽开始新组。
原输入、输出、异常对象和traceback只保引用；不能把原字容量当整个heap或异常字符串无限序列化的保证。

## C. 位宽与真实h1原字

rhs完整门[-129S/32,0]在任何乘法前；输入是原Interval且int非bool，先验4096位门不放松。
每端有界查询乘积<2^517；两个端点各定位一次、各插值一次，共4次shift/div129 helper。所有移位数来自246..251。
E预处理的P<2^249、step<2^259、A<2^257在乘法前检查；分子<2^1024、分母<2^774。其非负ceil和输出都仍在4096位内。
原f调用由原固定盒控制；新增query输出只在[-4S,0]，每端有号33B足够（264位），不会截断或mod折返。

完整h1成功记录的保守结构界为5213B：
原Problem两节点只有4个P256端点，固定结构≤512B，合计≤832B；原Solution有6个重复/末值端点，固定结构≤512B，合计≤992B。
before/after/delta各11键，键为原闭集ASCII且≤64B，值为非负63位（19位十进制）；每个dict≤11·(64+3+19+1)+2=959B，三份2877B。
其余外层12字段、rhs/index/reservation、固定purpose/布尔及标点≤512B。832+992+2877+512=5213<6144硬门。
asdict保持完整Problem/Solution，未用摘要替换数值原件。33份拼接≤33·6144+33+4096=206881<262144门；实际编码后也逐次核门。
失败记录中的原exception/traceback/secondary在trace保留，不强行把未知任意错误字符串塞进6144成功记录格式。

## D. 56件原字和32MiB硬门

成功完整集合如下。result前manifest列55件，result作为第56件直接留在originals，避免自引用hash。

| 类别 | 件数 | 每件硬帽B | 合计B |
| --- | ---: | ---: | ---: |
| source_before_after | 6 | 65536 | 393216 |
| snapshot | 1 | 65536 | 65536 |
| owner_before_after | 2 | 524288 | 1048576 |
| graph | 1 | 524288 | 524288 |
| plan | 1 | 2097152 | 2097152 |
| quality | 1 | 131072 | 131072 |
| objective | 1 | 65536 | 65536 |
| setup | 1 | 32768 | 32768 |
| history | 1 | 655360 | 655360 |
| scope | 1 | 131072 | 131072 |
| current_policy_version | 1 | 512 | 512 |
| full_policy | 1 | 2097152 | 2097152 |
| current_path | 1 | 32768 | 32768 |
| node_chunks | 31 | 393216 | 12189696 |
| affine_tables | 1 | 65536 | 65536 |
| h1_calls | 1 | 262144 | 262144 |
| inverse_table | 1 | 65536 | 65536 |
| query_bounds | 1 | 3145728 | 3145728 |
| query_index | 1 | 65536 | 65536 |
| result | 1 | 262144 | 262144 |
| 合计 | 56 | — | **23331328** |

node4531B结构界明确更正设计V1的4476：实际speech.initialize为17字符，JSON字符串≤19B。
每action有8个≤80B的P256端点、child≤4B、fee tick≤9B、hash≤66B、wait slots≤2B和14B标点，合计≤754B。
五action列表≤5·754+6=3776B；其余数字/三个pair/progress/hash使全值≤4375B，全部12个key及标点156B，总4531<4608。
原terminal_ticks范围[-4·10^10,0]（≤12B），fee≤10^10/32（≤9B）；原仿射raw值绝对值<6S，80B有充分余量。
31块总长度≤4608·2478+2478+512·31=11436974B；每块≤80·4608+79+512=369231<393216。
完整policy≤608·2478+4096=1510720<2MiB；实际先按已存在raw求精确长度，再分别收费构造与hash。
query序列≤45848·66=3025968<3MiB，无有损量化。value在[-4S,0]，33B有号表示完整原端点。
query索引每行6个整数：kind1B/node4B/slot2B/first5B/services1B/waits2B，加5逗号和括号共≤22B。
2479行连数组标点及4096B固定头≤2479·22+2478+2+4096=61114<65536；schema/列名/source digest等固定头由实际源码限定。
原74行P/S数据仍有65536门；after Work快照没有独立65536门，随262144B result整体门。
入口已核Work映射有界，新增名称来自固定闭集。已有键值增长、有限新键及计数都保留；如旧capture的映射门不能接受，原样失败，不扩门。
失败时originals为已接受prefix，pending_original保留当前一件；h1/表/query/节点/编码的未完成对象保存在各stage trace。失败不会制造空“完成文件”。
字节帽不保证全部Python堆、原tensor存储、外部传输或错误文本无界情况；已有监督必须另行完整保留这些实际状态。

## E. 普通8源码的有限范围

8方法只构造一次N1 fixture，原h1计划2次。所有其他测试复用该只读数值fixture作低层函数检查，构造Work与完整h1原字单独输出保留。
3次小DAG sweep预定2返回/1末检查拒绝；33query尝试预定29局部返回/28outer返回；全owner入口/N32/模型/source verification实际调用均0。
显式shift129 helper另5返回/1拒绝；非法grid 3、非法rhs 4、bool TAIL 1、零预算1。这些不是新候选目录或参考求解器。
共15个有限Work对象，其中14个limit3M、1个limit0，配置总帽42M；每个原Work deadline15s，仍受原ordinary任务20s单一外部期限/5scleanup/45souter约束。
低层测试不同Work是边界测试，不冒充一次公开入口的同Work。公开入口始终只使用调用者的一个Work且从不接caller表。
正常stdout保守界400KiB<原512KiB：两h1投影、完整聚合原字hex、表和fixture Work≤112132B；6次固定观察的有限work/pending/query/provisional部分≤119808B；
唯一包含全部小图原件的观察中，4node块≤18944B、P/S表≤65536B、8query528B、4行索引≤1024B，hex及容器≤172416B，其余固定前缀余量包含在400KiB内。
失败日志仍受原stdout/stderr硬门，未知I/O失败不能被此正常路径界宣称完全送达。原异常及任何留存失败必须按真实监督结果报告，不重试科学。
ordinary源码无__main__，使用原MODULE_UNITTEST。未增加launcher、supervisor、oracle、模型、控制器替身或新的provider流程。
