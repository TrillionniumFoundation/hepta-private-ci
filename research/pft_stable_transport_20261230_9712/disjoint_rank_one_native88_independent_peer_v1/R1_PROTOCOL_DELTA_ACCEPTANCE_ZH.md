# 12patch native88：R1 协议差异独立复核

## 结论

原V1唯一必须修正项已在R1闭合。固定新树 `d5278511c91e0349eec79582ad37341433c20c0d`、目录 `disjoint_rank_one_native88_v1r1/`。R1仅改变实际source中的协议和freeze；其余14件实际source的Git blob与已全文审V1完全相同。没有新的生产代码、权重、半径、token、科学门、预算或运行请求变更。

在本次限定的源码/合同静态范围内没有剩余must-fix；可以继续准备并独立审阅正常运输入口。此结论不等于真实执行准入或候选质量通过。

## 字节与差异

| 原件 | R1 blob | bytes | SHA256 |
| --- | --- | ---: | --- |
| PROTOCOL_V1.json | 7278114ea782908e7a6dc119c0b42d09fc948aa3 | 12764 | b5b5970a98f21de1e3b060770e1eab91c385af14ee72291ec7fbda620d0853c1 |
| SOURCE_FREEZE_V1.json | c5a5a06f672033b079e231e9b813d166e0d69966 | 2289 | 3c4dbda3640d6d5d56f39fd243a32b5793e6fc197f524feda3df8e09d01aec46 |
| V1_TO_V1R1_PROTOCOL.patch | 56de52f36ba312d7cdcd9cf2d52e432fa6bd9b61 | 5295 | 68d5c3b758a474ec252218660d5957798456b03156cfdbfe6dafbafda7fb2b6d |

独立逐行读取5,295 B差异；将其中协议4个hunk和freeze1个hunk仅作为文本变换应用到已保存V1完整字节，逐段原上下文/行数均吻合，结果逐字等新协议和freeze。没有执行任何生产源码。15/15新freeze成员与新协议或V1原相同成员的完整size/SHA一致，全部14个未改source也按新旧树blob身份对应。

## 语义闭合

新gate现在准确描述6,528 B的12条交错544 B记录：原型hidden相对offset0/512 B、只保留不解释的原系数offset512/24 B、半径offset536/8 B。独立patch资产为18,432 B、shape[12,3,128]、cell stride1,536 B、固定编辑行[0,2502,4797]。与实际router和teacher prototype绑定一致。

半径说明改为已发表保护距离与其它teacher距离最小值/16向下取整，并绑定既有radius来源blob。route0父，route1..12为cell index+1，多于一命中抛错；保留本程序内不调半径。没有将旧共享W1的重叠政策套给新12补丁。

另外两处限定是正确的：旧shared-gate theorem/commit只重命名为基础/历史来源，原值不变；24,960 B更名为factor_and_patch_asset_bytes，避免将两份小资产误称全部运行输入。其余科学、provenance、输入及预算内容没有改变。

中文R1说明同步source ZIP预测167,312 B、base85 209,140字符，与source字节增加1,132 B一致。这仍是构建前预算；未来完整可执行entry须实核不超过262,144 B，不能替代正常source/ZIP/输入身份和收取审阅。

## 历史与边界

原V1 tree `fafeb6566aa68f948370f13589ea2db1591a0c6e` 和独立peer tree `934d642fc410d7aecc1639cf5cc3a9c3598dcecd` 保持。V1协议错误是派发前发现，未冒充一次科学执行失败；V1的44KB历史总diff未全文审的范围不改变。本次R1的5,295 B最小diff已完整审并独立精确重放为文本。

原完整peer关于full-head、teacher/free gold范围、64全词表父对照、76字段恢复、无handle UNKNOWN及成本截止等结论继续适用于原字节相同的代码。外层完整失败收取、最终transport大小/URL与正常准入仍需后续审阅。

本轮0 import/AST编译、0数组/模型、0资格、0H、0normal plan/execute/collect、0ref更新。indexed13未因本复核派发；等待Root该独立任务的正式唯一链准入。
