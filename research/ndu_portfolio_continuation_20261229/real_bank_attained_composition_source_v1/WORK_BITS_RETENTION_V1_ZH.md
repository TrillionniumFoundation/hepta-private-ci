# 逐调用Work、整数与原件容量

SOURCE_ONLY；这是预充逻辑单位/成功记录容量，不是观测CPU、墙钟、RAM、货币费或成功保证。
原Work100M/300秒不变，原inverse/table价格不变。
compose成功路径：entry_units_before+96,904,614+5*(Spre_cap+Spost_cap)≤work.limit≤100M。
总式只作入口预检，不再次take；实际stage仍逐项收费。

## 1. Optimized bank：37,258,689+5*(Spre_cap+Spost_cap)

原源账93,248,532完整保留。逐项变化：
A 删除旧private读/保留帽25,489,724；八原件读2B+256及保留B，合3*1446115+8*256=4,340,393。
B 删除旧source三遍7,592,700。新完整遍=2*131072+16*256+2*403114+68*256+65536+32768=1,188,180；两遍2,376,360。
中间两新增源4854+13012=17866，2*17866+2*256+65536+32768=134,548。
旧upstream两文件额外预读/类型载入101,780仍保留，不能再删一次。
C 删除两次(参数2,894,464+目标65,536)=5,920,000。
新增5*65536 model_witness+2*65536 source continuity+2*4096比较=466,944。
D 新两次owner长度门2*4096=8192。原全部blob读取/解码/留存仍5S。
新bank帽196608替旧262144，其build/encode/retain三项少196608；新receipt帽262144替旧524288，其两项少524288。
这些是显式更窄的新成功域，不证明所有旧银行都通过；超帽保留已生成raw/partial并失败。
去掉两次旧最大S2359296的5S后，得到固定37,258,689。
其余4模型load、4完整参数观察、8真实adapter、3readonly事务、4原owner事务、12票/38事件不减。
owner帽先于blob read检查，不降低原owner quota，也不说明当前大小已知。

原408 Meter步−source243+新source176−参数8−目标2+continuity9+owner门2=342。
source176保守按首尾各68继承源；实际首遍必须尚无HCSN两新增源。
8原score_pair仍19528个take，总≤19870；MAX_STEPS1024未扩。
source/module扫描均在65536预充块，且有512globals/256fields/8192symbols等前置形状门。
预充块价格不是CPU指令逐条计数。公有readonly恢复另计，不把历史获取Work重建成0。

## 2. BankFamily wrapper：9,079,952

| 调用 | 单位帽 |
|---|---:|
| entry | 98304 |
| scope+profile | 65536+65536 |
| 完整scope Journal | 16384 |
| producer薄层 | 4096 |
| source binding | 32768 |
| source encode/hash | 262144 |
| 本次已验证文档handoff | 8192 |
| bank/edit/receipt三原件hash | 196608+131072+262144=589824 |
| 两component canonical/hash | 262144 |
| 全部target/output字身份 | 16*4880+8192=86272 |
| binding+encode/hash | 65536+32768 |
| Gram元素及finish | 128*4880+128=624768 |
| 原完整topology | 5288720 |
| prepared encode/hash | 2*786432=1572864 |
| final | 4096 |

这是新源码收费，不用旧9,884,090家族参考替代。
legacy路线仍有两完整解析及旧宽帽，不以本表宣称它整链在100M内。

## 3. 图、路径、renderer与组合

SharedTable10,858,893；完整Envelope32,372,672，含全部2478/7844/2415与最多45813 query。
新coordinator1,007,752=98304+4096+32768+1024+152576+4096+128+36*512+4096+8+131072+4096+524288+32768。
依次为entry/admit/intent/selector wrapper/selector/path admit/weight rows/pathslots/terminal/rational/path原件/bounds/result/final。
第二完整固定权重图32,334,784不调用；第一完整图与真实WAIT全保留。
两个renderer arguments=2*(98304+4096+32768+4096)+8*4880+2048=319616。
两个原renderer=1107136+4538368=5,645,504；4阶段不改，不说免费。
六component固定合96,543,078。
组合自身361,536=entry98304+admit8192+intent32768+3*4096外层+2*1024arg+2*4096render+35904完整渲染hash+16384transfer+131072result+16384final。
总96,904,614；初始0时Spre+Spost至多619077，总99,999,999，剩1。
实际大小未知，多1字节或先消费2单位都可能使最宽声明失败。禁止据纸账宣称实际已通。

