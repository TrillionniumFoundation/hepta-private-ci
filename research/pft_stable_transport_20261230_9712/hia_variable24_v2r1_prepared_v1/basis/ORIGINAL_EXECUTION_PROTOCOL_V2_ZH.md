# Variable-roster Gate V2：24 个固定字节例的正常有限资格协议

## 1. 状态与对象

本包仅准备源码、请求和预期，没有新context、Core verifier、VM、native、模型或ref修改。Core原字节来自tree bf7262afb0b003f4ed349ec3377bb8bb923b0e00，blob f619eaf7537157478fdc7f97fe95be4dcb4eb3b9，33359 B / SHA256 85f21fd7b72cf0617585d5d551ef32c2bf2026b4c56027f8e7b7c84c932785aa。canonical仅去最终LF：33358 B / a3c8e04cf089c5278dfa853b4efb9dbf2726b2ee63ff2736ad920885972b9936。4函数、27块、195个source op；本包不修改Core。

新namespace pft971240-q16-variable24-v2，state q16_variable24_v2_actual_state。入口runQ16Variable24V2定义本身不调用工具，必须经Root另外正式准入才可调用一次；已有state时拒绝，不清空、覆盖或重进旧任务。

本组有效N只取1、2、12。合法N64的33312 B body单独hex已66624字符，超过原65536 inline门；N65拒绝不等于N64成功覆盖。140真实hidden也未运行。完整N域源码数学、V2 codec资格、旧indexed13和本次未来有限机器观察分别报告。

## 2. 精确ABI和错误顺序

入口q16_cell_index_bounded_v2(readbuf query, readbuf body, u32 generation_lo, u32 generation_hi)->u32。两个readbuf展开为四机器字，加两u32共六SysV参数字，沿用现有正常borrowed-byte ABI，不改后端/profile。

body为32+520N：魔数5046544749563200，LEu32 version2、N，LEu64 generation，LEu32 dimension128及reserved0。每record为128个LEu32偏置中心及LEu64半径平方；中心0..2^25，R0..2^55。query512 B为原F32位值，完整验证有限且|x|≤256，再用原RNE Q16 helper。

generation只用两个精确u32构造/传递/比较，最大值两半各4294967295；高位case含low1/high2147483649。完整u64绝不经过JS Number。两参数、header字节和buffer SHA均冻结。

返回0为miss，1..N为首index+1；80000000 query非法，80000001 body非法，80000002 allocation failure，80000003 generation不符。所测高码是正常returned u32，不是ABI失败；包装层先核自己的高32位状态，再解Core低32位。没有故障注入malloc，不覆盖80000002。

源优先级：query长度、body最小长度、全部header字段、精确extent、generation、全部record数值域、分配、完整query量化、距离。所有低码前均已验全body和全query。错误优先级不能改写成“所有query数值错误先于body”。

## 3. 24个固定独立预言

“中心0”为偏置2^24，“中心−256”为偏置0；普通query全+0，未说明R均0。

|0起序号|固定内容|预期|
|---:|---|---:|
|0|N1中心0，generation全64位1，两参数匹配|1|
|1|N2中心−256/0，generation8000000100000001|2|
|2|N12前11中心−256、最后0，generation1000000000000001|12|
|3|N2两个中心均0，固定首命中|1|
|4|N1中心−256|0|
|5|query全−128/rawC3000000，中心+128，R2^55|1|
|6|同上，R2^55−1|0|
|7|body gen0000000100000001，expected low1/high2|80000003|
|8|body gen全1，expected lowFFFFFFFE/highFFFFFFFF|80000003|
|9|N2首球潜在命中，末record末中心词2^25+1|80000001|
|10|N2首球潜在命中，末record R2^55+1|80000001|
|11|N1中心0，前127 query词0，末词qNaN7FC00000|80000000|
|12|N1中心0，首query词C3800001，其余0|80000000|
|13|query/body都长度0|80000000|
|14|合法query，body仅31个零字节|80000001|
|15|N1魔数首字节置0|80000001|
|16|N1 version1|80000001|
|17|只有header，N0|80000001|
|18|只有header，N65|80000001|
|19|N1 dimension127|80000001|
|20|N1 reserved1|80000001|
|21|N1准确body后多一个零字节|80000001|
|22|query末NaN且N2末R非法|80000001|
|23|N2末中心非法且generation高半不符|80000003|

