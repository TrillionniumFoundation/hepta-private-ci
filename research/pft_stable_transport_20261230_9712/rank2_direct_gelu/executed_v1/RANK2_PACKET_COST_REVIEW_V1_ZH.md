# Rank2 packet 接收端成本：独立复核与实际公开记录分析

审阅与分析：/root/greedy_and_frontier。
判定：**PASS_REFERENCE_PACKET_SCOPE_AND_PAIRED_COST_ACCOUNTING**。

完整factor packet为37,122字节，dense packet为2,359,492字节，实际节省2,322,370字节，即dense包的98.426695%。本机32对热态vector decode中，rank2相对dense的配对wall差中位数为+21.809191毫秒。较小数据包与较高接收计算成本应分别记录。

本次独立阅读公开源码与记录，未读取NPZ、私有packet或exact witness，未重建candidate、未执行decoder。新增分析程序先通过12项合成控制，再对给定两份公开JSON做一次只读分析；其成本单独记录。

## 1. 完整应用层包

| 内容 | rank2 | dense |
|---|---:|---:|
| 原始data sections | 33,696 B | 2,356,192 B |
| magic及header长度前缀 | 12 B | 12 B |
| canonical JSON header（由总长度减去已定段长推得） | 3,414 B | 3,288 B |
| 完整packet | **37,122 B** | **2,359,492 B** |

比较包含row IDs、完整replacement head、全部header和数据段。dense包长度是rank2包的63.560476倍；rank2占dense的1.573304762%。分母没有替换成仅factor数组长度。两种header相差126字节，实际节省与只算payload的节省不同。网络协议封装、外部可信摘要分发、连接建立和真实链路行为没有被测量。

## 2. 32对接收时间

每对含两种vector decoder各一次；偶数对rank2先执行，奇数对dense先执行。下表单位为毫秒。

| 量 | 最小值 | 中位数 | 最大值 |
|---|---:|---:|---:|
| rank2 wall | 17.303568 | 49.917554 | 316.346729 |
| dense wall | 9.226359 | 24.132842 | 746.936240 |
| 配对wall差：rank2-dense | -611.114631 | **21.809191** | 275.185654 |
| rank2 CPU | 14.892589 | 23.684643 | 184.829213 |
| dense CPU | 7.948950 | 12.500255 | 246.565616 |
| 配对CPU差：rank2-dense | -200.328385 | **9.384898** | 124.813935 |

两个方法的wall中位数相减为25.784711毫秒，CPU中位数相减为11.184388毫秒，分别不同于配对差的中位数。脚本同时保留两种统计量，通信模型使用配对wall差中位数；完整32项差保存在JSON。配对差跨零且范围较大，这里仅报告样本描述统计，没有推断总体置信区间、持续吞吐率或另一台机器的性能。

## 3. 理论串行通信临界带宽

设两者使用同一个已驻留parent，其他成本相同，传输与decode严格串行。令
\[
 \Delta B=B_{\rm dense}-B_{\rm rank2},\quad
 \Delta t=t_{\rm rank2}-t_{\rm dense}.
\]
在带宽b字节/秒下，
\[
 T_{\rm rank2}-T_{\rm dense}=\Delta t-\Delta B/b.
\]
取配对wall差中位数 \(\Delta t=0.021809191000102146\) 秒、\(\Delta B=2322370\) 字节：
\[
 b_*=\Delta B/\Delta t
 =106485838.9286023\ {\rm B/s}
 \approx106.486\ {\rm MB/s}
 \approx0.851887\ {\rm Gbit/s}.
\]
点模型中 \(0<b<b_*\) 时rank2传输节省超过额外decode时间，等号时相等，更高带宽时额外decode占优。MB和Gbit按十进制单位表示。这是代入样本中位数的理论临界点，没有测量网络临界速率。链路、并行流水、排队、拥塞、连接开销和parent冷启动会改变模型。

脚本仅在节省字节>0且额外decode时间>0时输出正阈值。额外时间为0或负数、无字节节省、以及包更大但decode更快的反向权衡都有显式分支；不把负值翻成正阈值，也不在除零时输出infinity。反向权衡保留不等式，不冒用额外decode阈值字段。

## 4. 计数与成本口径

