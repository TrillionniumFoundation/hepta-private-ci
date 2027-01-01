# Joint76 teacher margin 与 EOS 迁移：独立静态 peer V1

## 结论

已全文审阅源码树60f9bdca2b96f14e9c00ee76bf5b8ad8e361e0c2的四文件。核心402行、26503B、SHA256 64067ed1207e3daaf0ca614f4137cff61f5fa2ed2a804e6e5e3f0348e67baf2f。未发现数学、索引、原记录接线、整数转换、工作计数或普通失败留存的必修阻断。

本审阅没有编译或调用factory/check；没有把D/q/m/b转换成新数值，没有F32/base64/NPZ解码、dot、RNE、solver、模型或资格执行。额外完成159项固定原文身份、schema、旧forward和前缀元数据核对，全部通过；它们不是新teacher结果或new native运行。

## 1. 共同父锚、edited/outside与margin公式

固定J=(0,2502,4797)。同一前缀和对应运行状态下，旧KL、共同父和新joint76分数分别为z_old、z_parent、z_new。旧q=z_old−z_parent在三个edited坐标上是精确存储实数差，D是冻结目标增量。只有新基本界适用于这个同一个父锚，才能推出

  |z_new,j−z_old,j| ≤ b_j+|D_j−q_j| = c_j。

这里没有把两个不同父native基线抵消。源码 required_external_conditions 第一项和理论的具体反例正确保留这一关键假设；原cached parent的hash并不单独证明它使用了本次条件FP32合同及相同captured hidden。

若outside原生分数保持不变，且y为三个edited token之一，旧完整词表margin为m，那么所有竞争者的误差最多为max(另外两个edited c, outside的0)。由于c非负，代码使用

  L=m−c_target−max(另外两个edited c)

覆盖整个词表。该max没有错误地包含target本身，也没有漏掉outside的0。严格L>0充分保证唯一raw argmax，不依赖tie-break；L≥1才足以证明原unit-margin门。两门的false均是充分条件未确立，不是相反native命题的证明。

同hidden、同未编辑权重并不无条件推出native outside逐位一致；实际计算图、状态、精度和执行条件也需保持。源码明确把该条件保留为外部条件。基本dot result的not_established来源为保护上界未过，并不阻止teacher使用已经保留的36个增量界与自身72个防overflow门；新checker没有用teacher迁移替旧保护0/192背书。

## 2. 四条自由生成链的归纳范围

四条固定目标为2502/4797/0、4797/2502/0、2502/2502/0、4797/4797/0；EOS=0，前两步非EOS，cap=3。bindChains()实际核对：

- 全152条旧catalog的call_id连续顺序。
- teacher65..76与free109..120的stage、label、完成/有限标志和expected_hidden比较标志。
- 对应input_ids、hidden/logits SHA一致；原cache/past_key_values均为空。
- 原AFFINE后12条constraint、capsule teacher行SHA与call_id逐条对应。
- 每个后续prefix恰为起始prompt加已经指定的token；prompt不含EOS。
- teacher与free的完整margin元数据相同；旧三步确实输出目标并停止。

如果新运行从同一prompt和对应完整状态起步，每个实际前缀都满足共同父锚、hidden、FP32、outside、decoder条件，且每步正常完成，则12个严格正L使下一token唯一。归纳得到前两步目标非EOS、第三步EOS，四条完整序列一致。这是对实际前缀的归纳，不是把teacher forcing自动当作自由生成。

资源失败、不同cache语义、额外processor、采样、提前stop或未对齐hidden不能由旧记录排除。源码相关外部验证/new native/gate verification字段始终false。status conditional_four_sequence_transfer_sufficient也不等同于unit-margin全部≥1；这两项分别报告。

## 3. 旧生产源与真实存档字段

除新四件外，全文读取并核对了固定旧生产源kl_metrics.py、kl_native.py、kl_io.py、run_kl_comparison.py。各bytes/SHA与旧RESULTS.source_before完全相同。io副本从已固定native88树取得；Git blob a6b44b0c0716611f48b76a41c03c6736d2d1a208，6976B/9ae8514dd2ccdbc0a9995d9bab302b7a26267689b66df9d0ace1c73955818db2，明确ROWS=(0,2502,4797)、V=50304、D=128。

