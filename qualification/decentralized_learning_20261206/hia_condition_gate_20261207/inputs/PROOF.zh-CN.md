# HIA 75-bit condition gate：精确整数推导与结论边界

本文件只证明条件数证书中的一个算术门可由现有 u64 标量表达。矩阵来源、正定性、数值残差、真实训练价值和 PoUW 支付资格是独立契约。原生程序是否通过实际验证，以完整运行回执为准，不能由本推导或源码哈希推定。

## 1. 与受控 ridge builder 的接口

令 Q=2^24，Lambda=lambda_q24，整数 Gram 矩阵
G48 = Lambda Q I + sum X X^T。
必须由已审查的 builder 产生：1<=p<=65，0<Lambda<=8Q，最多256行，|X_i|<=8Q；矩阵不能由任意输入注入。此前 QR 证书的 fixed prior、representation 和 source binding 契约继续有效。

M=max_i sum_j |G48_ij|。精确门是

    p M <= 1,000,000 Lambda Q.

受控来源给 G=G48/Q² >= (Lambda/Q)I，因此
||G^-1||_infinity <= p/(Lambda/Q)。
结合 ||G||_infinity=M/Q²，门通过蕴含 kappa_infinity(G)<=1,000,000。这一粗界保留 root 冻结 protocol；本文件没有把更紧界偷偷替换进去。

整数静态上界：

- 每个 |G48_ij| <= 256(8Q)^2 + 8Q² = 2^62+2^51 = 4,613,937,818,241,073,152。
- M <= 65(2^62+2^51) = 299,905,958,185,669,754,880。
- pM <= 19,493,887,282,068,534,067,200，需要75 bits。
- Lambda*1,000,000 <= 134,217,728,000,000 < 2^47。
- H48、W、浮点残差不属于此标量接口。

输入是四个 u64：(p,m_hi,m_lo,Lambda)，约定 M=m_hi*2^64+m_lo。
输出 bool。非法 profile 返回 false。接口不引入 i128/f64/外部调用，不修改语言 validator。

## 2. 通用双字乘法的全域整数证明

程序先比较 1<=p<=65、1<=Lambda<=134217728 和
(Mhi,Mlo)<=(16,4758053006316929024)；失败直接返回 false。
只有通过 guard 的路径才执行 checked 乘加及移位。

记 B=2^32，Mlo=l0+B*l1，0<=l0,l1<B。设

    t0=p*l0
    a0=t0 mod B
    c0=floor(t0/B)
    t1=p*l1+c0
    a1=t1 mod B
    c1=floor(t1/B)
    Ahi=p*Mhi+c1
    Alo=a1*B+a0.

代入可得 Ahi*B²+Alo=pM；这不是抽样结论。所有乘加都可安全用 u64：

    t0 <=65(B-1)<2^39
    c0<=64
    t1<=65(B-1)+64=279172874239<2^39
    c1<=64
    Ahi<=65*16+64=1104<2^64.

a1<B，故 a1<<32 不会丢弃高位；Alo<2^64。
HIA checked 左移只检查合法 shift count 而移出位会丢弃，因而这个掩码前提必须显式保留；本程序的实际数值正好不丢位。

再令 s=Lambda*1,000,000，s<2^47：

    Rhi=floor(s/2^40)
    Rlo=(s mod 2^40)*2^24.

Rhi*2^64+Rlo=s*2^24=1,000,000 Lambda Q。
s mod2^40<2^40，故该24位左移同样精确；所有 shift count 是24、32或40，均<64。

由标准非负整数二进制表示的唯一性，
(Ahi<Rhi) or (Ahi=Rhi and Alo<=Rlo)
恰好等价于 pM<=1,000,000 Lambda Q。
因此源码中的 guard、checked 运算、掩码和双字比较在上述 profile 全域上实现该门，且数学上不会发生动态溢出/shift trap。独立 oracle 的有限案例只核对实现与推导的连接，不把它们称为全域证明。

