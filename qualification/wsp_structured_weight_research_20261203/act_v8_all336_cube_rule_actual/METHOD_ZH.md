# 原336 ACT cube证书到冻结v8规则的上侧界桥

本协议只复用已经完整计算和独立核验的原42行RAW证据；不计算新W1点积、不运行NN/GELU/softmax、不训练、不编辑参数，不产生新的候选。原336项由4个(B,epsilon)组合、42行、original/current两个stored-matrix中心组成。本次不改变任何球、支持、rank、输入行或激活假设。

## 1. 先分清已证明的事实与本轮新增内容

原Python证书和独立Rust资格完整保留了隐藏盒及读出margin下界。它们证明的是命名数值表达式、激活误差条件及有限输出域中的raw action0不变性。当前完整candidate已经另行核实：目标版本v8，ACT输出规则为固定温度T=2688.9150390625及概率阈值5/6。raw argmax不等于这一研究接口。

原报告只有 center_box_margin_lower。它是盒的线性最小值，不是某个固定中心点的margin。因此不得对这个lower直接加误差就称为upper。本轮从已封全盒的另一端重建真正的线性最大值，并与原对称误差外包组合。原下界也独立重建并逐项相等校验，以发现符号、中心或行序混用。

新的结论仍仅是固定T下的理想v8研究规则桥。PyTorch float64减法/除温度/softmax/exp并未在本轮执行或完整验证；实际opaque后端合规、真实交易、一般NDU收益保持false。只有全部前件成立的数学族才获得条件性结论。

## 2. 固定原family与数值条件

原始前768个pooled字、W1/b1及最后k/255字0x3ce0e0e1保持固定。只把中间三维置信特征外包为完整[0,B]^3，B固定同时报告1和2；epsilon_G固定同时报告0和1，要求整个准入预激活域中的激活输出相对实数GELU误差不超过它。一次42点GELU检查不是全域epsilon证明。

W2/b2是绑定的原F16字，适配器A[1,64]、B[2,1]是有限F32字。只能修改P64的rank1读出，且保存原factorized DAG。第一仿射层允许原单项式的局部加法树和原位置FMA收缩；禁止FTZ、TF32、BF16替代、饱和、任意重新因式分解或引入新相消项。输入及两个最终读出必须有限。

分别保留两个原始stored-F32-matrix球：
- original：C0=0，D0=W，精确准入半径||W||_F/200；
- current：C0为当前原F32字的精确BA，D0=RN32(W+RN32(BA))，精确准入半径||D0||_F/200。

原证书使用向上有理范数界构造R_*，由stored-word矩阵球推出||C-C0||_F<=R_*。本轮只复核其原始字节和已资格依赖，不重新求R_*或放宽半径。stored-word球不是旧resident F64 norm_report筛选器的等价证明。original和current也不是同一个球心。

## 3. 真正的上下侧界

记每一中心的精确读出行差

v_j=(W_0j+C0_0j)-(W_1j+C0_1j)，b_delta=b0-b1。

从原生全响应取完整盒L_ij<=h_ij<=U_ij。对这个独立坐标外包，定义

Mminus_i=b_delta+sum_j v_j*(L_ij if v_j>=0 else U_ij),
Mplus_i =b_delta+sum_j v_j*(U_ij if v_j>=0 else L_ij)。

二者分别是线性盒上的最小与最大值。真实隐藏坐标之间的相关性已被外包，不能把它们称为原三维神经cube上的精确极值。

旧证书给出对称矩阵影响Q_i=(99/70)R_*H_i，以及每一输出的对称F32读出误差E_i0,E_i1。本轮逐项复核
- H_i^2>=sum_{j<64} max(|L_ij|,|U_ij|)^2；
- T_ir=|b_r|+sum_j |W_rj| max(|L_ij|,|U_ij|)；
- E_ir=gamma644*(T_ir+(||C0||_upper+R_*)H_i)+additive644；
- Q_i与旧存储值完全相等；
- Mminus_i-Q_i-E_i0-E_i1与旧remaining_margin_lower完全相等。

因此所有符合原family的实际有限F32头输出之精确实数差m满足

m_lower=Mminus_i-Q_i-E_i0-E_i1 <= m <=
m_upper=Mplus_i+Q_i+E_i0+E_i1。

这里的读出误差包络取自原rank1/factorized有限表达式证明；它不能推广为任意rank、多分支相消或任何opaqueBLAS的机器级证明。

## 4. 精确整数实现与固定计算量

原Rust隐藏端点采用共同分母D_native=(2^24-1546)*2^126及规范整数trace。新程序先核固定D_native，再精确左移47位lift到预先固定D_H=(2^24-1546)*2^173，不产生舍入。

