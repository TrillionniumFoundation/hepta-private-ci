# F64 receiver v3 名称覆盖修复：独立静态复审与前次审阅纠正

## 结论

已正常完整读取ROOT列明的7个新不可变对象：source、INPUT、最终PROCESS、MENU、WORK、CLOSURE、ROOT_REPAIR。逐字核实科学接收源码仅三处数组标识符由canonical改为canonical_ids，完整前后像正反一致；具体控制文件仅有相应身份、新输出namespace、读取字节数及修复历史变化。对这个精确最小修复未发现新的静态阻断；运行和实际验收由ROOT唯一负责，本静态结论本身不代替新作业真实终态及完整输出验收。没有运行receiver、Python、H、模型、编译或测试。

| 对象 | Git blob | 字节 |
|---|---|---:|
| receive_joint_f64.py | 2ebf900fac911d03f524a1c4f1892a9b6dc91083 | 27874 |
| INPUT.json | c25e2c84388d654438a36061d6f746d70e57b316 | 56750 |
| PROCESS.json（最终） | 2ca8a0d23211c29409906c3fd05d179904e5de54 | 6507 |
| FIXED_MENU.json | c4fb6f982c9a035079011046d0ea5f0cc47cc549 | 3097 |
| WORK_BUDGET.json | 79f36897b545cbaba3517dc9a52db8235b233fec | 3875 |
| SOURCE_CLOSURE.json | 604de4a7a31fdf7384735e06b85b3605d03b6bbe | 4036 |
| ROOT_REPAIR | 99cd4b17b90840152b49d9d2a362cd8e2964bfeb | 1700 |

收到的明确SHA列表为上述7件，未假称审过未提供身份的第8件。最终PROCESS已绑定新MENU/WORK针；未使用保留为历史的af9a5a5e7841fd8fce1489138de6f404383d6c43草稿。

## 必须明确承认的漏检

ROOT报告旧receiver作业1a29843e8c7-d253-33d2实际确定exit1，最终publish报TypeError: 'list' object is not callable。这不是UNKNOWN，也不是模型或新梯度科学失败。我已完整读取ROOT_REPAIR；本peer未另读该作业完整原生终态和stderr原件，因此不冒称独立观测其全部运行过程。

我在前次全源peer df13a89f914aab588d23e60d8efaee06e5d0f9c3中漏掉了这个module级绑定冲突。旧peer的“未发现阻断”判断不再适用于旧源码可完成接收这一问题。旧报告和1702项文本/元数据检查仍保留原字，它们没有证明程序运行正确，不能事后改成已发现此缺陷。

31行定义canonical(v)序列化函数。281行虽然缩进在try和for中，Python这些语句不产生独立局部作用域；canonical=[0,1,1,3,4,5,6,7,8]重新绑定同一module变量。publish随后解析canonical(v)得到list，导致出版失败。若第一个context其余检查完成，下一个context在234行canonical(rb)也将先遇到同样问题；finally的失败会使保存在内存的receiver_error无法按原方案出版。因此该问题同时影响正常遍历和异常出版，不能只描述为末尾输出格式错误。仅凭末尾trace也不能断定此前所有检查通过或准确观测到第一次未出版异常的位置。

## 三处修复为何足够处理已发现冲突

最终源码385行未增减内容行，只更改：

- 281行数组定义canonical_ids=[0,1,1,3,4,5,6,7,8]。
- 283行rec["canonical"]与canonical_ids[node]比较。
- 292行slope_cache.setdefault(canonical_ids[node],words)。

数组数值、JSON字段"canonical"和比较操作均保留。JSON函数canonical(v)、context reference的canonical(rb)以及publish中的canonical(v)完整不变。源码增加12B。按这三行做精确文本替换，得到的全文与2ebf900…相同；逆向恢复与旧3e170337…相同，没有额外科学变化。

对全部13个helper定义、使用的模块/内置别名和顶层循环/赋值上下文做了普通文本候选检索与人工作用域复核。旧文本找到的canonical覆盖在新文本消失；没有另见helper被后续顶层赋值或循环变量覆盖。此为对这份小源码的静态复核，不是执行Python AST或完整语言级自动证明。ROOT文中的“local array identifiers”仅表示局部修改的数组名称，不能理解成这些变量具有Python函数局部作用域。

## 具体INPUT和控制文件

INPUT相对于已完整读审的v2仅6个字段不同：output_root，receiver_source的path/bytes/SHA/Git，以及原科学模板副本的path。旧105科学输入、37件科学原件、实际科学INPUT/exit、参数块、原partial锚点、原菜单、阈值、结果和预算都逐对象保持。

新root为/home/qian-qi/HeptaRuntimeTasks/ndu-joint-f64-adjoint-reception-v3。source SHA256为01c5441d88213e4a31974914a4ceaa39c5d0861cf7e501353af2f3431c4ae67e，INPUT SHA256为5be3b431e9249815dec878b777b876e707bdd2dc9e1f79bae8818ce192ccb98b。原科学task仍是functional-v2，不得将全INPUT里的所有v2字串都改成v3。

PROCESS完整25个变化是新root/输入源pin、相应argv/stdin/cwd、3件stage文件身份、新MENU/WORK针，以及repair_of_receiver_job和repair_scope两项历史；与精确派生对象全文相同。MENU仅更新source三字段；WORK仅更新source四字段与两个+12B计数字段。CLOSURE给三行精确前后文，保留原数据针，并明确repair_parent_source。原v2完整差分与terminal修正历史仍在旧冻结包中，不因新CLOSURE采用直接changed_lines而删除。

251次正常完整文件读取从99878764B变为99878776B；加56750B stdin后99935526B。3件新增stage文件总119460B。总读取仍在128MiB上限内，单件帽、源work20CPU/35wall、累计publication24CPU/43wall、RLIMIT25/26、alarm43、外层45wall、单CPU0/100%/nice15/512MiB/swap0与两报告各1MiB完全不变。没有增加预算以掩盖绑定错误。

## 接收状态与后续门

旧数据接收失败的目录、日志、终态和旧peer保持；新namespace独立创建。此次是对已保存数据的固定修正版接收，不是重新执行科学模型/VJP/JVP。原科学新功能通过声明、原F32的13失败、partial79/96与thetaF=null依然分别解释。

修正只消除已知名称覆盖，不预填新数据验算结果。新接收须同时有正常exit0、完整RESULT/MANIFEST、accepted_complete=true；若再失败，照原有限合同保存真实终态及已有前缀，不重写成成功。原480词RNE纸面论证、完整容器/有限菜单关系与未保存全梯度数组的限制由前次peer保留，本附录没有扩大其证据强度。

本次50项纯文本/JSON元数据检查核了三行正反全文、完整派生控制文件、读取量及资源不变。未运行receiver或科学程序，未改ROOT工程工作树，未移动ref。

## 冻结前收到的ROOT实际结果

ROOT随后报告新作业1a29848ab1f-d253-33f5正常exit0，RESULT为a876c1aba8fb3a95ab080331bcc183f6196f40c9，MANIFEST为b91f7a00db60618fbf0c74071e9980477f4fdb54，原生exit为8ffb04c8d0c24331a8c93e9775b8ca9163b98b2f；报告251读99878776B和原有限菜单通过。这是ROOT交付的实际状态，不是本审阅者重新执行或独立读取该次完整结果所得。本附录仍仅证明上述静态修复和控制绑定；旧失败与漏检记录不变。
