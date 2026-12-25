# 六条固定射线：最终入口、12例资格与装配限定独审

## 结论与范围

在所读新源码与精确映射范围内，未发现新的确定阻断。该结论是静态源码审阅，不是12例实际通过、metadata完成或六个物理点通过九门。
本次完整读取 entry_v1 的14件、qualification_v1 的6件及 assembly_v1 的12件，共32件435459 B；另完整读取三个BLOB_INDEX，共35件445924 B；补读4个相邻直接消费者23984 B，合计39件469908 B。这些原字均已首末完整回读并逐bytes/SHA256相等。
此前 admission/core/parent 的38件审阅不重做；只以其已核原字身份接新映射，并查看资格所调用的既有有限函数。146项历史复用均与先前完整取得的 external155 SOURCE_FREEZE 比对pin，其中bootstrap/prelaunch/upstream/e96_prerequisites四件补做全文首末核；本轮不冒称重读全部146个旧文件。
操作仅为固定Git blob全文读取、JS文本/JSON/摘要比较及手算案例预期；0 H、宿主写入、import、AST、fixture、NPZ解码、模型、AD、LP、SMT、Git ref操作。

## 1. 精确差分与不可变来源

四份补丁逐目标反构，再正构；8目标、16 hunks、+648/−38全部逐字吻合。其中工作表与policy由旧单行JSON变成格式化JSON，行数不等同语义修改量。
五个原入口为 contract/gate/run_once/collect_once/prepare_identity；另两JSON和 external_boundaries→ray_boundaries。每个反构父bytes/SHA均与原 external155 freeze 对应条目相同。
新 ray_prerequisites 是薄回执消费者；原 bootstrap、ownership、prelaunch、recovered_runtime、runtime_extra 和 RUNTIME.json 保持旧pin。补读确认bootstrap消费真实connector回执，prelaunch按新freeze.locations验证，upstream仍为24历史/22同字/2显式epoch且保留10原训练输入，terminal拒绝非整数exit及缺EOF。新物理代码/原五门/四鲁棒门未在本批再次修改。
PREREQUISITE_POLICY 的60个 baseline115复用目标全部仍为旧字节；新增ray模块列入不受旧115资格覆盖的范围。旧word12与实际stdlib word来源表仍分开。范围注：继承e96_prerequisites返回的旧66件/e96_endpoint_inputs说明不作为本次新数据读取范围；新ray按ray_inputs的38次原件读取理解，不能据该历史说明声称新child重读全部旧66件。旧32及external24是历史证据，未替代新12例。

## 2. 12个手算oracle与失败语义

|序号|案例|独立期望|
|---|---|---|
|1|原训练格式精确扩大|正常返回；最小f32次正规2^-149的f64字为0x36a0000000000000；负零为0x8000000000000000；1和1/2分别为0x3ff0000000000000、0x3fe0000000000000。|
|2|x dtype改为f8|指定 training_NPY_exact_layout。|
|3|x shape改为(256,256)|指定 training_NPY_exact_layout；元素总数相同不够。|
|4|target首字NaN|指定 finite_original_F32。|
|5|同一x.npy目录名重复|指定 exact_NPZ_inventory_no_duplicates。|
|6|非零观测对应mask=0|指定 original_training_observation_and_target_range_no_new_normalization。|
|7|重复ID|指定 training_ids_and_labels。|
|8|完整H投影且profile对应|正常返回；明确为合成fixture，非实际H回执。|
|9|exit_code为bool|指定 same_completed_actual_ray_H_and_fixed_profile；生产函数要求type为int。|
|10|请求profile不相同|同上指定拒绝。|
|11|三点均无CE|正常返回133件、3份ROBUST_DECISION、0份CE_TRACE。|
|12|三点均有CE|正常返回181件、3份ROBUST_DECISION、48份CE_TRACE。|

这是4个正常返回、8个指定拒绝，共12个预期案例。三类API尝试数7/3/2、返回数1/1/2，合成archive恰7个；archive每个≤410000 B、总≤2870000 B。有效完整扩大98304值、98304次原字roundtrip、4个header、512行检查；所有案例扩大attempt总帽688128。
拒绝分支只接ValueError并核精确消息；全局TimeoutError不作为指定拒例通过。Reads报告在finally保存，字节预约/释放及cleanup仍核；非指定异常使当前case failure并退出，后续案例不会被伪造完成。
资格自身的首末源/runtime/FE_TONEAREST和完整RESULT回读保留。若结果写后或stdout后deadline拒绝，实际进程仍非零；后继必须同时核实际H，不能仅用已写passed字段放行。
资格前的设置/来源失败可能尚无RESULT；该情况由Root实际非零H保留，不能算12例通过。本包没有实际执行这些案例。

## 3. 一次资格连接两个真实冻结树