F16读出字以2^-24整数解码，F32因子以2^-149整数解码。精确BA位于2^-298格点；W2行差也精确lift到D_V=2^298。因此所有上下侧线性和用整数累加，最后仅以D_H*D_V构造Fraction。不存在数值近似求逆或浮点候选。

全部336项固定计：
- 514个读出字及66个因子字；
- 128次精确参考BA乘积、128次C平方项；
- 256个已有参数RNE32trace字的有限性/身份绑定，0次新的参数RNE32计算；
- 86,016个隐藏端点整数lift；
- 172,032次上下侧盒线性项整数乘积；
- 86,016次基座绝对项乘积，10,752次隐藏范数平方项；
- 672个旧lower/remaining等式、672个读出误差等式、336个矩阵误差等式；
- 1,008个固定理想v8谓词。

这些是实在的新代数工作，全部计入预算；“0NN”不表示零计算。

## 5. v8规则桥与失败结果

冻结profile及完整candidate/adapter身份必须逐字匹配。温度T不得由新结果重新拟合。每个原case仅检查：

1. 2*m_upper < 3*T；
2. m_lower > -10*T；
3. m_upper < 10*T。

因为log5>3/2（e<8/3+5/96=87/32<11/4，且(11/4)^3<25），第一式保证理想sigmoid(m/T)<5/6。另两式保证整个区间严格处于理想源码OOD范围内。因此在相同admission/frozen-profile和理想温度/softmax语义下，研究建议为ESCALATE。

这只是充分条件；若任一谓词不成立，报告FIXED_BOUND_INCONCLUSIVE，不据此声称存在可行ACT翻转。若原有限性/隐藏域条件不可证，报告DOMAIN_NOT_CERTIFIED。全部336行和八个family均保留，不能按结果换行、缩球、改epsilon、换B、调温度、追加训练或挑subset。

这里把未来假设编辑的数值映射与固定原profile组合，未签发新的candidate identity或批准部署。若未来改变温度、profile、rank、支持、W1、pooled或输入行，本证书不能沿用。

## 6. 精确依赖链与实际ISA边界

新程序核完整旧Ruststdout字节和其内部payload摘要，绑定原qualified执行收据、request摘要、原source-binding、proof、验证器、原Python完整结果/源/协议。原42features排序SHA及捕获X772完整SHA必须一致。原Python和Rust的center/scalar/全部336读出量逐项一致，再用原head/currentA/B字独立重建新的读出双端点。

原W1重建与全激活盒推导在先前资格中完成，本轮不重做，也不把引用旧证据说成新增原生执行。头slice来源与完整模型绑定仍沿原资格回执，不声称重新读取了完整321M checkpoint。

| 层次 | 本轮结论 |
| --- | --- |
| 绑定原字、所有旧盒、两个中心及新上下侧有理数 | 可做完整固定审计 |
| 原RNE32表达式、rank1、有限输出、声明epsilon条件下 | 有条件的整个编辑族界 |
| 原qualified Torch2.11单点capture | 旧点值身份；不构成整个cube ISA证明 |
| 本轮前序显式NumPy42点GELU门 | 仅这些点；不构成全域epsilon证明 |
| 实际resident Torch2.13/ROCm或任意opaque库 | 未证明全域合规 |
| 旧F64 norm_report与stored-matrix exact ball | 未证明等价 |
| 实际float64温度除法、减法、softmax/exp | 本轮不重放、不声称误差合规 |
| 实际交易/NDU收益或全321M参数空间 | 不在证书范围 |

## 7. 预算、储存和成本封口

唯一一次新单进程审计总预算3CPU秒、15wall秒，计算guard2.5CPU/14wall；4CPU soft/5CPU hard与20wall紧急报警只是失败控制，不扩成功预算。仅标准库，无子进程、NumPy、Torch、网络或provider调用。

输入和代码在执行前冻结并持久。输出必须解析到协议指定的独立数据卷，st_dev与冻结值一致，启动前至少2GiB可用；1MiB实际分配/fsync/读回reserve保留到大输出与ZIP完成后才释放。所有setup、输入/源码/输出哈希、代数、归档和reserve操作计入总成本。只排除最后小成本收据序列化/写入/读回/打印与解释器退出。

目录创建/容量/预留失败在受捕获区；仅本次成功创建的目录可写失败收据，旧目录不修改。收据磁盘写失败则stdout保留全观察并退出失败。任何不完整/超预算结果不能升级为成功；保留所有已有前缀，不自动重跑。此基础设施不宣称能抵御任意并发写者、掉电或硬CPU终止。

完整私有包保存原输入依赖和全部336新行界；安全发布保留全部八个family/失败/条件范围及成本。前序cube的构造、失败、原生资格和传输成本另列，不把旧计算称作本次免费或重复计入本次执行。
