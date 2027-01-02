# Signed OOF 的紧 Q 比较：固定三份已有原件协议 v1

## 1. 新任务及输入

保守支持版01ca已唯一执行并发布，四反向射线有正的理想实数下界，其PCM16最近舍入交付可能全部为零；旧结果不改。本次只把保守 Q≤1/2 换成此前独立 v3 reader 已保存的精确 Q，重算同四反向射线的预声明有限步和下界。原方向区间、质量目标、β、H、广支持[-4,0]、额外 OOF 均 MSE 门与排名规则全部保留。不重新计算旧零点方向、逐行聚合或任何坐标点积。

唯一输入闭合为：

| 名称 | bytes | Git blob | SHA256 |
|---|---:|---|---|
| original | 96878 | 51c09146cc443220b1a71d0e3d5557a84db30c27 | 9f4130b61baa597bf116cd07c17b19e87fb551a298a933816b9360531d4f7adc |
| readback | 30101 | 727d46ebfd2a5fb88d5fb20bbcc71af164611d9b | 2cc29acd1da433c803f7c6f3389ff89405795b432d54b8fd0320262b26ba9d9b |
| conservative | 46637 | 3db2fa589f4cc10e7152275bf1312a49b3261c0d | 0165f94a005543e9a75166ed14dbebf0bc17f094cdae6b617860c995f850de96 |

readback 是原 reader v3 的实际81检查原件，不是重建摘要。其源码 ab5c7a031fb91547d2cabfa46bbd4915535e2712 明确令 qbar=sum(qq)/128，保存为 speech_weighted_output_square；qq来自已保存64行的精确 Q_i。源同时核 Cauchy、支持和原子身份。该 readback 仍绑定原161767字节逐行原件的 SHA25273e2a3e8260b88b4e0545d5dc2bc99c388e8a02b5fb42ba93f90b97f75e41。本次不读取该私有逐行原件。

三份输入均以实际 bytes/SHA绑定；程序还核原 science freeze、v3 schema/81通过、相同 A、相同射线索引和 ridge 标签，以及保守版采用的原始方向端点。v3独立 reader 的方向端点不替换 original 端点。本次只消费其已保存 A/Q，其中 A 用于核来源一致。

## 2. 固定质量与实际 Q 的数学含义

沿用原凹性稿3738585691d84ec36c4125c10189bed3b888d1da，以及保守支持版协议；本次不是新的通用凹性定理。四个 P_k 仍为同一任务和目标下的已保存 OOF post-tanh 波形，目标及输出有效坐标都在[-1,1]，每行质量 p_i=1/128。image质量1/2、原子支持[-4,0]，在候选族内保持同一未知固定law。

保留
\[
F=EY-\beta(\sqrt{1+\operatorname{Var}Y}-1),\quad
H(U)=a_HU+\lambda\log\cosh U.
\]
β=3602879701896397/2^55，a_H=2296835809958953/2^51，λ=5764607523034235/2^60。a_H依实际F64(1.02) word，不用1+F64(.02)替代。

令 A=Σ_s p_i mean(t_iP_i)，Q=Σ_s p_i mean(P_i²)。本次 Q 是这些已保存输出词及有效mask定义的精确非负有理聚合，不是新测量、不包含image的平方项、也不是64行均值：speech质量只有1/2。因此 Q≤1/2 且 2A²≤Q。每条原方向已经严格负，这要求Q>0；若载入Q=0或不满足支持/Cauchy关系，程序拒绝来源不一致，不能除0、回退为猜测或强行通过。

反向 -αP 下 A_-=-A，行平方项不变。使用 original 中严格负区间[glo,ghi]的固定 g=-ghi>0。对 G(α)=F(Y(-αP))，已有定理给出
\[
0\le-G''(\alpha)\le L=(1+8\beta)Q,\qquad 0\le\alpha\le1.
\]
speech OOF均MSE的精确实数差为
\[
\overline\ell(\alpha)-\overline\ell(0)=-4A_-\alpha+2Q\alpha^2.
\]
A_->0 是额外均MSE保留约束；它不是从NDU正方向自动推出的一般结论。