通用源码共有47个 op、3个 block；v1与v8原始输入只改 schema 标签。实际 HIA 准入/原生运行分别以确切候选和回执为准，不能用另一个版本的结果代替。

## 3. 可进入已有独立机器码验证范围的固定 profile

当前 discovered HIA supplied-ELF unsigned scalar profile 没有 int.mul/int.shl/int.shr，尽管普通 direct backend 支持这些指令。因此另外冻结一个明确收窄的程序：

    p in {4,15,65}, Lambda=Q/8=2097152.

令 R=1,000,000*2097152*Q。每个门等价于 M<=floor(R/p)，阈值为：

| p | floor(R/p) |
|---:|---:|
| 4 | 8796093022208000000 |
| 15 | 2345624805922133333 |
| 65 | 541298032135876923 |

三个阈值都小于2^64，所以条件可等价写作 Mhi=0 且 Mlo<=对应阈值，再合并 p、Lambda 的精确匹配。
此程序23个 op、1个 block、4个 u64 参数、1个 bool 返回，只有 const/compare/bool，无乘法、移位、分配、借用、外部调用或 trap。
这在文档所列独立验证 op/尺寸范围内，但**范围兼容不是验证成功**。只有 actual retained object/final ELF 的完整 lowering_refinement 回执能说明 checker 实际结论。

固定 profile 拒绝其它 p 或 Lambda。通用程序与固定程序不能互相冒充相同输入域的资格化。

## 4. 缺少来源绑定时的精确反例

令 p=4、Lambda=Q/8、G48=diag(0,L,L,L)，L=Lambda Q。
M=L，所以算术门4L<=1,000,000L通过，固定程序返回 true；但 G48 奇异，条件数不是有限数。
该矩阵不是受控 builder 的输出。它证明标量门本身无法建立矩阵正定性，更不能从一段被准入/被验证的 HIA 程序推断有用训练或 PoUW。

COUNTEREXAMPLE.json 包含精确整数矩阵与门输入。这里不是 native 编译反例，而是证书组合缺少前提的反例。

## 5. 独立 oracle 与真实运行的区分

oracle_bigint.py 使用 Python 无界整数参考式和独立小型 Core 子集解释器，读取冻结文件，不调用生产 HIA verifier。它检查：

- v1、v8通用源码各443个冻结边界/非法profile案例；
- 固定程序90个冻结案例；
- 2730个额外确定性边界案例，覆盖所有p=1..65和Lambda={1,Q/8,8Q}；
- 中间值u64范围、双字重构等式、冻结 expected 值；
- 两个通用源码除schema外完全一致。

实际 Mac run：job 1a24e372000-e37d-15b20，/usr/bin/python3，exit0，stderr0。
结果文件 oracle_bigint_result.json 的 SHA256：
32f5351918a8f587b61c32de9772a248d4a73ef57acc83f152c2f6d98dd732f1。
原码 SHA256：
9c7ef7e8d96456422ba98b774816189df6cf0ca0cc05e8bdb0f802849b601006。

这不是生产 HIA 解释、实际机器执行、SMT证明或编译器证明。相应回执另存。通过 threshold gate 也没有增强此前浮点 residual 所能推出的精度；Q24相同仍需逐实例 bin certificate 或明确标为观测的比较。

## 6. 需保留的信任与未证事项

- 构造来源和Lambda/representation/prior契约必须绑定同一实例。
- HIA core_admission只说明实际checker准入该Core。
- encoding_check是同一实现重新生成的字节核对，不是独立语义证明。
- frozen workload通过只对这些输入提供观测证据。
- 独立 supplied-ELF证明即使proved，也仍依赖列出的Core/x86/ELF模型、solver、caller、loader、栈与硬件假设；不能删除unproved_obligations。
- 只有原request_key下已确认终态能结算；unknown不能换key重跑后假装旧结果成功。
- 本轮没有模型forward、任务质量实验、网络训练或PoUW付款。
