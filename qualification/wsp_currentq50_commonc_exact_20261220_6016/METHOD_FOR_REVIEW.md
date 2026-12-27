# 冻结50状态的双提交终值共同减c：精确区间诊断 v2

## 明确修正研究合同

common-c theorem 的参考分数族为 q'_4=q_4-c、q'_5=q_5-c，q'_0,q'_1,q'_2,q'_3均保持原保存值。STOP与三个Continuation Q动作都不变。

先前v1准备稿错误地只给三个Q通道加c、保持STOP不变，涉及STOP的比较与所要求对象不等价。root在科学执行前静审发现此差异。v1源码/协议保留并标记SUPERSEDED_BEFORE_ANY_SCIENCE；v1模型/数学诊断执行均为0。v2只研究上述正确参考族，仍保留全任务唯一一次50状态诊断预算，不增加第二arm。

## 固定输入与比较定理

只读取此前唯一finite50得到的全部50行实际Q6保存字、原mask、既有请求label、原状态身份及读回协议/结果。集合和顺序沿用原50项，不按冲突选择子集。这是已曝光数据诊断，不是OOS评估。

令t_a=1当且仅当a属于{4,5}。对每个原合法目标w和合法竞争a，保存binary64字精确转Fraction后，gap=q_w-q_a、k=t_a-t_w。新的分数差为gap+k*c。

first-legal-argmax按较小动作索引打破平局，故a<w要求gap+k*c>0，a>w要求gap+k*c>=0。

- k=1：c>=-gap；a<w时下界为开端点。
- k=-1：c<=gap；a<w时上界为开端点。
- k=0：比较独立于c，直接精确核gap>0或gap>=0。这包括任意两个非terminal动作（含STOP与Q），以及两个terminal之间的比较。

每行L取所有下界最大值，U取所有上界最小值；缺失侧以明确的无穷侧标记表示。若达到同一最紧端点的任一约束严格，则该端点开放。独立比较全部通过且L<U，或L=U且两端闭，才得到非空参考集合；单侧无界同理。

全50行再次收集所有下界、上界与独立比较，报告全局最紧L/U的全部来源、开端点和所有独立失败。代码不将2117或2263硬编码为结论来源，也不选择candidate c。

## 资格边界

上述条件是该精确参考分数族的必要且充分条件。若为空，只能排除该族满足这50个既有请求动作的能力。

这不是实际F32权重或偏置修改的可执行性证书；BP4原双terminal的共享sigmoid结构不自动实现任意共同平移。参数储存/实际舍入、R4、完整Actor重新计算H、全2288状态、NDU均未验证。因此actual_parameter_edit_or_FP_infeasibility_admitted恒false，无新checkpoint/质量结论。

## 资源与唯一执行

7份完整原输入共279035字节，原输出manifest、协议、50身份和每个Q6原字完整核验。全部合法目标比较最多250条。标准库/Fraction计算，不导入或调用模型、H、sigmoid、DP、rank、LP或HIA common_reference。

唯一create-only外层仅启动一个科学child，child在worker启动前设CPUsoft/hard5/6秒、AS256MiB、FSIZE4MiB、NOFILE64、CORE0、affinity[0]、nice15。父进程从Popen前计wall15秒，超时终止唯一进程组并最多2秒回收；worker内部4CPU/12wall。父CPU单列，未实测承诺耗时。

输入/源/协议前后核验。每行所有比较、行区间、全局最紧来源/独立失败和计数全保存。失败不重跑，不增预算。准备仅AST/文件SHA；v2仍科学执行0，等待root全读准入。
