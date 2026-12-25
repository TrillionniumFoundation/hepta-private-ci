# 保存 CE 的固定污染集合：独立精确一致性核对

## 1. 结论与范围

三组固定旧64维候选的保存值在本次独立核对范围内全部一致。
对每组完整512行，全部顶点比值、三个硬约束支持值、最大索引、向外聚合moment及保存CE差区间均由V8 BigInt重新核算。
固定污染比例仍为ε=1/512；三个候选均通过root效用与综合quality的鲁棒条件，均不通过pixel与物理期望MAC的鲁棒条件。
因此三组all_four均为false；这些结果不更改原五门first-feasible实验的历史接受状态。

本次读取九个完整保存文件，共1,555,161字节；每件全文SHA均与原MANIFEST相同。
来源根为 /home/qian-qi/.cache/ndu-staged-accepted-npz-ce-diagnostic-result-282018167c22-v1/result_v1。
原MANIFEST为2066字节，SHA a3efc9ba47fa97f0e6d9bd7c8ddcd878591e821ab7a300f3368b1279238fc1c9。
原执行H为Root已核的1a2a82eb6d0-d253-1c94a；本核对没有创建、重跑或修改该H。

本次新工作只包含保存值的完整读取、字节散列和整数/有理数一致性检查。
新模型、AD、LP、NPZ读取、exp、log和H任务启动均为0。
本报告不重新证明原exp/log实现、不重新计算cheap向量对应的原数组，不重新求条件CE平均值。
这三项明确未覆盖，不由passed字段替代。

## 2. 使用的固定数学对象

令N=512、S=2^160、η=5，u为同一512输入的均匀分布。
上下文集合是Pε={(511/512)u+(1/512)ν:ν属于这512点的概率单纯形}。
它不是任意TV球，不包含未声明的新输入，也不允许两端分别选择不同上下文分布。
原合同commit为ab396d8e09be57bf529614f8ae3ae4ffc690695a。

每行保存正moment区间[L0_i,U0_i]/S与[L1_i,U1_i]/S。
设B=ΣL0_i、C=ΣU1_i，则第j顶点的保守比值恰为
r_j=(511C+512U1_j)/(511B+512L0_j)。
对所有512个j逐项精确验证，取r_U=max_j r_j并核对全部最大索引。
任意μ的比值可写成以正baseline分母加权的顶点比值平均，因此不大于r_U。
由-log(r)≥1-r，统一root增益下界为(1-r_U)/5；本检查不计算log。

硬约束的signed delta按bad方向定义：
quality使用-Δquality，pixel使用+Δpixel，MAC使用+ΔMAC。
每个完整向量d的支持值为
Hε(d)=(511Σd_i+512max_i d_i)/262144。
本检查分别重算sum、maximum、support、全部最大索引及support≤0分类。
support>0给出了声明集合中的一个实际失败顶点，不只是“未能证明”。

## 3. 三组结果

下列小数仅为精确有理数的展示；判定全部使用BigInt。
完整分子/分母及原文件pins在RESULT_V2.json中。

| seed / k | root统一下界 | root最大索引 / 输入ID | quality支持值 | pixel支持值 | MAC支持值 |
|---|---:|---|---:|---:|---:|
| 7103 / 4 | 1.461585795304294e-10 | 15 / 1140 | -2.645935309099848e-9 | 5.395576065170597e-9 | 1.703365403614075e-7 |
| 8207 / 5 | 5.605163403505886e-11 | 231 / 1113 | -9.852367389095168e-10 | 1.369262111937126e-9 | 5.931509277394718e-7 |
| 9301 / 4 | 1.268990576937331e-10 | 231 / 1113 | -2.854685369518808e-9 | 2.438186346202315e-9 | 1.470849878311696e-7 |

