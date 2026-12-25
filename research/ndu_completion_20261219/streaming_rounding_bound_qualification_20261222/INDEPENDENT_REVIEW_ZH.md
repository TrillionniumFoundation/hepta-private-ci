# 固定 160-bit streaming 聚合独立静态审阅

## 结论与版本

完整读取 streaming_bounds.py（73行）、finite_cases.py（169行）、qualify.py（162行）及 THEORY_ZH.md、PROTOCOL_ZH.md、SOURCE_BINDINGS.json。未发现需要阻止本次固定六例资格的确定数学或实现错误。该结论仅是静态阅读和 AST/字节身份核验；没有导入候选、构造 Fraction 案例、读取四个保存输入内容、运行原/新聚合、模型、NPZ 或任何资格。

绑定候选 manifest SHA256：2443d4196ae0d8d6fe9f4c806200af416cc17ceaf35a20a3dfb5c298efa774ba。逐源身份及实际读取/AST工具信息见 INPUT_IDENTITIES.json 和 ACTUAL_READS.private.json。

## 数学逐项复核

令 D=2^160，x_i=(728/5)d_i，y_i=q_left,i+q_right,i。非负 Fraction 的 numerator/denominator 保证 upward 中 (D*n+m-1)//m 精确等于 ceil(D*n/m)；没有先转 F64。两个 q 端点先求和后取整，最终分母为 N*D，未误除以 2N。

每行有 0≤ceil(Dx_i)/D−x_i<1/D，完整 N 行取均值仍严格小于 1/D。因此 E_bar≥E、Q_bar≥Q，且 T−2/D<T_under≤T。T_under>0 蕴含原 T>0；原 T≥2/D 则严格 T_under>0。0<T<2/D 可以被新门保守拒绝。S4 的反例保存这种判定差，未调精度恢复阳性。

同一固定完整 row 集上的两个整数和满足交换、结合，固定 chunk 合并等于整段；merge 核 key 完整并集、互斥和 2*count。协议已正确限定只消费本轮 aggregate 的可信摘要，不能据此声称它能验证任意伪造外部摘要。

N=512 时聚合分母在约分前是 2^169。分子界 N*ceil(D*M) 保持为条件界，没有把任意上界输入裁到 1，也没有把大整数 bit_length 当作误差数值巨大。LB 最终相减只引入该单个 LB 分母。

## 六例与独立参照

- S1：x=(0,1/2,1)、q=(0,1/4,1)，整数和 3D/2 与 5D/4；E=1/2、Q=5/12、T=1/12，余量为零。8 项与实现逐项对应。
- S2：D mod 3=1，D mod 7=2，两个余量分别 2/(3D)、5/(7D)，总 29/(21D)；原 T=11/21。10 项闭式值和取整方向正确。
- S3：512 行及边界 (0,1,128,256,511,512) 形成五个非空 chunk。整段/合并比较，加上 511 行、重复 key、缺 q 端点、重叠 chunk、缺 chunk 的拒绝，共12项。该内部一致性检查未冒称第三个独立概率模型。
- S4：原 T=1/(3D)>0，新 T_under=−1/(3D)<0，差 2/(3D)；6 项明确保存保守拒绝。
- S5：五个负值/非 Fraction 接口例加零分母、未知 row 域、空 row 域，共8项；没有通过类型转换吞掉负值或错误输入。
- S6：15 项含完整512有序身份、原 LB/保存精确 fixture、原/新误差比较、两个 dyadic 分母、单向接受蕴含和分子界。reference 直接以 Fraction 聚合，不调用 candidate aggregate/upward；最大项的 ceiling_oracle 使用独立 divmod 路径。两算法各一次的限定指真实保存行阶段，前五例的有限参照另有工作。

手工检查总量 8+10+12+6+8+15=59，六个 case record；没有以本次静态审阅声称 6/59 已实际通过。

## 保存输入、成本和退出边界

入口逐项比较原 proposal 输入 id、input_index 和 journal 的 start+row，要求恰0..511、complete=true、每条两端 q。固定四文件 bytes/SHA 前后相同，fixture 还绑定原 source_job 及 journal/proposal 身份；未通过有效交集修补缺行，也未运行 model/CE。

S6 在同一不可变解析后 tuple 上先原 Fraction 聚合、后 streaming 聚合，各测一次 wall/CPU。独立比较和记录成本仍在 S6 总阶段及总进程时间内；原/新子窗口是局部聚合测量，顺序未随机化，不能据此证明端到端训练/推理加速。输出前总时间不覆盖最终全部文件写出，最终真实 H 退出/双 EOF 仍须另收。

保存使用 hex 分子/分母并检查2,097,152 bit，避免重犯十进制4300字符问题；每输出 JSON32MiB、每读取文件8MiB是固定上限，超界应真实失败。输入解析、case 检查异常会保留 traceback 和当前 case 记录；mkdir、最初入口以及最终 save/print 的 I/O 错误可能只有外部实际退出及部分文件。协议已明说，不应把内层 passed 字段代替真实 H0。

固定来源门在候选 import 前核 source inventory、freeze、PLAN 字面及四输入。运行时只绑定真实 Python binary 和 fractions.py 两件，不代表完整 stdlib/OS 来源闭包。publication 参数只检查40位格式；实际发布/readback必须由 root 外部消费回执补齐。H直接拥有无子进程的入口，120s/512MiB是实际外部预算；不能虚构 Popen/ECHILD。

## 未覆盖事项

这份审阅不重算 S6 数据，不验证上游 TV/q 推导，不评价旧提案是否应接受，不替代原八门，不扩展2/D界到一般递归乘法图。实际源码先发布和唯一执行的顺序、H终态与所有保存记录仍由后继真实运行决定。
