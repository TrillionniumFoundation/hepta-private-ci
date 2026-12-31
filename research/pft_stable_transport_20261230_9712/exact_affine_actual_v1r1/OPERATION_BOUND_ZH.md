# 固定 128×44、k=3 调用的静态预算

这是对冻结 Python 文本的计数与数学推导，没有运行 core、合成 suite 或实际数据。符号 d=128、m=44、k=3、物理块 b=4；dual=None，stored_f32 存在。原 caps 与源 SHA 不变。

## 1. 原 core 的 Work 上界

一次 Work 调用指 affine_contract.Work.start 经 finish 的 add/sub/mul/div/eq/le 或输入转换。它不是单个 CPU 指令，也不包含任意精度整数内部 gcd/乘法、hash、I/O 或 Python 容器成本。失败时 attempted/returned/validated 可能不同，均保留原 trace。

| 阶段 | 公式或组成 | 成功路径保守上界 |
|---|---|---:|
| input | dm+kd+km+kd 个 input_scalar，加 kd 个 stored_fraction | 6916 |
| gram_and_rhs | [m(m+1)/2](2d+b) + 4kmd + 2km | 325248 |
| combined_exact_solve | 见下文 | 389356 |
| lift_and_full_constraints | 4kdm+2kd+4kmd+4km | 136464 |
| exact_objective_and_dual | 见下文 | 17450 |
| provided_stored_bits | 2kmd+2km+kd+(2kd+k)+1+2 | 35214 |
| 合计 | 上述保守分项和 | **910648** |

输入 scalar 总数 5632+384+132+384=6532；core 内重解码 Y 384，故 input 为6916。

Gram 上三角共有990项。每个物理块长度32，项内32次mul、32次add，再把块小计加到共同Gram一次；4块得到990×4×65=257400。q/r 两个 response 共67584，两个减法共264，得到325248。每块形成完整的44×44约束Gram；没有把 constraint shard 当成可忽略交叉项的分片。

### 1.1 唯一增广消元

rhs_count=6，width=2m+6=94。一次 RREF 同时处理 q、r 和原 identity 变换，最多44个pivot。

- pivot 查找保守计 m²=1936 个 eq。不能只写满秩时的三角数；跳过零列也会搜索。
- pivot行归一化≤m×width=4136个div。
- 非pivot行 factor==0 检查≤m(m−1)=1892个eq。
- 行更新≤2m(m−1)width=355696个mul/sub。
- 小计363660。
- 余零行与6个rhs检查保守加 m²+6m=2200。
- 返回前验证全部6个原G方程：6m(2m+1)=23496。
- 成功路径上界389356。分项的极端情形不必同时发生，因此它是保守上界。

若发现不一致，左零向量的原G与rhs校验至多
2m²+m+2m+1=4005次，随后抛出 UNREACHABLE_EXACT_CONSTRAINTS。故不一致路径消元阶段≤363660+2200+4005=369865，全程在该早停点≤6916+325248+369865=702029。它不会再执行 lift/目标/存储阶段。

### 1.2 目标与共同对偶阶段

对3×128矩阵，squared 含771次Work；对3×32物理块为195次。

顺序分项：
772（optimum sq/div）；
1156（repaired−P、sq/div）；
771（correction sq）；
267（r与修正系数pairing）；
1（修正范数等式）；
1（gap）；
1155（distance差分和sq）；
3（2gap等式及非负）；
11616（G乘共同dual）；
534（线性/二次dual pairing）；
2（lower）；
1（lower≤optimum）；
1（dual gap）；
384（stationarity）；
780（4个物理块sq）；
4（块和）；
2（2dual gap恒等式）。
共17450。dual=None复用已有 optimal_update，不产生第二次lift。

最后存储阶段算原Y的全部132个残差，所有 eq 都检查，即使某个已非零也不短路；仅在全零时多2次 feasible-gap 操作，已计入35214。

## 2. adapter 的单独账本

首次数值解释：
teacher1536 + protect4096 + P384 + Y384 = 6400个F32字；
3个I64 row id；
36个固定F64 dyadic。

B 的每个132元素都执行128次mul和128次add，随后仅36个target元素各加一次D；故 mul16896、add16932，共33828。保护元素不多加一个零。另有6400+36次 Fraction 标量构造和相应有限性/位数检查。adapter自己的二元工作 cap60000，只限制这次准备，不替代或放宽 core 的1500000。

adapter 先 canonical-hash K/P/B/Y 的6532个精确标量，core随后按未改契约再hash一次。两次分别记录bytes；不能把前一次免费或省略后一次。

完整 capsule 42008 B的base64 decode/fullSHA、前五段25624 B的SHA和51个row-payloadSHA都是字节工作，不叫NPZ重解码。第六段在完整字节身份内，但新增数值字数为0。前44列的call id、role、index、hidden row hash和token列表作metadata绑定，不做tokenizer或模型调用。

## 3. 输入位数与中间位数的区别

任意有限 F32 可写成 I·2^−149，|I|<2^277。P和K的每项乘积在共同分母2^298下，整数分子绝对值<2^554；128项之和<2^561。固定D的hex指数范围p∈[−4,3]，|D|<16，它的分母至多2^56，故把它加入该共同分母后，B分子绝对值<2^562。所有 K/P/Y/B 的约分后 numerator/denominator 位数均小于2048输入cap。

这只说明原始输入与本次B准备的位数够用。消元中的 Fraction 返回值仍逐次受32768 cap检查；本稿没有把最终行列式界偷换为所有中间加减乘除的逐步界，也没有证明真实样本必然不会触发 RESULT_BIT_CAP。内部 bigint 暂态、gcd和分配由CPU/AS预算再界定。

在2048位输入cap下，每个canonical scalar至多512个numerator hex字符、一个负号、一个slash、512个denominator hex字符和一个LF，总计≤1027B。6532×1027+1024<8388608，所以固定shape在该输入cap下不会仅因canonical输入hash长度触发8MiB cap。这里1024是所有固定header的宽松余量。

## 4. 时间、存储和物理成本

910648<1500000证明显式Work计数的结构预算留有余量，不证明CPU450s、AS512MiB、13MiB witness或正常600s可完成。整数位数影响单次Work的真实费用；所有预算耗尽都作为实际负结果保留，不扩cap或自动再试。

完整输出含约四千余个Fraction；单凭32768bit cap不能证明JSON≤13MiB。因此writer逐chunk限额、create-only写 .partial，完成后才改名；超限保留partial，summary必须failed。核心已返回但完整witness未落盘，也不能说“完整交付成功”。

原cleanup helper仍为SHA68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2。只有返回handle且wait4得到该pid终态，才能称child CPU/RSS已知。无handle已尝试的路径覆盖helper的“process=None”默认值，保留UNKNOWN与可能partial工作。源guard禁止child另起进程；本次是单process串行4block，正常平台外围的启动/调度/收取成本另列，不能由这些计数推出去中心化速度。
