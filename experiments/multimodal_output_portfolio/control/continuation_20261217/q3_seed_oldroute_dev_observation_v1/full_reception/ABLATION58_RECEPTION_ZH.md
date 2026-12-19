# 同一 seed 旧路由开发集观察：58 件实际原件验收

## 结论与范围

完整收到 58 件原始业务文件，共 16,217,610 B；双 manifest、全部 ZIP CRC、逐文件 SHA、32 位浮点原字及保存记录间的精确有理关系均通过。本轮独立保存数据检查 17,222 项，传输/归档检查 1,093 项全部为真。
本次只重建保存记录的计数、费用与区间差值。没有运行模型、codec、评分器、exp/log/区间引擎、优化器或归档中的源码。原 parent passed=true 和 child exit=0 是已接收回执中的实际值。
父回执的 elapsed_before_publication=27.52429169137031 s，aggregate CPU=22.481192999999998 s；父/子峰值 RSS 分别 71,315,456 / 457,371,648 B，不能相加。461 B stderr 是原 PyTorch tensor→scalar UserWarning，全文保留；stdout 为 0 B。

## 归档与传输身份

XZ：4,359,436 B，SHA256 75d174320373b6147ccae60346241ecf957afb3c0bd62ca89ef75828c28003e9。
正常 create_blob 已返回 d2ab2aa7050b49ea8bd6414fe5c28f7ebb1342cc，与原字独算 Git SHA1 相同；本次未宣称完整二进制 Git 回读。
RAW ZIP：16,226,804 B，SHA256 cb9b9df724393d19f699a34d647c82da6c820f02926d94436edd98465fe90f59。计算 Git015b47f5aa27abac9b578fbaa147aefae80946c0 不是另行上传的对象声明。
固定 desktop 路径/version 共 67 次成功 binary_read；index7/17/60/61 的四次 SSH255 / Connection closed 原件保留，并只读重试相同版本。未重新压缩或重跑观察任务。
64 MiB 上限的单流 LZMA 反解已核 EOF/无尾随数据、ZIP 全 CRC、唯一安全普通文件名及全部原字 hash。正常 file_info、67 成功读取与4错误的原始 JSON 字符串均单独封存。

## 三种不同的模型身份

| 名称 | 完整 checkpoint | 实际路由 | 本次计算角色 |
|---|---|---|---|
| A accepted_oldroute | ef11b38c… / 3,308,492 B | current-h-v1 | 缓存原 Q3 baseline_dev |
| B seed_oldroute | 95899eac… / 3,308,492 B | current-h-v1 | 新观察8个dev树 |
| C seed_memory | 95899eac… / 3,308,492 B | text-initial-memory-v1 | 缓存原 Q3 retained dev |

三个 functional identity 分别是11326eb1…、d92f5237…、6d982f32…；完整字段在实际 functional_models.json 与报告中。
B 与 C 的生成器原字相同；A 不能替代 B 充当“同 seed 旧路由”。两份本次保存的完整 checkpoint 与原 Q3 对应文件逐字相同；φ切片 [57088,57548) 的460 B均为 dc100bc7…。
当前 accepted identity 始终为6d982f3218a6da6edd5dc5d185b3fd4f2d3aa05f74a6b5d64e25d139dca6c664，本次没有模型接受或参数改写。

## 原字、计数与路由隔离

本归档只有8个新增bundle，共7,272,652 B，包含8×76=608段完整原媒体。每段连续offset/length≤32768/SHA、19×4模态和整bundle无隐藏尾字节均已核。
16份缓存tree record的bundle原路径不在此58件归档中；其22份tree/content/interval/input原字与已经接收的Q3文件全等。另从已核Q3本地档案读取8个memory dev bundle，独立重哈希其608段，未虚构它们属于本次58件。
三个cohort合计216个保存actor节点、1,752条叶路径已核：F32概率的精确表示值、归一化、Hamilton counts、全STOP/两层chance法则、每树1024/每cohort8192的概率计数总量均一致。质量字段只按已保存有理数聚合，没有重新评分媒体。
43个冻结输入角色与原RUN/前后检查表相同；其中40个可映射至已接收Q3原件的角色本次再次读全字核同。其余外部RUN/source/native身份保留来源针，不冒称本次重新取齐所有Q3外部源。
同一 seed 的 B↔C 比较，72个policy节点除新增memory字段外全等；584条路径及counts全等；456段非text媒体和24段root text媒体原字相同；128段末层text原字全部改变。8个memory c与新旧路由h0原字相同。
这些逐字关系与原 route_checks.json 的所有boolean及128条明细一致。保存数据支持该有限实例的路由隔离；不推广为一般模型或所有状态的不变性。

## 保留全部正负结果

| 保存的 after−before | 有限dev CE区间方向（含原Q32误差余量） | uniform-μ text均值差 |
|---|---|---|
| B−A | 严格为负 | −96607/26209920 |
| C−B | 严格为正 | 159603/82998080 |
| C−A | 严格为负 | −175583/99597696 |

三组 expected fee 差均精确为0。C−B的其它三模态uniform-μ与policy-weighted质量差为0。原区间端点、policy质量差和期望净奖励差在报告中完整保留。
区间差仅从三份原始严格interval端点作精确减法，并保留1/2^32差值余量；未重算区间算法或声称新全局最优。
这是已观察有限dev benchmark上的三种law路径分解，不是完整factorial实验、未见数据的确认性检验、新训练选择、质量floor准入或新的accepted checkpoint。

## 接收边界和读者负记录

独立数据校验器首次完整执行即exit0；此前探索性读取用过错误的nodes字段、四份本地参考拷贝曾多一个LF、最后计数打印曾用错带点文件名键，均在读者历史中记录，正常科学原件未改。
本地完整目录：/tmp/hepta_ndu_20261217/q3_seed_oldroute_dev_originals_58/。
XZ与ZIP本地路径、58件逐字索引、72条正常H原件、完整17,222检查及数据校验器均纳交付索引。ROOT独占后续tree/ref；本审阅没有新的H进程、科学执行或CI操作。