初次vector rank2、vector dense及scalar rank2验证共3次；两种vector方法各两次warmup共4次；32对测量共64次；合计**71次decoder调用**。成功ledger为rank2_vector 35、dense_vector 35、rank2_scalar 1，attempted与completed一致。36次rank2 decode加constructor的一次materialization，共**37次rank2重建**；两个encoder均不重建。measurements与chronological records是同批测量的两种索引，不能相加成第二次执行。

decode timer包含环境/格式检查、整包与段摘要、parent绑定、字段复制、materialization和最终十字段验证。共同parent文件加载、发送端encode、factor构造、网络与部署不在其中。预先计算expected final、初始外层比较和初始digest准备也在decoder timer之外；decoder内部仍每次核对全部final字段。

完整trial child为wall **16.351098835秒**，user CPU **6.538505秒**，system CPU **1.082864秒**，合计CPU **7.621369秒**，peak RSS **97,364 KiB**。这包含加载、构造、两个encoder、全部71次decode、scalar验证、warmup、六组F64 reference和序列化。它是整项实验成本，不是部署一次所选packet的延迟；嵌套timer不能再加到总量上。

原SVD、scalar和analytic构造属于历史复用成本；未重新执行不表示完整训练的历史工作免费。总I/O字节和独立encode耗时也没有单独实测值。本次JSON分析另耗wall **0.423947125秒**、CPU **0.364623秒**、peak RSS **14,208 KiB**，独立记录，不加入模型/receiver成本。合成控制成本另列。

## 5. 生产边界独立复核

packet检查固定schema、最多768维、恰好十字段、外部预期整包SHA、parent身份、canonical header和精确段长度。非法shape/dtype/endian、重复键、非有限值及非选中字段变化会拒绝。数值顺序固定为两个F64乘法、相加、parent相加，最后一次F32舍入；向量和独立标量路径在原执行中核对相同的全部final字段。

rank2 encoder绑定调用者声明的final fields，在encode中不重建；每次decoder核对factor实际结果。故encode=0重建成立，同时encode成功不表示重建已通过。存储F32更新本身不必保持数学rank2。

该实现返回parent副本上的十字段字典。HIA/MCP生产API、native实际apply、并发合并、所有权/冲突规则、原子提交和多机一致性仍待独立实现。摘要与parent条件提供完整性和版本绑定；身份认证、签名、共识不是本参考codec的功能。

压缩和本机接收核验没有建立多机训练效率、通信收益总体保证、heldout泛化或完整净NDU改善。新candidate的F64诊断不等于严格stored-real/native admission；其独立严格审计由另一任务处理。

## 6. 分析程序与验证

summarize_rank2.py只接受指定两份公开JSON文件名，并绑定输入字节SHA。它拒绝失败/不完整构造、operator失败、freeze不一致、十字段门缺失、错误71项ledger、错配/重复测量、非交替顺序、无效计数、非有限/负时间及错误packet长度范围。输出独占创建；不导入packet、NumPy、模型或候选代码。

12项合成控制覆盖完整包比例、配对统计、配对中位数与中位数差、带宽公式/单位、零/负/反向分支、失败与缺失、非法时间、顺序/类型、重复测量、避免双计、仅公开JSON入口、CLI合成标签和独占输出。全部通过；fixture明确标识synthetic，不计为actual实验。当前实际公开记录分析已运行一次，输出RANK2_COST_SUMMARY_V1.json。

~~~bash
python -B summarize_rank2.py \
  --results /path/to/RANK2_DIRECT_PUBLIC_RESULTS.json \
  --receipt /path/to/RANK2_OPERATOR_RECEIPT.json \
  --out /path/to/new_summary.json
~~~

公开结果SHA256：4480ca23a44e2f497aa57097d225f38b3c78ce66e3883e868e8802ede6a7dae1。
operator SHA256：99cac96b4cf71f01a429199d22b98103d4f9a34e6b3be7037c73b4d4fd5875d1。
分析source SHA256：e24345d01c4ba4954258804c8480a41ca0802dd4687d40e693001bb15adf4af5。
trial freeze SHA256：aa51c2bedd749207e7a966842b0db600cdf4b53dd568f7857ee5b91567f4ce6d。
完整读取范围、21项独立检查及来源SHA见RANK2_PACKET_COST_INDEPENDENT_REVIEW_V1.json。
