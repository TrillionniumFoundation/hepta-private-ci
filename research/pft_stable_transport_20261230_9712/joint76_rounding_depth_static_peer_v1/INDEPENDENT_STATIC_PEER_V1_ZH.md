# Joint76 固定 h=8 与深度预算：独立静态审阅 V1

## 结论与冻结身份

全文审阅未引用 tree cf9c7521d46a8efbc4e70d631f926ee41228304f 的四件原文后，未发现数学、来源接线或预算 must-fix。53 项 SHA/JSON 字段/形状/计数/文字长度元数据核对全部通过；不属于新增科学资格。本审阅没有编译或调用 factory/checker，没有解析科学 BigInt、计算深度或界、解码数组、重做 dot/RNE/solver、模型或云任务。

仓库 TrillionniumFoundation/hepta-private-ci，目录 joint76_rounding_depth_v1。

| 文件 | Git blob | 字节 | SHA-256 |
|---|---|---:|---|
| joint76_rounding_depth.js | 1c9eacff87b789cb8df0b5bf805c6db8957d7b20 | 20087 | e9b9ca8c7b9b18a565320e31ec291b99d7bb01d02feb1470ed6330aa18c07291 |
| THEORY_V1_ZH.md | 5641579cdc189f41476e06e57150de50dcd54df7 | 6960 | d411bfb4fca0175dcea5301980dee0d76941c3f688eca83ea5525aad78c101c4 |
| PROTOCOL_V1_ZH.md | adcb8bba5bf3c54b8e605adc894e651aa7c11abc | 2470 | 5414c05061e4e865417cce2ea8c6b33ac367305b2244f7bd43a075117e117ddb |
| SOURCE_REVIEW_MANIFEST_V1.json | b197d911e839f67959eaf555e9f714e04f0a79ae | 3653 | fdd897b3771636b77f44f5247da9d03cf8e5a5092a24eaf7d6c877546689118d |

主源291行（含末尾空行），只有factory定义。API createJoint76RoundingDepthV8().check({bound_json,diagnostics_json},emptyTrace)。两个原输入为基本界62901B/SHA0396517802b6366f467c01267745cde6ace7e22a6ad8268b6a3f8011dd9e27ad与diagnostics51695B/SHAe1acaaf4e9193d930f92e12e420e7fdd3242e1501168e1b609c7f1f3da8b0269。只复用已保留原JSON，没有重新取得数组。

## 1. 深度界及h128绑定

U=2^24、T=2^298、e=2^172、R=|原残差整数|、S=SP+SC。两个点积分别要求原乘积到输出最多h次舍入、各至多255个加性误差节点，并沿用原全精度nearest、underflow/DAZ/FTZ/FMA、无额外算术合同。则

    B_h=[(U-h)R+hS+510Ue]/[(U-h)T]，1≤h≤128。

510是两个点积的节点总数，收紧路径深度不改变它。比较对象是已存logit的实数差，不是另一次native减法。

源136–170行单位一致；U-128=128×131071，所以新h128分子和分母均是原界128倍。全部228项检查分子、共同分母另检查一次；没有新signed dot。固定h8来自128个单独舍入乘积加七层平衡加和，只定义理论树，不证明Torch/BLAS/HIA/GPU kernel如此。更小h的数值预算也不自动给出可实现的128项结构。

## 2. 正深度商、负数与最大性

仅保护列D=0有R≤S。源171–172行先跳过teacher12列再核S≥R；36个teacher项只输出增量界，不套保护预算。

B_h≤1/5000乘正数(U-h)T，精确等价hC≤A，其中C=5000(S-R)+T>0、A=U[T-5000R-2550000e]。正整数1..128的最大允许值由floor(A/C)截顶128，商<1时用0。A<0、A=0、0≤A<C、相等边界和cap128均覆盖；0不是h0保证。

BigInt /与%对负数趋零。源181–193行若余数负，同时q减1、r加C，再核A=qC+r及0≤r<C，所以得到数学floor；负数整除不多减1。Number(q)仅在1..127调用，精确。

源194–208行核正h_max可行，0时C>A；若h_max<128，核后继(h_max+1)C>A。h8直接阈值、8C≤A、h_max≥8三路一致。192项共同预算取min，并再次核全过iff共同min≥8。没有深度扫描或改变1/5000门。

## 3. 防溢出与条件边界

单点积E_h=[hSs+255Ue]/[(U-h)T]的导数U(Ss+255e)/[(U-h)^2T]>0；故原Ss/T+E_128<2^127充分门覆盖更小深度。源读取完整456布尔并核汇总；noDAZ绑定旧非零subnormal数及trace。此处继承结果，不新解码或native验证。

旧not_established、0/192、118757动作及正常终态是输入门，输出保持原样且legacy_result_rewritten=false。h8全过最多为conditional_depth8_protection_sufficient；actual kernel/native/body/hidden/outside/teacher margin/argmax/EOS仍false。旧teacher分母131071T，新分母(U-8)T，源码未冒充旧格式或调用teacher。

源65–108行绑定candidate1536B/3b02be7c…、AFFINE86463B/1493473a…、行[0,2502,4797]、3×76/3×128、2^-298与old32/teacher12/exposed32顺序。实际JSON字段均匹配，旧456防溢出位true、noDAZ=true/非零subnormal0。五矩阵及残差都是3×76。完整pin限定固定原件，不是通用敌对JSON验证器。

只核科学整数文字：SP/SC各228个、每个76hex；旧N为76–77；R绝对文字67–70，均canonical且与manifest相同。未转BigInt。

## 4. 工作、位宽与留存

手计常量12，全228项每项10，保护192项每项14；负余数修正额外2，后继额外1。因此基数4980，实际4980+2×negative_adjustments+successor_checks≤5556<10000。/与%各计一次；192个Euclid阶段不冒充192次底层除法。输入4×228=912整数；分子绑定228/分母1；保护/商/最大点/三路门各192。SHA/JSON/比较/字符串/分配/BigInt内部不在主要动作数内。

输入cap561/561/563/581bit，结果2048bit。固定公式N_h<2^588、|A|<2^600、C<2^576、阈值中间量<2^601足够；一般cap内乘法临时可到4096bit，结果cap不是机器指令bitcap。

输出保留228分子、分母、192布尔/预算、A/C/q/r见证和trace。完整UTF8序列化≤131072B硬门，不能删见证伪成功。普通异常/输出超限保留phase/error并returned/validated归0后抛出；进程级中断/资源耗尽不承诺完整回执。可信串行普通object合同不是沙箱；CPU/RSSnull，Date.now仅外层墙钟观察。

## 5. 审阅决定

无须改冻结源或新增/重跑旧suite。Root独立拥有唯一实际准入。本审阅未代执行，后续actual须另存完整原结果/trace/身份/费用；not_established或失败不能调门重试。64保护点均曝光，不能据此称新留出、全球知识保持或native真值通过。本报告仅未引用Git payload，无commit/ref更新。