第1例先拒一个首坐标再完成128项；第2例先拒11个首坐标再完成末球128项。第0/3例重合零半径球只测Core允许域及首index，不作为真实参数场分离见证。第4例首坐标差非零而R0。第5/6例每坐标Q16差2^24，平方2^48，128和恰2^55；第6例到最后坐标才拒绝。半径2^55+1原LE为0100000000008000，2^55−1为ffffffffffff7f00，没有先转不安全Number。

第9/10例禁止首球命中掩盖后续body非法；第11例禁止前127词匹配掩盖末query非法。第12是有限越域值而非NaN。第22/23验证所声明的错误优先级。预期均为手算/源顺序推导，未调用生产函数生成答案。

## 4. 字节与源路径资源

workload为55423 ASCII/UTF-8字节，SHA003585eee1ea904518e0f55e9e598981b0383675793cdf012a41255dd52d4bfd，余10113字符。Core33359字符也通过原inline界。最大实际合法body为N12的6272 B；foreign_buffer_exports=33312是现有workload字段中的完整ABI上限，不是profile扩权或N64已执行。

24例外部buffer合计31752 B、最大单例6784 B，均两distinct external roots，空长度也保留身份；外部快照不计入Core heap。每次成功cache分配1024 B。原workload32 MiB/每buffer1 MiB、reference每call10000000步/16 MiB heap/256 call depth保持。

allocation逐例为[1,1,1,1,1,1,1,0,0,0,0,1,1,0,0,0,0,0,0,0,0,0,0,0]；loan为[256,257,267,256,129,256,256,0,0,0,0,127,0,0,0,0,0,0,0,0,0,0,0,0]。第11例量化128词，只存127；第12例量化1词、未存任何词，均须走owned错误释放。

每role：9 cache创建/释放、1025内部量化、781距离坐标、1804对cache loan。两VM role共18 allocation/3608 loan；两native role只是相同源预期，不冒称native逐次malloc已插桩。四role共4100量化/3124坐标。每个返回要求live owners/bytes/local loans/chains/chain nodes全0。登记op及这些计数不等于全机器操作或CPU。

## 5. 一次正常链与失败语义

复用已完成indexed13协调/retained结构，只替换任务名、源SHA、24字面值及新ABI；objective/cost原文及issuedrefs不动。一次新的manifest读取超时，没有fresh discovery成功。实际context/proof/build必须匹配已成功indexed13的完整安装/profile pins，否则停，不替换profile、claims或数据。

8mutation：Core artifact、workload artifact、context、candidate import、core_admission、direct emit/shared、encoding_check、evaluate。前两注册在context计时之前；完整静态审阅与构造提前完成。context中只读manifest、candidate diagnostics、build三必要JSON，成功核身份后才替换下步issuedref，不猜URI。

预算300000 ms context/10000 ms native/268435456 B，candidate1/model_tokens0，warmup0/repetition1。两VM各24次、两native各24次，即48 VM+48 native。同ELF两role，outcome须unchanged，没有优化净收益claim。emit与encoding重构/重链接是两build，分别保全计费。

accepted/unknown只按原key和相同参数对账，最多initial、same-key对账、原job wait≤30s、final对账。每operation≤4 RPC，8mutation加最多12critical页，工具cap80；3JSON×4页×65536 B≤786432 B。client300s只阻止之后新operation，不声称能中断pending RPC；原身份终态观察不算重启。服务拒绝、普通异常、unknown、partial、预算结束均停新步骤，不换key/延长context/清state重进。

## 6. 完整结果、一次checker与费用

八阶段成功后driver仅记CHAIN_COMPLETED_PENDING_RETAINED_RESULTS_AUDIT。保全原proof/assumptions/evidence、context/diagnostics、两build、object/ELF、evaluation/measurements及私有全ledger；原16 MiB/512页/64artifact上限，超限保存剩余refs/cursors、不重跑科学。

retained checker只调用一次，成功路径计划326项保存记录检查，含48VM/48native各值/快照/完整原参数、两generation半字、terminal、源码/context/profile/install及两build。它不执行Core/VM/native。binary以完整SHA保全，不把同实现re-emission一致提升为独立ISA正确性。

完整globalledger及含无关历史的RPC仅私有Library/store留存。PUBLIC Git只给本context/request精确筛选的科学回执、源/字面预期、binary及成本投影；“.private”后缀不是隔离。两build、VM/native、FFI、handler、client、收取/checker按包含关系单列，不重复相加。未观测服务CPU/RSS/外部费用仍null，完整性旗标沿原回执。

本次准备只有字节拼接、SHA、JSON和静态源核对。0旧任务重放/模型/实际hidden/新拟合/采用/ref。N64运输、alloc失败、全输入native refinement、owner与active-generation事务以及多机性能均不在有限成功结论内。
