# 固定 checkpoint 的特征消息压缩：冻结协议与数值证明

## 1. 本次精确范围

本切片只处理已经完成前向并保留的八维反射型特征到十类线性读出的消息。不会重新运行 Cell body、读取新官方数据、拟合参数或改变任何一个权重。三份 CSV 的 256、1495、3498 行此前均已曝光，共 5249 行；范围由该完整曝光批次计算。它们不是新的 holdout，本实验也不是模型质量提升验证。

原包为 publication_002。原 network.rs 的 SHA256 为 249e799bd92716d00b1717f381a1773a24f57e8a137894bb54f991a8acbf4d93，明确声明八维 features、十维 logits，并逐类按 feature 0 到 7 的顺序计算：

    score_c = values[156+c] + sum_i features_i * values[76+i*10+c].

data.rs 的 argmax 只在严格大于当前最佳时更新，因此平局选择最早类。initializer.f64le 为 166 个 little-endian binary64，1328 字节，SHA256 a009c7ad20d62c2f179f429fa87ac59add1a40bd5bfb8432aa4a48a2d186e0e9。原模型与 initializer 的全部位模式一致由既有原生对照验证；本次重新核对两个固定文件身份，不重新执行原模型。

这八个量分别为上层四个 Cell 的归一化边界均值与终值。这里压缩的是已冻结的 body→head 数值端口，不把量化状态送回神经算子循环，不声称解决一般有反馈 Circuit 的原生传输。原吸收型模型字节也不会因为相同数值参数而被重贴为反射型兼容模型。

## 2. 信息流与观测边界

source pins 固定三份原 CSV、三份原 sample ID 清单、166 参数 initializer、原模型、network/data/paired-driver 源与旧协议，共十二份文件。科学过程先只投影 sample ID 和 rf0..rf7；标签不解析、不参与任何候选选择。源文件的标签列虽然存在于被哈希的原始字节中，但不给编码器提供标签或原预测接口。

统一目标事先固定为 delta=1/4、1/16、1/64，位数上限统一为16，下限为0。三个方案全部报告，没有根据准确率或观察后的压缩率挑选方案。

所有三条压缩流和原始 binary64 基线流写完、flush/fsync，并形成 ENCODING_SEAL.json 后，才读取 rl0..rl9 与 reflected_prediction 进行独立验证。这是本固定程序的信息流隔离，不是对任意外部程序的权限隔离证明。

## 3. midpoint 编码和逐点误差

对特征 i，从完整固定曝光批次取得 binary64 端点 l_i、h_i，之后把它们视为精确有理数。端点定义的整个闭区间是此数值合同的范围，不宣称来自未曝光样本。

若 l_i<h_i，令 K_i=2^b_i。对于区间内的 x_i：

    j_i = min(K_i-1, floor((x_i-l_i) K_i/(h_i-l_i))),
    q_i = l_i + (j_i+1/2)(h_i-l_i)/K_i.

于是 |q_i-x_i| <= (h_i-l_i)/(2 K_i)，包括最左、最右端点。b_i=0 对应一个 midpoint，不发送该维数值 bit。常数特征 l_i=h_i 取 b_i=0 并精确恢复常数；不把缺失特征当常数零。

任何越界输入均回退到原八个 binary64 的64字节 payload；未知或缺失 mask 被拒绝。实现不裁剪越界值来维持假通过率。

所有 q_i、量化 head 和 margin 用 Fraction 精确计算。接收端没有额外的“把 q 转成 f64”步骤，因此当前误差证明不覆盖未来改成普通浮点 decoder 后新增的舍入。若以后增加这种转换，必须另计解码及读出误差。

## 4. 原 binary64 head 的统一舍入界

先假设 binary64 运算采用 round-to-nearest 和 gradual underflow，且没有 overflow、非标准 flush-to-zero 或不受控重关联。取

    u = 2^-53,
    mu = 2^-1075.

对于范围内单次精确实数运算结果 t，保守绝对界为

    |RN(t)-t| <= u |t| + mu.

正常范围由相对舍入界给出；subnormal 区间使用半个最小 subnormal 间距 mu。这样不会把通常只在无 underflow 时成立的纯相对模型直接外推到零附近。

对每个输出类 c，令 M_i=max(|l_i|,|h_i|)，T_i=|W_ic| M_i。用 Fraction 递推实际 partial sum 的绝对上界 V 和累计绝对误差 E：

    V_0=|bias_c|, E_0=0.
    product_error_i = u T_i + mu
    P_i = T_i + product_error_i
    Z_i = V_(i-1) + P_i
    addition_error_i = u Z_i + mu
    E_i = E_(i-1) + product_error_i + addition_error_i
    V_i = Z_i + addition_error_i.

归纳：P_i 覆盖 rounded product 的幅度；Z_i 覆盖送入加法的精确实数和；更新后的 V_i 覆盖实际 rounded partial sum。每一步新增的两项误差累加到 E_i，故全部区间内输入均满足

    |f64_score_c(x) - exact_score_c(x)| <= E_(8,c).

程序逐步检查 |bias_c|、T_i、Z_i 不超过最大有限 binary64 的四分之一。这是保守的无 overflow 充分条件；未通过时整份资格失败，保留原因，不用无穷大或截断值替代原运算。令 eta=max_c E_(8,c)。

运行前核验 sys.float_info 的二进制格式信息、当前 fegetround，以及最小 subnormal 的保留行为。历史 Rust 环境并不由当前 Python 检查自动证明；另将本次按原顺序的 f64 head replay 与全部保存的原 logits 逐位比较，并检查原 logits 相对于精确原特征 head 的误差确实不超过 eta。任一不符都会使本次资格失败。这些原 logits 只用于事后验证，不影响消息选型。