资格分别完整读两树文件，要求每树≤192成员/8MiB及遍历≤512项，拒绝symlink、非普通或nlink非1的源文件。两实际SOURCE_FREEZE均须与传入SHA相同，且位于各自固定根。
两树的173个freeze成员只能在 RAY_INPUTS.json、RAY_H_STATUS.json、RAY_DISPATCH.json 三项不同。原runtime158首末完整字节核验；未导入numpy/torch，也不读取真实训练archive或ray form/check。完整源闭包不等同完整物理行为已验证。
Result按old/sharp_quarter保存各自根、freeze SHA与完整文件表；两者来自同一次资格。ray_prerequisites精确核本profile表等于当前freeze，并核两表除三文档外相同、根不同、12名称/指定错误、runtime身份、attempt/returned及零模型/AD/exp-log/LP声明。
新PUBLICATION模板所有未来commit/H/SHA/结果字段为null；源码模板不能直接通过门。原 terminal() 的H0、完整持久终态和双EOF要求继续作为资格准入的一部分。不得把旧资格H或source-only声明填成新实际成功。

## 4. 172→174与源字节上界

|项目|old|sharp_quarter|
|---|---:|---:|
|初始文件|172|172|
|原external155逐pin复用|146|146|
|新或替换文件|26|26|
|初始payload字节|1347910|1348002|
|metadata生成RUNTIME_EXTRA和SOURCE_FREEZE后|174|174|
|按1MiB extra+64KiB freeze算总源上界|2462022|2462114|

每张map的目标唯一、绝对source/target路径及目标相对路径逐项核；SOURCE_PLAN.files与map推得表精确相等。29个联合新staging路径全部指向本次或先前已审不可变blob，bytes/SHA/blob一致，不表示主机已经物化。
初始map不含两个metadata产物。prepare_identity在原物理epoch上首末核源/runtime/upstream后create-only生成两件；174计数与8MiB源帽一致。1MiB extra、64KiB freeze、4MiB metadata输出帽未扩大。
纯文本计算：在extra字节数取1048576、SHA长度64且其它固定字段不变的上界模板下，compact freeze分别26761/26841 B，均小于65536；这是序列化上界，不是未来实际freeze。
两profile的整个共同源表除了三份profile文档外逐字同。实际RUNTIME_EXTRA也必须相等；自然metadata漂移会使资格拒绝，不能由模板直接假定相等。SOURCE_FREEZE自身含新位置及不同profile pin，按定义不要求字节相同。

## 5. 七个请求和实际物理调用

|阶段|次数|解释器|H秒/内存/CPU|
|---|---:|---|---|
|metadata|2|固定physical recovery venv/bin/python|180/512MiB/100|
|interfaces12|1|/usr/bin/python3.14|120/512MiB/100|
|prelaunch|2|同固定physical venv|120/512MiB/100|
|science|2|同固定physical venv|3000/2GiB/200|

七套argv均包含 -I -S -B -X及对应cache路径；cwd均为/home/qian-qi/.cache，key互异，输出/cache为独立新路径。metadata绑定实际对应SOURCE_PLAN SHA；后继的freeze/publication/receipt占位明确待Root实产。
系统Python仅用于纯格式资格；metadata/prelaunch/science使用未改物理RUNTIME要求的venv。collector用自身sys.executable派唯一child，附新child cache和launch+2400绝对deadline。没有借新profile替换原物理epoch。
已有owner的单子进程组、wait/ECHILD、stdout/stderr完整保存、首错与cleanup保留；collect_once只改父检查路由与结果键。父端在原源/runtime首末门之间调用已审 ray_saved_outputs；实际九门不由contract的静态source_only标记推断。

## 6. 科学门与费用没有被资格替换

每profile固定7103/8207/9301的k0，三个固定点均评估；数值拒绝不跳过后两点，技术失败保持incomplete。无方向重选、无holdout选点、无新reverse。
原五门包含同训练512、完整actual96-word位移的p>0和gain_lower≥p/4；新增四门保持同µ、epsilon=1/512的root/quality/pixel/MAC。cheap拒绝仍使CE及鲁棒root为None，不把None算通过。
每profile上界保持3102 forward attempts、1179894 dense、1986174720 MAC、1536 paired rows、48 volumes、12414参数copy；父端37选中成员×48完整重折及两端来源读取沿前三批已审合同。上游9216 reverse单列，本次0。
child最大181件、父附件9件、outer新增6件，总196件；总输出4GiB、3GiB NPY、单文件/流128MiB、单行16MiB原门保留。科学child2400/owner2640/final2990/H3000秒、6GiB起始空闲/256MiB保留不放宽。
资格158 runtime每遍30395828 B、两树各首末源码读取、合成archive读取/解码另计；64MiB ray-input帽只覆盖其既定数据准入，不冒充所有runtime/source IO。

## 7. 本次未声称

没有启动7个请求中的任何一个；没有消费未来metadata、12例结果或六点物理输出。旧ray字值reference+nominal PSD合格只作新固定候选来源，不是实际九门或δ/B证据。未知未来桥、未见域迁移、完整HIA lowering和生产采用均未提升。
本报告与READ_IDENTITIES/MANIFEST只创建不可变Git blobs；逻辑目录用于发布命名，未宣称ROG目录已创建。Root仍为唯一H及ref发布者。
