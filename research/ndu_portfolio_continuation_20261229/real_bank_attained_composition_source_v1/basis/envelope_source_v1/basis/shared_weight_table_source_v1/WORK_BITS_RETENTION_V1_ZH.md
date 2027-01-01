# 共享表源码 Work、位宽与原件账 V1

SOURCE_DERIVATION_NOT_EXECUTION；每个冻结调用点的条件上界，0 AST/import/科学。
reservation不是CPU指令、物理模型费用、owner费用或实测次数。

## A. 完整累计Work

原prepare_recorded_family<=11270116，原reader/Gram/topology/record全计。
共享表<=10858893，其中33h1/输入/原件/派生7478976。
新point<=32334784，逐项为：
原point去掉旧12MiB numeric encode+hash的4507484；
session4096，TableMeter entry65536，全部query/rhs6143632，
求交20520，query index79328，完整width1024，结构测量815424，
numeric写/复制/hash11141532，query原编码及Journal hash9261296，
index131072，P/S131072，layout32768。
求和才是32334784，不能只计33h1或只计新差分。
原cover不含point的458752保守帽有余量覆盖新session4096。
prepare+shared+2point+3cover=88174833，余11825167。
prepare+shared+3point=119133361>100M，不承诺第三点完成。
旧point/newpoint/失败point/cover都沿原Work累计，没有新发额度。

## B. 数据结构

N2478，service7844，TAIL2415，actions10259，fee pairs10322。
graph query45812，加currentTAIL<=36，Qmax45848。
pair66B，fee681252B，query<=3025968B。
node header167B：两pair132、selected1、version32、policy长度2。
action三pair198B；原policy raw硬门512B。
numeric<=(167+512)*2478+198*10259=3713844<4194304。
最长speech.initialize17字符；原固定policy字段语法界：
scope74/node11/slot9/progress21/action28/child12/child_version82/tail_slots15/分隔9=261。
因此直接语法界3091866，但生产/预算仍保留512/3713844较松原门。
currentTAIL三pair、真实slot、原fee与policy另存result。
分配前测exact长度；每段偏移有界，pending保留buffer/valid_bytes/raw/current。

## C. 编码/复制/hash

fee结构收32*10322+256=330560；写和bytes复制2*681252；hash681252。
numeric结构收64*(2478+10259)+256=815424；
写/复制<=7427688，hash<=3713844，总11141532。
query原收2*(66Q)+4Q，再Journal hash66Q，总202Q<=9261296。
index和P/S各encode65536+hash<=65536；layout各16384。
每h1完整raw<=5213，33份加wrapper<=206881，原硬门262144。
共享再次hash<=206881+65536=272417，没有被原构表费抵扣。
不能以摘要、压缩假设或删原字降低这些成本。

## D. 两种Meter步数

WeightMeter每实例200000步，TableMeter每实例260000步；两者共用同Work。
shared WeightMeter13步；构表TableMeter：
entry1+derive2+33*(input1+record1)+aggregate1+grid_record1=71。
point WeightMeter：
entry/session/attempt/weights各1、weight_rows4、quadratic32、mask4、
terminal compile3*2478=7434、terminal record2、current1、path36、bounds1、
numeric measure/encode/hash3、query hash2、tables2、layout2、result2、finish1；
合7530<200000，大图算术在嵌套TableMeter计，不是免费工作。
原affine完整图：
tables292+service5*7844+TAIL9*2415+非末node5*2415+末node3*63+finish1=73512。
当前TAIL再加原tail9+policy1=10；
全部rhs/query2*45848=91696、求交10260、index2479、entry1、query保存2，
得177960<260000。设计级177950漏写当前TAIL10，现修账不改生产。
实际计量逐点留存，不用这些上界预填actual。

## E. 位宽与准入

沿父weights128bit、Gram有号部分和568bit、raw mask/terminal式1024bit，
原P256 primitive4096bit门不改。
新词先核原Interval、严格int、bit<=264和[-8S,8S]，再to_bytes33signed。
terminal/value另核[-4S,0]，真实fee另核[0,RATE]，不裁剪实际越界值。
原grid query乘积<2^517，曲率分子<2^1024/分母<2^774，继续原码检查。
全部是精确整数门，不采用浮点中点或未量化导数。

## F. 成功后snapshot界

entry仍核before完整65536B，by_kind<=256、library<=16、键长<=128、旧值<2^63。
closed新kind：Weight48+Table53+原h1两项+quality四项=107，保守128。
最长实际新key34ASCII，保守64；含20位值/标点每项96B足够。
新增library保守16*96；旧272个map值增长每个20B，其他标量/结构取1024B。
after<=65536+128*96+16*96+272*20+1024=85824<131072。
这是成功隔离路径推导；没有新after65536单件门。
初始map已饱和可在下一原entry拒绝，不能把成功条件当普遍完成承诺。
session record：
before65536+after131072+bindingASCII双转义32770+其他8192+名单16384=253954<262144。
point result以path32768替binding32770，界253952<262144。
固定原件名<=32ASCII/名单<=103项，16384足够。
并发/外部Journal篡改不在证明中；未知异常对象保留但不称有已证序列化上界。

## G. 完整Journal

family最多6件1589248B；shared5件1654784B。
新point7caps：262144/4194304/3145728/65536/65536/16384/262144，
合8011776B；4point+64cover（各163840），全新103件45776896B。
旧affine每点3件cap13107200B；旧/new共用4次attempt。
混用最坏按4旧点预算：66158592B<67108864，余950272；件数保守103<128。
4是次数帽，Work仍可能先耗尽；失败不退attempt/事件。
原Journal单件12MiB保持。trace/heap/ZIP/运输和原字是不同量，不混称已证。
完整科学实际必须另保全Journal；ordinary仅内存断言不是完整科学归档。

## H. 普通8固定账

33h1/2point正向88174833。
7个前置拒绝102400/102400/103168/103104/102528/102656/98560。
末项只重编码已返第二点，加98304+815424+2*3713844=8341416。
同正Work<=97231065，余2768935；zeroWork成功0、attempt另98304。
metadata reader/断言不调用数值oracle，宿主CPU/墙钟/AS仍按原监督计。
普通stdout完整h1/grid及有限摘要<=327680B，完整point Journal只在内存核对。
未证明33h1/2图在旧20s短墙钟完成，超时须保留失败，不自动加时重试。
