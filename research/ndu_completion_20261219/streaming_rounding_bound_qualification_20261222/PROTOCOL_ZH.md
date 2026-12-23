# 固定160-bit向上聚合：独立六例资格协议

## 范围与不变项

仅执行本目录固定六例；前五例为显式有限有理数，第六例只读V2已完成7103的512行界。0模型、0Torch/NumPy、0NPZ解码、0RNG、0optimizer，不重跑V2/V3的forward、概率律、CE评分或提案。V3原精确算法及全部已完成结果不变。本目录在执行前只做源码/AST审阅；正式SOURCE_FREEZE由root按真实运行时元数据形成并发布。

设D=2^160。每行先形成x=(728/5)d与y=q_left+q_right，再分别取ceil(Dx)、ceil(Dy)；两端q必须先相加，不能用2N平均。成功摘要记录恰2N次指定整数除法。原参照直接以Fraction求完整E/Q/T，不调用candidate aggregate/upward。闭式S1/S2/S4及独立divmod余数参照补充不同计算路径。chunk一致性本身不是第三个独立概率模型。

| 例 | 固定输入/预期 | 命名检查 |
|---|---|---:|
| S1 | N=3，x=(0,1/2,1)、q=(0,1/4,1)、LB=1；E=1/2、Q=5/12、T=1/12；零附加余量。 | 8 |
| S2 | N=1，d=5/2184、q=(1/7,0)、LB=1；x=1/3，余量2/(3D)+5/(7D)=29/(21D)。 | 10 |
| S3 | N=512，循环S1三行与S2一行；chunk边界0,1,128,256,511,512。整段/合并同整数；511行、重复key、缺q端、重叠/缺chunk拒绝。 | 12 |
| S4 | N=1，x=1/3、q=0、LB=1/3+1/(3D)；原T=+1/(3D)，新下界=-1/(3D)，完整保留保守拒绝。 | 6 |
| S5 | 负d、左/右负q、float d/q、零分母、未知或空行域；拒绝而不产生有效改善依据。 | 8 |
| S6 | 固定V2全部512已保存行与LB，原/新聚合各一次；对照既有精确hex fixture、严格2/D界、分母/整数宽度、接受蕴含和实际耗时。 | 15 |

总计6例59项，分组8/10/12/6/8/15。实际输入或输出计数不匹配即失败，不在首错后换数据、扩大计数或改阈值。新门>0只蕴含原转移门>0；其余原八门仍需独立满足，本资格没有重新执行它们。

## 输入、行身份与数值输出

SOURCE_BINDINGS绑定四个普通文件：原INPUT_AUDIT.jsonl、PROPOSAL、PROPOSAL_INPUTS及先前保存对象重建的FAILED_FRACTIONS。源码先后及四输入先后均要求bytes/SHA256相同。原id按PROPOSAL_INPUTS逐项比较，完整输入索引必须恰0..511；“未知行域”不靠有效交集修补。必须完整保留两端q、同一原LB及正分母；无缺行均值、近似合并或F64转换。

merge只消费本轮aggregate产生的可信局部摘要，核disjoint完整key集合与2×count；它不是任意外部可篡改checkpoint的数学验证器。不同合法顺序/预定分块可合并整数；因源码只读固定输入，本轮没有网络或在线状态恢复。

所有原/新E、Q、T和差使用hex numerator/denominator保存，整数上限2,097,152bits；不关闭Python十进制字符限制。单个输出JSON≤32MiB，输入/源码/所选runtime单文件≤8MiB。精确差、符号、保守拒绝和所有检查均留在CASES.json。超界就是失败，不事后扩限；stdout只输出小状态。

S6解析一次后，在同一不可变tuple上按固定顺序“原精确聚合一次→新聚合一次”分别测wall/CPU。fixture解析、验证、比较、记录和所有输入hash另计入整体与分阶段时间；不得把预计算fixture当原算法的零成本。只有局部聚合成本比较，不能据此声称模型训练或推理端到端加速。算法摘要的2N不覆盖故意失败接口的部分工作；全部失败尝试仍进入synthetic阶段真实时间。

## 来源、执行与退出

目标唯一根/home/qian-qi/.cache/ndu-scalar-streaming-bound-282018167c22-v1，source与新create-only run_v1分离。入口qualify.py在candidate import前核完全闭合的source inventory、SOURCE_FREEZE SHA、PLAN字面、四输入及真实Python/stdlib fractions.py选定字节。固定-I -S -B、拒绝-O；sys.executable/sys.version和解析后的普通Python binary/fractions路径均与freeze一致。仅这两个运行时源身份，不称整个stdlib/OS闭包。

publication参数仅记录40hex身份；真实Git发布/完整readback由root在派发前另提供，不能用字符串本身代替。SOURCE_FREEZE_DRAFT与REQUEST_DRAFT仅为未提交草案，null字段不填造。正式freeze与源审完成后由root唯一执行一次，H直接拥有这个无子进程的Python；120s/512MiB/CPU100%/nice10，不伪造Popen.wait或复用旧科学收据。

输出START.json、CASES.json、RESULT.json、MANIFEST.json；真实H退出和完整stdout/stderr须另收。任何源/输入漂移、解析、检查或输出错误都不算通过；unknown只读原身份，不换key重试。mkdir/打开或最终JSON写入可先于或越过内部异常记录，不能保证任意I/O失败都有完整RESULT；实际退出/stderr和可得部分文件承担该边界。
