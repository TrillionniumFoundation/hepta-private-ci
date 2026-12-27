# 两层联合外包：实际结果与解释边界

使用4条已经用于训练的快照、每条7个类别，没有标签。第一轮固定source ACT；第二轮允许ACT回到parent，把ACT最小范数消耗放松为0。两轮均已真实完成缓存dot与112个解析GELU值计算，没有encoder、LayerNorm、Torch实际模型、训练、优化、网络或checkpoint编辑。不能把这些解析头部运算称为“没有任何前向运算”。

| 预算族 | scorer.1边际半径 | scorer.3边际半径 | 联合共享D1界正slack样本/类对 |
| --- | ---: | ---: | ---: |
| source ACT固定 | 0.0489818223065 | 0.00208218787784 | 4/4，84/84 |
| ACT可回parent | 0.0490011606301 | 0.00208218787784 | 4/4，84/84 |

两族的朴素联合三角界都只有3/4、82/84。共享D1的紧界保留输出变化与隐藏变化的交叉项，不是优化器找到的候选。最小winner slack分别为0.00967755542144、0.00967752640083。计算时间分别约0.014394、0.012580秒，仅代表小缓存解析开销。

所有数量都是binary64正slack诊断，不是经过outward rounding的严格实例证书或FP32不变计数。“4/4”只比较保存的source winner，没有标签，不能写成4个错误已证明不可修复。output-only对照使用此处的parent参考，不是935行source-H实验的重跑。

## 中心、秩和数值语义

本地没有实际Torch parent scorer.1四行的merged词，数值参考是base+Bparent*Aparent的实数代数表达。标准RN-even、有限、无overflow、渐进下溢条件下，使用两项matmul/add的parent中心误差padding 8.52389839554e-8；padding、范数、平方根、erf和margin求值均无定向舍入。输出parent行则已与实际capture SHA逐字节匹配。

前4个hidden按解析GELU重新计算，与cached parent_hidden最大差1.86966481763e-6。这个观测差没有当作统一误差界；其余764维只是固定缓存常量。因此这是已明确限定的merged-operator实数surrogate数值诊断，不是物理FP32网络认证。

“包括A/B改变”只指其merged32有效矩阵的实数投影。rank(BA)≤2针对未舍入的实数乘积；逐元素F32舍入可能增秩。本分析已完全放松rank，没有依赖舍入后的矩阵仍为rank2。两个边际半径独立使用也放松了跨层global耦合，不能假定两者可以同时花满。预算以父模型完整merged矩阵的精确dyadic平方范数及1/200、1/400有理阈值定义；数值半径与判据没有向外舍入，也不覆盖只依赖F64 trainer在极小边界处接受的更宽集合。

实际RowLoRA执行base(x)+B(Ax)，而norm_report比较base.weight+B@A。有效范数和因子有限性不控制不同factor gauge的unmerged FP32中间值；parent中心padding没有解决这一点。若要涵盖整个factor族，需额外固定或规范gauge，或为实际逐算子运行图建立误差与数值范围约束。本轮没有构造或执行极端因子。

S=0时是两个有效算子的parent单点，不是LoRA参数唯一。ACT放松仅用于raw PRICE预算投影，没有评价ACT输出、路由、未来状态或NDU。

FORMULAE中“it proves no feasible factorization”的准确含义在此澄清为：“it does not establish existence of a feasible factorization or shared edit”。非正slack只表示未排除，不是证明不存在解，更不是已经找到修复。

## 当前mask与输出的耦合尺度

parent输出行前4项的范数为0.00599027075845，完整输出行范数约0.416437575569。前4项占完整输出行平方范数约0.0206916%。这只描述当前4行mask与输出权重的耦合尺度，不是因果重要性排名，也不证明换一个mask就能改善。实际联合界同时使用输入、隐藏表示差、GELU变化与跨层交叉项；不能用权重幅值比例代替这些证据。

当前结果没有为“继续在相同4行mask上反复训练能够改变这4条缓存的分类winner”提供正面证据；它也没有证明整个真实FP32因子族不可能改变winner。该结论仅覆盖定义清楚的实数替代模型的数值外包。不能扩展到935条历史缓存、其他输入、新测试、概率不变、ACT决策不变或NDU不变。

若要升级为严格数值证书，仍需实际parent四行merged词的身份、确定的运行图与factor gauge约束，以及覆盖所有相关计算的向外误差界。若要判断模型质量，还需带标签且设计合适的评估；本轮四条没有标签的旧训练快照不承担这一用途。

## 保全与复核

原4份固定ACT文件和新增3份ACT放松文件保持原样。第二轮在工作区恢复后实际执行成功；不是只写了协议或由第一轮结果口头推断。各轮protocol/code/result的SHA及退出状态列于EXECUTION.json与MANIFEST.json，私有快照和参数没有复制到公共目录。

独立审阅者只读了7份原文件，未执行模型或优化，确认公式、共享扰动、交叉项、ACT放松量词与记录的结果一致；上述数值与物理执行边界同时保留。本说明是解释性增补，没有改写已运行源代码、原始结果、旧冻结协议或全局报告。
