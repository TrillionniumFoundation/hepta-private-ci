# 保存值误差分解：三个小核
状态：SOURCE ONLY；没有导入、AST、有限例或科学运行。父端结果尚未读入，所有实际结果绑定留待闭合后提供。

## 1. 固定对象
仅消费 endpoint runtime v2/frozen_v1：SOURCE_FREEZE.json 为 21551 B，SHA256 f9baab2837d3ae193e2c28f5116bc35c54bf7f056c1f2d736114a4843c6776ed。
保留原 512 个 ID、三 seed、96 参数顺序、eta=5、epsilon=1/512、r=1/16、八个固定 t 和首过五门；这些小核不构造候选或改变选择。
固定污染集合是 (511/512) uniform_512 + (1/512) simplex_512。不是一个任意 TV 球。
父端闭合后的真实 H 状态、全 RESULT/MANIFEST、输入字节身份及逐行 join 由后继薄入口准入；本包不声称已完成这些接口。

## 2. 来源与未识别项
物理 TRACE 的 CE 字段始终为 null；只有独立 CE_TRACE 的相同行、相同 ID 与两份相同 payload pin 才提供已评 CE/moment。
SUMMARY 的 accepted_for_retained_training_domain 是三门，最终接受必须取 DECISION 的原五门。
p 取原实际存储位移的 root_reference_prediction；p/4 仍精确。slot 未保存原 g，故本消费范围不计算 g·e。
给出的 log 余项只隔离最终 -log 变换；不把剩余项命名为 Hessian 曲率、量化误差或 AD 误差。
零新模型、AD、LP、浮点概率重建、exp/log、NPZ 解码。旧输出与 failed H 不改写。

## 3. 根矩与 log 余项
M0/M1、已保存根增益 G、条件 CE 平均增益 C 使用原 160-bit 区间。
必须实际保存的 M0、M1 下端为正。Y 包围 M1/M0−1。
DeltaJ−p=(-Y/5−p)+(Y−log(1+Y))/5。
K 的外包为 G+Y/5 与非负半轴交集；若 a=max(|Ylo|,|Yhi|)<1，再与 [0,a²/(10(1−a))] 相交。
交集为空是证据不一致，不记为成功。相关区间只造成外包变宽，未假设端点独立。
输出实际增益减 p、Armijo 的 G−p/4、风险惩罚变化 C−G；新 log 调用为零。

## 4. 全顶点与完整 hard 向量
hard 符号为 −Deltaquality、Deltapixel、DeltaMAC；每组必须是完整 512 行。
support=[511 sum(h)+512 max(h)]/262144，恰零允许非增。
同一顶点权重的矩比上下界逐一计算，取各自最大值得 rL、rU。
rU<1 足以严格根改善；rL>=1 足以否定严格改善；其余保留未决。
零新 log 的数值界为 (1−rU)/5 <= 最坏根增益 <= (1/rL−1)/5。
未计算 CE 时 root=null，不把缺失当 0；任何已知 hard 失败仍可说明四条件合取为 false。
这只是新诊断，原五门与原首过顺序保持。

## 5. paired MAC
从每端完整 141 节点获取 q+ counts。p0/pt/actor0/actor1 counts 与上游 input_hex 要两端相同，actor 掩码不变。
对每个 I 前缀，w=c_p0*c_actor0,I/Q²、q=countT/Q、pi=weightT/sum(weights)，Q=2^52。
逐端核 |q−pi|<=3/(2Q)，且完整 MAC 差须等于 3200 sum w (q1−q0)。
保留每前缀原整数源；3200 w (pi1−pi0) 先精确成比，再一次投影到 160-bit 外向网格，之后仅累加整数端点。
不跨 512 行累加异分母 Fraction。每行再均值也必须用整数网格端点，而非重建任意分母和。
paired 量化残差的绝对界为 9600 sum(w)/Q；代码保留投影前后区间及解析界的交集。
该窄界不覆盖 float/batch 差、参考延拓误差、梯度误差或非线性余项。

## 6. 算术与有限范围
返回 Fraction 和显式检查整数的位帽均为 16384。输入 p 上限8192位，cheap dyadic 上限1312位，moment整数4096位，节点权重1088位。
MAC 单前缀两总权重相乘至多2176位，加 upstream dyadic104位与常数后仍低于4096；160-bit 投影与有限整数求和不导致任意分母增长。
根比至多约4116位，p 与该比相加的返回值小于12350位；最终 log 余项界的约分后分母至多两个同一比值分母的乘积。
8,000,000 Fraction-returning operations、32,000,000 integer operations、64,000,000 input/returned integer checks 是全局有限帽。
每个操作在计算前计 attempted，成功且过位帽才计 returned；越界长度和首错保留，不伪记已返回。
比较、序列遍历、解析、Fraction 内部 gcd/临时整数、hash/codec 的 CPU/RAM 另计，不声称全部等于这些标量计数。
此三个小核尚不是可执行实验；后续实际入口须冻结完整调用界、文件读/解压/写/时间帽与少量手算资格，Root 才能唯一派发。