## 3. 预声明有限步、可比较量与拒绝

固定
\[
c_Q=\min(1,g/L,A_-/Q),\qquad
\alpha_Q=\max\{2^{-k}:0\le k\le1074,\ 2^{-k}\le c_Q\}.
\]
无正可表示dyadic步或额外MSE门不满足时允许拒绝，不修改目标。选择使用相同精确位长算法：初始k后至多调整一次，并核α≤c_Q<2α。

只报告理想实数函数的下界
\[
\Delta F\ge\alpha_Q g/2,\quad
\Delta U\ge\alpha_Q g/(2a_H),\quad
\overline\ell(0)-\overline\ell(\alpha_Q)\ge2A_-\alpha_Q.
\]
还从保存的 A/Q 用闭式记录精确实数均MSE下降 4A_-α_Q−2Qα_Q²；这不是重新执行保存/解码后测出的下降。

由于Q≤1/2，有L≤(1+8β)/2、A_-/Q≥2A_-，故c_Q至少为旧保守cap。最大dyadic选择给α_Q≥α_support。原g、a_H、A_-均未变，三个下界与旧版本分别精确按 α_Q/α_support 同比例放大；程序显式逐项核这条比较。这里不声称真实ΔF按相同比例放大。

四条结果全部保留。预声明advisory索引仍取最大已证明ΔF下界，精确并列取原顺序先者；这不是比较真实NDU，也不求解联合 signed l1 portfolio。若没有候选通过，selected_index=null。

## 4. 成本、一次性和计算范围

tight_certificate.py单文件使用int/Fraction标准库，最多382行（以冻结文件实际行数为准），不导入原科学/reader，不调用NumPy/Torch。源闭合集为该脚本、PROTOCOL_ZH.md、INPUT_REFERENCE.json和独立SHA绑定的SOURCE_FREEZE。

预声明上限：

| 项目 | 上限 |
|---|---:|
| 三份输入成功读取 | 各前后一次，共6次、347232字节 |
| source/freeze控制读取 | 8次 |
| 射线来源组验证/候选 | 各4 |
| 精确ratio字段解析 | 60：每条原9+v3 A/Q 2+旧α及三界4 |
| 已保存Q聚合字段尝试 | 4 |
| dyadic尝试/幂候选 | 4 / 8 |
| 有限步及保守比较谓词 | 32：每条8项，求值前计attempt |
| 四下界排名比较 | 3 |
| 新逐行归约、坐标乘积、NN、拟合、NDU逆根、sqrt/isqrt、image/validation/test读取 | 全部0 |

这些是语义工作计数，不是硬件整数指令计数。固定1 CPU affinity、AS256MiB、CPU5秒、入口墙钟alarm15秒；外层≤30秒并等待唯一子进程。fresh输出目录/create-only ONCE与RESULT，任何失败原样保留，不自动重试。输入和源都前后核SHA；失败中断保留已尝试账，无法完成回执则工作未知。

旧01ca、旧v3 reader和原NN生成的开销不冒充本次新工作。新增标量规划、比较、读取及封存成本实记，但仍未自动扣入common_value质量F；本次不证明付费推理净收益。

## 5. 尚不能据此采用

权重只描述输出层 -αP；OOF由四fold头产生，不能当作一个可部署head，也不等于tanh内缩放。原OOF已被用于λ选择，且原encoder不是本次新未见训练；没有新的独立泛化结论。

保守版四α均≤2^-19，在零中心PCM16、32768倍率、最近舍入且无附加增益/抖动时全为0。新α即使更大，也不能仅据此断言PCM16非零或实际交付评分改善；那需要另外绑定实际输出词/舍入/编码的可执行资格。FP32、PCM16和理想实数函数分开陈述。本次不保存/播放/渲染音频，authority=DENY_ALL。

全 signed l1 最优仍需原配对交叉Gram、真实生成/合成成本与执行约束；四条独立有限步不补足这些信息。紧Q若仍极小或没有实用质量收益，结果照样保留，不再事后扩大步窗或改β。
