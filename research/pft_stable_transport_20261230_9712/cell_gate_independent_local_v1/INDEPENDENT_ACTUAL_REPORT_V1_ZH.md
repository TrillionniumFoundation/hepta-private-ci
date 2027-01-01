# 固定 Cell gate 独立整数验收：一次实际结果

## 结论

一次本地CPython标准库整数验收exit0。独立完整2^-149解码/固定2^133 divmod ties-even量化，与生产V8构造输出的1536 teacher中心全部相同；768 teacher-protect平方距离、12个最小距离/最低tie索引、12个floor(D/4)、7776字节完整body全部一致。全部12个Di严格正。

独立查询另计：76个缓存量化向量各完整计算12球，12 teacher全部route1、64旧保护全部route0。64保护由旧32及已曝光32组成；不包含另行准备的全新64。生产未输出64保护量化向量，本次8192词仅独立计算并用于距离，逐词对照生产的数量明确为0。

这证明固定旧锚点的整数门、body布局与现有构造一致。没有运行HIA/native gate、模型或新64，也没有证明全分布保持或物理去中心化执行。原JS独立参考仍source-only，实际语言是CPython，不混称JS通过。

## 来源与冻结

- 规则commit：6b3a5c9a147a8da05e23883e0dad0291989ae8a4。
- 生产source：blob a765da58cc439521b2a5a52e272480b09eb39406，20106 B，SHA9c68125df1d07df13be4d84ed168951abd0ed4f7048de03fb7176b0d71cd9301。
- 生产唯一原结果：blob21ba031d1c3d727847030f8e0f27c9709b2bc5b3，94744 B，SHAe0fc386041e637dd8dd4b6f6ec034a8e4a6d4ff0297873141713150c226273f6。
- AFFINE：blob2452d4ad33131196a4ec07ad93d9fdbd38faf1fa，86463 B，SHA1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316。
- 独立checker：19432 B，SHA5ccd13afb58065017c08bc722f4289f9ad2eb1933401147c712ddd29204a81c2；冻结SHAc6fc8818efc76953fcfed729691dd64df44a0a7861c9a7275609ae18e6690b5c。
- 准备tree1846d2b4dfb742cb3e4d3669170ce34d12529f5b，3件完整readback；之前静态peer与JS参考treec6e43d38f51e7847bfc27606bc394e844e052ee6，4件完整readback。

源码/原JSON/冻结在执行前后身份完全一致。四份JSON全字节绑定后才parse；capsule/三段/76行另核SHA。body候选段另对固定旧1536 B候选SHA3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7核验，属于绝对替换行，不是delta相加。

## 实际工作量与成本

| 项目 | 本次实际 |
|---|---:|
| audit调用 | 1 attempted /1 returned |
| 独立量化词 | 9728 attempted /returned /validated |
| 固定divmod | 9728 |
| 量化half分支 | above4541、below4802、tie-even-down189、tie-up196 |
| teacher中心对照 | 1536 |
| 构造距离复算 | 768对、98304坐标、294912减乘加 |
| min比较/radius除法 | 756 /12 |
| 独立query | 76 attempted /returned /validated |
| query距离 | 912对、116736坐标、350208减乘加 |
| 闭球比较 | 912 |
| 文件读取 | 12次、438138 B返回 |
| SHA | 95次、575058 B |
| JSON parse | 5次（含freeze） |
| Base64 decode | 2次、49784 B |

主要距离算术共645120；不包括SHA、JSON、Python整数底层步骤或进程管理成本。并非0计算。

内部wall0.2544423260005715 s；process user0.302984 s、system0.051866999999999996 s；RSS14464 KiB。这一rusage覆盖进程启动至最后身份核验，而内部wall从main入口开始，二者起点不同，不能据CPU大于该wall推断并行。内部均截止最后JSON编码/write/fsync/stdout/exit前。

外部Bash time -p包住timeout和child，real0.37 s、user0.31 s、sys0.05 s，约0.01s分辨率，含小监督开销；外部RSS未采集，保留null。exec API自身wall0.324503313 s是另一宿主观察窗，不替换Bash计时。CPU10/12s、AS128MiB、内部30s、外部35s+2s杀死预算均未触发。

## 原始结果与边界

完整结果144992 B，SHA1aa51ae1574997145711573e37077636e4befba27b8730fd3464e88a8a64faa8；包含独立76×128量化向量、全部768构造距离、全部76×12query距离、row identities和partial账本。数字body7776 B的SHA61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744。

执行前已读取实际schema与计数，未声称data-blind。一次metadata AST/SHA预检与一次结果原字节回收不调用量化、距离或模型；已分别留回执。没有重跑生产constructor、旧suite、solver、RNE、NPZ、tokenizer、模型；没有触碰旧UNKNOWN。

静态证明的条件依然是：有效输入先过有限/|z|≤256门；整数Q在±2^24；平方距离≤2^57；任一旧锚点非法或Di=0必须整批拒绝。查询门选择完整W0/W1，不可在teacher球重叠时把多个patch累加。新query隐藏是否同一body、native执行是否读取同格式，仍需单独接线。