三组pixel最大索引均为153，对应输入ID1516；MAC最大索引均为472，对应输入ID164。
该顶点给最大输入权重1023/262144，其他每个输入权重511/262144。
uniform mean的pixel/MAC delta虽都为负，仍不足覆盖这个已预先声明的污染集合。
quality是原综合quality指标，不等于分类正确率或所有输入的Pareto改善。

全部1536对moment区间两端严格分离。
因CE对正moment严格递减，直接从moment顺序得到负效用行396/440/402，正行116/72/110，无重叠。
这两组完整索引与summary的CE_upper_negative、CE_lower_nonpositive逐项相同。
因此该负行核对无需新log，也没有从success布尔推断行级结论。

## 4. 同summary的连接

本次逐件核对seed、k、完整input_ids、逐行index/identifier、N、η和dyadic尺度。
robust引用moment、summary引用moment/robust的bytes/SHA均与完整读取文件相同。
moment与robust引用的prior cheap rows pin一致，但未重新读取该cheap行流。
每个root moment的下端是Σlo向下除512，上端是Σhi向上除512；与summary精确相同。
保存root_net_CE_gain恰等于[candidate.lo-baseline.hi,candidate.hi-baseline.lo]。
summary的root严格分类、robust比值/下界/四门传播及历史范围字段均核对。
本报告没有用这些加减恒等式代替原CE区间计算正确性的证明。

## 5. 两次检查的实际费用与失败保留

v1 checker保留在checker_v1_incomplete.js，原协议保留在PROTOCOL_V1.json。
它在第1,000,001次checked BigInt调用触及预声明1,000,000次cap，未完成。
FAILURE_V1.json保留原异常/栈和已知计数；当时没有输出完整stats，其他计数保持null，不补造。
工具展示wall约0.4秒；这不是精确进程CPU时间。

v2仅对正二次幂分母采用恒等式gcd(|n|,2^k)=min(lowbit(|n|),2^k)，n=0另行处理。
原文件数、输入字节、100000 Fraction返回、1000000 checked BigInt、16384bit和20秒上限全不变。
该改动不更改输入、公式、约分结果、判断、科学门或原执行结果。

v2实际完成：
- checked BigInt：434775；
- Fraction返回：12391；
- Euclid余数迭代：269746；
- 二次幂gcd快捷路径：9292；
- 有理数比较：13775；
- 最大被检查整数：541bit；
- assertions：93811；
- V8内部wall：172ms。

这些计数只对应代码中显式登记的helper，不声称覆盖所有JS解析、类型检查、比较、字节散列或文件传输。
未测独立进程CPU/RSS，不虚构为0。
RESULT_V2.json为实际执行返回的原pretty JSON，18420字节，SHA c71fbb13b1965979a1b9776e793db9d9b531255e41666f637b20554a1ffeac66。

## 6. 代码与复核方式

checker_v1_incomplete.js与checker_v2.js保存实际V8 Function body原文；不是另写的Python重实现。
实际调用为new Function(source)()(trials,protocol)；trials仅含九原件的raw文本和已核pin。
数学整数均从十进制或signed-hex字符串进入BigInt，没有经JS Number转换。
Number仅用于小索引/计数及明确标为display_only的小数展示。
byte_helpers.js保存实际base64解码、ASCII与SHA-256完整文件核对函数。
原件大文件的全部chunk版本/散列及最后EOF在INPUT_READBACK.json；完整文件SHA再次与原MANIFEST比对。
没有重新执行已保存v1或v2程序来创建本交付；这里只写入已存在的源、失败和结果字节。

## 7. 可推广范围

以上是三个固定候选在原512训练输入和固定Pε上的保存值核对。
它不证明新96维候选已通过同一robust门，也不证明全模态、全输入、动态递归NDU或共享策略全局改善。
Root随后若对新96保存moment应用同合同，须使用其真实新原件，不能沿用本组三个robust结果。
修复方向必须覆盖全部有限顶点或具有完整分离闭环的切平面方法，不能只约束这次旧端点的两个最大输入。