## 4. Owner长度边界的真实来源

S按同一readonly事务中5个current snapshots及全部outboxes的length之和定义；零长outbox也保留行，不当作没有事件。
原MODEL_SNAPSHOT_CAP262144×4+CONTROL_SNAPSHOT_CAP1048576+四个非空EMISSION_CAP65536=2359296，来自既有source gate。
原durable_bridge.encode执行torch.save，只有旧总4MiB门；模型数据和其serialization overhead不能仅由tensor逻辑字节替代。
新pre/post帽为调用前明确字段，length门对实际完整集合求和后才取raw，不让caller少报行或跳过大blob。
619077总帽是剩余预算可接纳的声明域，非原serializer推出的最大实际长度，也未实际观察。
它可能在已真实commit的READOUT或CLOSE之后触发；原失败/pending/commit不回滚成未发生，不自动重试或换Work/run。
如原唯一实际超帽，要保留原失败并重新审新的算法/费用版本，不能仅改数字“通过”。

## 5. 位宽与有限循环

scope epsilon保持512bit约分Fraction；原weight共同分母128bit，Q2^127；bool严格拒绝。
全部784+4096原字（含padding）过原f32_scaled；speech误差只按原valid前缀归一。
Gram signed numerator显式313bit，den=2^298*n*(speech为4)，最大2^312。
原quadratic/完整终值1024bit门与P256域不放宽；closed box仍[-4,0]，原fee/参数binary64字作为精确常数。
交付误差新乘积cn≤2^256、分子≤5*2^251、分母5*2^276，暂存≤511bit；纯整数ceil，不用float容差。
原topology每节点最多4边；action≤17ASCII、index≤2477、fee≤312500000，保守每节点JSON≤300B。
2478*300+32768=776168<786432 prepared帽；除此之外仍执行实际canonical cap，不称任意元数据必fit。
4模型×22params、每模型≤256子模块、target3、连续性快照≤8192symbols，各loop由明确门约束。
共有一遍完整Gram、一遍full graph、至多36path slots，两个renderer总4880word；未处理轴不省略。
初始Work map额外限制≤64键、canonical≤8192B；原entry/final记录前后保留；完整final仍执行实际cap。

## 6. 正常原字节/文件容量

producer29件=8private+1edit+9preclose+1bank+9postclose+1receipt；
bytes≤2035939+Spre_cap+Spost_cap，保原64件/16MiB硬门。
family初始7件≤1540096；shared5件≤1654784；
envelope8件≤8028160；coordinator4件≤409600；两个arguments2件≤32768。
family Journal累计26件≤11665408，保原128件/64MiB硬门。
compose Journal6件≤117824：intent16384、两个完整F32合19520、两个metadata16384、result65536。
三层61件原始字节≤13819171+Spre_cap+Spost_cap，最大声明≤14438248。
bank/edit/receipt复制和hash各层均已重复计入，无隐式dedup减账。
该原字节数不含Python/tensor对象、source缓存/trace别名、SQLite页面/WAL或进程RSS，不能默认Torch-free512MiB路线。
私有checkpoint/targets/bank/rendered字不得随公开源码发布；Runtime另绑私有返回路线。

## 7. 前缀与返回

entry_units_before是entry收费前，work_before是原Meter entry预留后的快照，两端不混称。
producer/local图/path/renderer完成值在末check前留存；后错保原primary及部分Work。
Journal cap失败不删除原件；实际执行不足一条成功路径时，只报已有attempt/return，未发生不补0。
compose记录used_units_before_record不含该record hash/final；最终对象work_snapshot和trace保留后段真实计费。
无time/CPU保证。真实source/profile/尺寸/owner/时间不满足时拒绝，不用“已准备”标志跳过。