经典 binary64 格式/舍入背景见 NIST DLMF §3.1(i)：
https://dlmf.nist.gov/3.1
gradual-underflow 的半 ulp 背景见 Oracle Numerical Computation Guide §2.3.4：
https://docs.oracle.com/cd/E37069_01/html/E39019/z4000ac019712.html
Python float_info 只给出自身实现信息，尤其 rounds 是解释器启动时信息，因此另读当前 fegetround：
https://docs.python.org/3.12/library/sys.html#sys.float_info

这里的逐乘、逐加递推为本合同的直接推导，不宣称浮点舍入理论的新优先权。

## 5. 统一位数和严格动作保留门

固定

    a_i = max_c |W_ic| (h_i-l_i)/2.

则量化 head 与原 exact head 的所有 logits 误差至多 sum_i a_i 2^-b_i；加上原 f64 舍入后：

    max_c |exact_score_c(q)-f64_score_c(x)|
      <= sum_i a_i 2^-b_i + eta.

每个 delta 只用 delta-eta 作为量化预算。若16-bit帽仍不可行，所有行都原样回退，保留这个负结果。可行时从零 bit 开始，每步选最大下一步误差下降 a_i 2^-(b_i+1)，并固定以较低维度序号打破平局。同成本且边际下降的有限序列给出该充分误差约束下的最少总 bit 数；它不保证含 fallback、context、CPU 的总成本最优。

发送方只计算近似 q 的十个精确 logits。若近似最大值相对其他所有类的 margin 严格大于 2 delta，则原 f64 winner 相同。证明是每个分数各最多移动 delta，两类差最多移动2delta。等号不够；失败时发送64字节原 feature payload，不查询该行原预测来决定是否压缩。

接收方解包后重复严格门检查；raw fallback 则按原八次乘加顺序计算 f64 head。保存的原 logits 与原预测只在所有消息封存后独立核验，验证实际保留和统一误差界。

## 6. 真实字节格式与费用

每个方案是一份实际二进制流；context 传一次，之后每行一个 frame。

- 流头：8字节 magic、4字节 context 长度、完整 canonical JSON context。
- 行头：标准 little-endian struct <4sBBBBI32sH，共46字节；包括magic、version、mode、split、完整feature mask、sample ID、32字节context SHA256、payload长度。
- compressed payload：按固定维度顺序低位优先拼接整数 bin，长度 ceil(sum bits/8)。高位padding必须为零。
- raw payload：原八个 little-endian binary64，共64字节，包括正负零的位模式。

context 包含真实 profile、特征顺序、数值类型、原166参数与源码身份、三份 CSV 与 ID 清单身份、mask合同。压缩 context 还含固定目标、全部范围、位数、统一舍入界、量化界及边际门。原始基线也使用相同46字节行头和必要身份 context；压缩专有元数据的额外成本不会从统计中删除。

split/sample/context/mask 都无损。这里的样本 ID 仍然只是既有受控 CSV 的身份；哈希绑定不是签名、权限、owner来源或真实用户证明。

每个文件逐字计算：

    wire_bytes = context_bytes
               + 46 * row_count
               + compressed_payload_bytes
               + raw_fallback_payload_bytes.

基线同样实际写入、解包、执行 head；三个方案各自与完整原始基线比较。报告可以为正成本差，即压缩流更大；失败margin并不记成模型错误，而是明确64字节回退。

这是 Python 精确算术参考的序列化机制实验，不包含真实网络协议、TLS、发送调度、HIA执行或native SIMD成本，不能把字节减少报告成测得网络加速。setup、范围扫描、统一界、位数规划、编码、解码head、独立核验和全部CPU/wall都分别记账。

## 7. 控制与一次执行合同

预定十二组控制涵盖零bit、16bit端点、padding/截断、常数范围/越界、raw正负零/非有限拒绝、跨split/sample/context/缺失mask、非法frame模式、已知同成本贪心例、不可行帽、strict margin等号、subnormal及overflow拒绝。

同一次科学调用中先运行控制，再运行固定三方案。禁止自动重试；完整 EVENTS 前缀、异常、stdout/stderr和部分输出保留。输出目录与控制目录必须新建。源与十二份输入前后逐字核验；模型和输入不写入。

资源冻结为 child CPU soft120/hard130秒，wall150秒，单文件4MiB、组输出32MiB。Mac 先前 RLIMIT_AS 被平台拒绝，因此不再把未施加的地址空间限制写成硬内存资格；这里只用固定输入/循环规模并记录实际RSS。owned wrapper 施加CPU/文件限制，监视wall/输出，仅停止和回收自己启动的进程组。

5249行上的 batch exact head 调用上限36743、binary64 head上限26245，联合上限47241；其中基线、编码门、解包后检查和独立原logit验证都计入。十二组小合成控制另列，不属于用户模型 body 前向。body forward、训练、参数写入、新官方数据、native编译与网络消息均为0。

目前仅完成源审、协议、实现与冻结准备，尚未执行这些控制或读取本轮结果。首次科学执行须在根代理独立复核后启动。

## 8. 通过后仍不能升级的结论

即使所有5249行 winner都保留，也只证明这个已曝光批次、固定166参数、原八维消息和这份准确编码合同的机制。它不证明保留未知输入的准确率、培养了新的表示、加速了端到端训练、具备PoUW采用资格，或可把本方法直接用于有反馈的Cell状态。

超出冻结范围必须回退；改权重、表示、profile、区间、动作定义或实现精度都会使当前 context失效并要求重新核验。后续真实端口接线必须复用原来源/owner/版本合同，不能因为这里发送了context哈希就继承生产授权。
