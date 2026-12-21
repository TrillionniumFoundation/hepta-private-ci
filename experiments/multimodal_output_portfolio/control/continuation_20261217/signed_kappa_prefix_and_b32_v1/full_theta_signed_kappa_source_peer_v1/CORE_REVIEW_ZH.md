本文件保留先完成的核心审查阶段；driver 与合同的随后完整核对见同包 DRIVER_AND_CONTRACT_REVIEW_ZH.md。以下“仍须核 driver”是该阶段的边界，已由后者补齐。

# signed κ核心源码：独立全文静态审查

已完整读773行core（66f755、de4c5b、f4aeff）与481行CORE_DELTA.patch。源码41733B，SHA256bc65c67f68368a440798675d5e8281269acdb09bf27e6e71429379d497960a03，Gitddfb0cf722002fa83daed9919f73ea9103d30760；delta27671B，SHA2565f4662ddb72840473cb8192143ef420e341de9b3905c168fbe0ab7dba698728d，Git1f49d88d4326f8e6be319239394151fb6a1d1d67。

当前core未见阻断性数学/实现错误。driver及具体INPUT/预算需另审；core的“actual endpoints evaluated”字段只是后续driver应履行的声明，不是执行证据。metadata0b9809正常exit0，724checks：固定旧kernel542e83a7…经13hunks、272新增65删除，逐字重建新完整source。无Torch/import/AST/solver/项目/H/ref执行。

## 文本范围与投影

实际原baseline.layout.json全文0987d9，1234B，SHA256d7ff3867518113ab94144a158ef32ce6be66f216003dc2011bdda343b1a63b77，Git2428791daf0d3904d0e749dba4fefbfe6bd93e1f，绑定677d checkpoint。

| block | word区间 | byte offset | bytes |
|---|---|---:|---:|
| adapter_w | [0,12288) | 0 | 49152 |
| adapter_b | [12288,12304) | 49152 | 64 |
| head0_w | [14387,277555) | 57548 | 1052672 |
| head0_b | [277555,294003) | 1110220 | 65792 |

与PROTECTED_RANGES一致，共291920保护word、535203自由word。layout其余身份由driver完整输入接收；core不替代整个schema。

build_coefficients先mask完整g再求norm/σ；compose_direction同样先mask。stream矩阵保留原g作左因子，右basis在matmul前按相同范围mask，形成GᵀB。右侧临时值先除σ再mask，但free坐标相同，protected坐标不进入收缩；|g|<2^128、σ≥2^-149保证临时值<2^277，不因这一顺序溢出F64。

202块、末3827word重算全部2304项，48完整stream hash/stat闭合后返回。零投影列使用σ=1、basis=0，不除以0。实际checkpoint逐字复制四块仍由driver完成。

## h×F32的exact norm前提

θ0由F32精确提升F64。|θ|≤3时h=1；3<|θ|<4时F32间距2^-22，所以正h是2^-22的整数倍，最小正h=2^-22；|θ|=4时h=0。native非零g绝对值至少2^-149、严格小于2^128，mask仅增加零。

因此非零h*g指数E∈[-171,127]。h最多23位、g最多24位有效二进制数，乘积最多47位，在F64的53位内精确，且远大于F64最小normal。指数位[852,1150]一致。

53位mantissa的18/18/17分拆产生五个<2^37的平方系数；每桶至多P<2^20词，所以桶和<2^57。v=M·2^(E−52)给v²·2^446=M²·2^(2(E+171))，与bucket/18r移位吻合；总Q<2^20·2^256·2^446=2^722。正负零排除不改实数平方和。

292个指数[-149,142]与previous检查实现最小σ≥||Pg||∞且127²·2^(2e+446)≥2^20Q，即basis L2≤127/1024。八例13word功能fixture保留，本peer未运行。

## signed、零槽与预条件

upper_float给最小F64上包围，保存exact d、dbar及误差，无max(d,0)。极小负d若保守包围到负零，误差字段仍披露，不等于exact d变0。

冗余条件是dbar≤−||A_i||∞。A=0,dbar>0不会误删。所有96原行保存；只替换solver槽，exact_model_check回到完整原行。γ规则固定max(t0bar,max|A|)，2401项精确缩放遇失位即失败；不声称τ0远离0。

非零normalized质量行含τ系数1，其余系数≤1；所有非零行norm²∈[1,97]。预条件扫描1,2,4,8,16，18915平方、975比较、19110缩放逐项核验；之后norm²∈(1/4,1]，denom==0不会误吞一个极小非零行。195位置全部保留，16×16×195=49920访问。

正行缩放的exact primal对应与冗余替换的有限轨迹变化分开陈述，没有事先宣称收敛加速。

## cleanup、两个上界与weak dual

cleanup先把96parts非负化，按exact总和归一并向下F64转换，独立检查表示值的非负总和≤1。c_j=fl(u⁺_j−u⁻_j)虽然可能舍入，但对非负F64 a,b，|fl(a−b)|≤max(a,b)≤a+b；因此exact Σ|c|≤1，源码仍直接重验，不以纸面不等式代替数据门。canonical parts max(c,0)、max(−c,0)构成该L1球点的实数见证；不要求旧保存parts差值恰等于舍入后的c。

exact_model_check使用新A完整回算96×48=4608项，分别形成：
t_req=max(0,max(d−Ac))与exact t0；
tbar_req=max(0,max(dbar−Ac))与represented t0bar。
两个candidate-cap bool独立保存，不是一个笼统model_pass。t_req/gamma及tbar_req/gamma保存exact rational，未制造F64 τ端点。

最后195个projection dual全部保存；前96个quality dual先除row divisor，正确回到γ-normalized行。zero replacement必须仍有zero dual。w经exact max(1,Σλ)归一后w≥0、Σw≤1；这足以由t≥0证明weak lower bound，无需Σw恰等1。

Aᵀw再4608乘积、wᵀd96乘积，共9312。返回的elastic optimum interval只绑定exact-d、represented-A模型：exact cap通过用cleaned c的t_req作upper，否则用zero-c anchor t0；represented-dbar只有其独立cap状态，不与这个区间混称。因为zero anchor总可行、weak lower合法，lower≤upper的need不是偷偷要求两个candidate-cap都通过。

两个cap false不短路compose_direction，core确实可继续给方向。是否三候选都评价、是否允许actual κ可行而proxy失败的候选进入θF，仍须在driver/INPUT明确落实。

## 后继接线核对

新propose_direction多了完整layout参数；driver调用须匹配。四块应原字复制，其余词按原F64→box→F32过程；独立receiver也要把保护词的copy分支与其他词的RNE关系分开，尤其原−0不能用add-zero替代。

完整实际96κ、nonreg诊断、text、law/domain、结构与所有NDU profile保留。finite filter与thetaF选择不能依赖proxy-pass来改判科学事实；没有共同feasible seed不启动目标臂。本core peer没有运行或批准driver、科学实验、完整receiver或原资源合同。