kl_metrics.logits_metrics先要求完整50304有限F32，再用全词表除target以外的最大分数，以Fraction(float(F32))相减得到精确margin；F32到Python binary64的提升精确。压缩outside+另外edited的最大值只作等值复核，不能代替未读全词表。scalar_retention也先分别转Fraction再相减，q按ROWS顺序保存，没有先做F32 subtraction。

run_kl_comparison的teacher链调用cached_retention，明确目标增量不接受保护阈值门；free链调用原greedy_decode，用raw argmax追加prefix，EOS=0，最多3步。旧full-result status和source前后相同均由原件核对。本文没有重新运行旧baseline、全词表margin或生成链。

实际读取四份原JSON文字总660371B：AFFINE86463、旧RESULTS509760、基本界RESULTS62901、基本界receipt1247。159项metadata核对包括全部固定source pin、顺序敏感JSON比较、24个所选forward、12个teacher前缀、四条chain、旧152catalog及120/120输入position计数。positions只是读取旧记录的长度汇总，不是新处理token数。原保护0/192完整保持。

## 4. 转置、整数单位与canonical转换

基本界矩阵是3×76，teacher列为32..43；D和旧q是12×3。源码按i逐prefix、row逐edited坐标，读取D[i][row]、q[i][row]和bound[row][32+i]，转置与目标ROW索引正确。

共同单位s=2^-298，G=131071·2^298。代码计算

  C_j=N_j+131071|D_units,j−q_units,j|，
  L_num=131071 m_units−C_target−max另外两个C。

L_num>0、L_num≥G对应两道不同门。common denominator与基本界固定原输出一致，不把十进制近似或old KL近似概率作为门。

rationalUnits检查canonical整数十进制、正2的幂分母、约分规则与zero/1规则。若分母为2^k，则左移298−k得到common units；移位前检查位数，不能构造无界中间量。负数用BigInt精确左移，符号不丢失。

f64Units接受原Python float.hex规范：非零mantissa由leading bit加13个hex尾数字组成，精确值为mantissa·2^(e−52)，乘2^298得到shift=e+246。正shift先核bits；负shift需显式整除，不把一般F64误认为属于2^-298网格。规范±0单独处理；NaN/Inf、不合法normal/subnormal编码、过大指数或不在网格者拒绝。这里只静态审算法，未对36个D实例做新数值转换。

boundNumerator只接受非负canonical hex，581bits上限。旧common-unit数最多563bits，D−q、加权误差及margin下界的保守结果小于2^584；1024bit结果cap足够。一般两个同cap因子的临时乘积可到2048bits，不能把结果cap宣称为所有临时内存的上限。

## 5. 工作、失败与输出

独立从循环计得146个主要动作：2个常量；36项各一次D−q、一次绝对差乘131071、一次加N共108；12个margin各一次乘和两次减共36。转换为36 F64 hex、48旧dyadic、36bound hex；比较为24竞争max、12旧unit、12严格positive、12新unit；继承72个teacher overflow bool。hash四次/660371逻辑bytes，JSON四次。

这些计数不含BigInt内部、字符串/符号、hash/UTF8、JSON或全部控制流机器工作。旧152/24记录是metadata扫描，模型和forward计数始终0，不能将其写成新实测forward。

op按attempted/admitted/returned/validated分别留账，512主要动作cap固定；输入字符700000，完整输出65536B。可信普通packet/emptyTrace、固定原文SHA与类型门均在前。没有普通未固定输入的通用JSON安全性声明；SHA固定后才JSON.parse。

正常不足返回not_established，不修改原门。普通异常和输出cap失败进入catch，保留caller-owned trace，returned/validated复位为0后抛出；不会把未完成结果写成成功。进程被杀、资源无法写回或外部恶意getter/Proxy不保证完整回执。V8的CPU/RSS为null，无wait4/OS硬限，未来Date.now仅是观察墙钟。

## 6. 准入意见

本冻结版可以交Root决定一次有限实例，无需新wrapper、旧suite或源修改。此peer不预言12个positive或unit门的实际数值结果。

即使条件positive全部成立，仍不代表新candidate已执行、原科学全部gate已实测、64开发保护获证，或任意未见前缀/总体知识保持。正式native验收仍需独立完成现有明确外部条件及实际输出接线。
