# 静态上限与实际执行门

这些是源级上限与失败门，不是已测耗用或完成承诺。CPU、wall和记录I/O分列；不把原portable约406秒wall当数学CPU成本。

## 固定调用树

每row5决策，每决策5sigmoid exp、5logit exp、5action exp，共75exp interval；每row12log interval及20双端cubic。两owner48行给7200exp/1152log/1920cubic。48共享hard-terminal表另1008exp，四context另192exp与8log。总数8400/1160/1920；每interval固定两个endpoint，相同endpoint也不省调用。cubic总步数1920×2×192=737280。

每exp endpoint主循环128次，每次约3个带计数区间运算；log相同量级；cubic每步一个精确多项式比较。24,000,000门统计instrumented Math调用/比较，不是CPU指令数。未单计的常数次整数运算和字符串投影受固定循环、4096bit中间量、字节和CPU/wall门约束。全输入scan中13,052,136原word字节只作惰性解码/身份处理，不做旧forward。

## 完整返回大小

primitive格式固定，整数用有符号hex。exp端点≤2304B，log端点/ln2≤1024B，exp/log interval wrapper≤384B，cubic双端完整返回≤2560B，域交集≤384B。大小检查在完整返回进入trace之后，超限失败，不截短值。

exp上端证明见主稿§6：scaled endpoint不足321bits；log的x最多321bits、输出约200bits；cubic最终差分分子不足约772bits，192个分支位原样保存。这些尺寸不依赖浮点结果是否漂亮。

| 每row返回类别 | 个数×字节门 | 上限字节 |
|---|---:|---:|
| exp endpoints | 150×2304 | 345600 |
| exp wrappers | 75×384 | 28800 |
| log endpoints | 24×1024 | 24576 |
| log wrappers | 12×384 | 4608 |
| cubic intervals | 20×2560 | 51200 |
| proved-domain meets | 25×384 | 9600 |

内部小计464384B。固定21node/21path的state/features/gross/probability/CE返回另留64KiB位数预算，再留字段/JSON envelope余量，完整row门640KiB。它不是删除node/API返回后的摘要。

48terminal-table门160KiB/行，96row门640KiB/行，4context门512KiB/个；input-admission完整返回≤3MiB，ln2和比较各≤1MiB。151request各≤16KiB。即便将这些完整门都计满，success结构总量小于77MiB；另外最多3MiB保存失败返回，records总门80MiB。某个门不足必须明确失败，不改格式或缩减结果。

selected原frame≤6MiB，INDEX<1MiB、六小原件合计<1MiB，source proof等每个非record原件≤1MiB；Matrix/RESULT及源状态/索引/过程总量另有余量，并由打包前全文件总量≤96MiB门实际复核。ZIP允许112MiB以覆盖包装和deflate膨胀，≤1500成员，每个成员全SHA/CRC/EOF。该archive上限不适配旧32/96MiB云档案profile。

## 内存、磁盘和截止

惰性scan每frame≤256KiB，最多96份选定图转成48共同输入后释放旧producer对象；不导入NumPy/Torch。单row trace≤1024小返回，完成后只留J/H端点及receipt，不在内存积累96份大trace。48常量表只有1008小exp结果。源码与输入绑定有独立大小门。

运行明确设AS512MiB；上述对象估算不是Python RSS证明，实际超门失败。起跑free512MiB覆盖96MiB未压证据、112MiB归档及失败/目录余量。root仍须在真实host核CPU/wall/输入路径与支持的profile。作者未测本资格速度，也未承诺成功。

数学deadline为entry+480；任何数学超时先装entry+540不可捕获后备。结束数学后所有关闭步骤共用min(entry+540,math_end+60)，到期os._exit(124)，不依赖可被局部except吞掉的一次性alarm。
