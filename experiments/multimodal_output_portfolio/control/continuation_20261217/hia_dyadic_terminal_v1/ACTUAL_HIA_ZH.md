# HIA 三操作风险终值核：实际编译、证明与执行

2026-12-18 UTC。本轮的实际结果是：冻结的22项输入在baseline/candidate native/VM四臂均与原手推一致；对应object、最终ELF、五份SMT和完整成本账已取得并核对字节身份。代码只实现一个整数风险终值分子，未采用到生产槽位。

## 1. 它如何对应NDU信息状态

设未归一化风险信息为ρ=(u0,u1)/D，D>0且u0,u1为非负整数。若奖励状态0为1、状态1为0，η=ln2，则终值partition为(u0+2u1)/(2D)；交换奖励状态则为(2u0+u1)/(2D)。
程序以两个checked add和一个select计算该分子，保留精确u64返回或overflow abort。共同分母D在外部持有；不能偷偷改用u0+u1归一化而丢掉风险质量。零分子本身是合法整数结果，但不据此定义有限CE。

DYADIC_INTEGER_PROOF_ZH.md给出固定有限horizon、dyadic kernel、整数reward/terminal下的共同分母与中间增长界。满足其指数上界的完整计算可安全落入u64；一般实数参数或本轮partition训练的非dyadic分母不自动满足该条件。
本实现没有risk-filter迭代、argmin、encoder、共享神经参数梯度或decoder。其价值是把一项已推导的终值运算接到HIA真实机器码与明确证明域。

## 2. 来源与实际字节

| 原件 | bytes | SHA256 |
| --- | ---: | --- |
| 原Core输入 | 1329 | 3bda058c97028a12fcb96b8a4509593afcef1a5b5c82a9d34ada0530efd13d88 |
| 本地推得canonical Core | 778 | 1f9fff89a22bdd58f12824ce700cb470ecfb6a3edc5985f1fadc76d394b3a50c |
| direct object | 1088 | 90b29258faa31adb6fc5974a7991fda75fefe18b3bda4df713bbffdc78e6b676 |
| final shared ELF | 13728 | bea724b4d5256613a21468899694364336f5f100602de7700588a2d77d36375e |
| measurements | 80619 | 4ab8f2001f68eb86e23cd071350d402bb16bb83d698950f488f5e78602e16040 |
| independent native evidence | 18221 | e7d9630283f5b780e7cb9216575f8d7491218b689a3d0d10f075977525f79f29 |
| full cost ledger | 349629 | 82185221c60f14c93ee201d1a26cbae1d355275b1448b36e9532b89fe085a55a |

当前catalog为61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8，context为ctx-b419dabf8247499e9a2ed20ffb486001。
direct build记录296机器文本字节、128B frame，链接器GNU ld 2.42；actual artifact仅导出risk_terminal_numerator，abort由声明的运行环境解析。
源、目标、lowering、backend、compiler、validation profile及实际实现摘要保留在context/build/evidence中。本轮不据此宣称编译器自举、跨目标或全部HIA神经算子完成。

## 3. 正确性证据

每臂16正常返回、6溢出，共22项；正常值包含完整18446744073709551615和18446744073709551614，没有经binary64读取。
两个native正常组完整16/16，两个VM组完整22/22。12个独立native trap进程均returncode−6且termination_confirmed=true。
VM在第一add或第二add分别报告overflow；native的−6只说明abort，不从退出码推精确SSA位置。
正式evaluation的planned_workload_complete、report_complete、termination_confirmed均true。

独立SafeCore机器检查针对实际留存object与最终ELF，五个义务的实际次序为sat、unsat、unsat、unsat、unsat，五份原SMT文本完整保留。
模型覆盖54条解码指令、3条Core终态、5条machine终态、68个symbolic steps；Z3版本4.15.4。
这依赖明确的SysV caller、有效stack、loader、abort解析、独立模型和solver条件。模型内的return/abort、内存界与保存状态不能扩张成任意FFI caller、并发/信号、全部硬件ISA或side-channel证明。
encoding_check的同实现重发射比较与独立SafeCore语义检查分开记账。当前直出profile仍没有F32/F64/tensor/GPU能力。

## 4. 成本与收益

baseline和candidate就是同一artifact，目标artifact_bytes均13728，improvement_ratio=0、outcome=unchanged、adopted=false。
正常FFI记录合计40704ns与39436ns，是同一artifact的顺序单次观测，不能解释为优化加速。

完整成本账有1575项：4项明确归当前context，合3616651802ns；1571项未归属，合130222770387ns，不能全部分摊给当前任务。
evaluation through report为15822925531ns，其中native child为15009998586ns，后者不重复相加。
前段与evaluation相加19439577333ns，只覆盖所声明两段；外部模型tokens、模型时间、discovery费用仍null，full_search_cost_complete=false、net_optimization_benefit_proved=false。
账本原件完整不等于完整搜索总成本已知，后续原件收取和外部研究成本也未被补为0。

## 5. 读取历史与独立接收

原canonical管理read job1a2890a0eee-774e-5363仍unknown；normal cancel返回cancel_unknown、termination未确认。
从自有原JSON按sorted keys/compact UTF8/无末尾换行推得778B，其hash精确匹配服务canonical摘要，建立内容身份；没有据此声称原read已成功或结束。

独立接收先核22项与18份原件，后补核二进制、SMT、成本和canonical关系。两个只读reader各保留第一次schema/类型比较失败及修正后结果；没有重跑原HIA/SMT/VM/native实验。
原u64数据和纳秒十进制字符串保持原字，追加核对使用Python整数。初审的未读边界由后续ADDENDUM明确补充，初审历史文件没有覆盖。

## 6. 交付与仍开放事项

完整源码、输入、回执、字节原件、SMT、成本账、初审/补审及其原失败记录随目录和原件ZIP交付。SOURCE_MANIFEST.json逐件给bytes/SHA256/Git对象身份。
本门完成有限整数终值运算的实际编译和资格验证。完整NDU滤波/控制器、真实多模态生成、浮点误差传导、神经训练及性能收益仍须各自实证；生产与全局最优未由此门关闭。
