# 已保存 Q2 轨迹的严格残差与局部 RMS 管

状态：SOURCE_ONLY。本文和配套源码没有运行候选、整数根、模型、H、风险、provider、AST 或导入。原 Q2、fixed12 与已有范数的实际结果不改写。

## B0. 新问题、既有结果与目标

固定12已经对原四半径 0、2^-24、2^-32、2^-40 和 T0/T1/T2 三条输入给出全局实数提升界。根节点报告：2^-40 的 T0 从 1 改善至约 .67360777，T2 从约 .04382351 改善至约 .02603947；长语音 T1 仍为 2，2^-24 与 2^-32 的三项仍饱和。本稿保留这些结果，不把小数摘要当精确新输出，也不重新选择半径。

原 fixed12 TRACE 为 1475412 B，SHA256 5430e47a9799b5a971befcc1735a6d46b9e9d16a2d2e80e28cb8409aca0c7b83；源与实际发布于 bd5084d3e8b911b092b7ac2e9ab34b05a7a77b01。上述实际身份来自根节点已完整读取的回执，本稿没有重跑该任务。

缺口是：保存的第二层输入是浮点轨迹；局部 RMS 界需要实数轨迹确实落在它周围的管内。直接把保存状态声明成理想状态会漏掉浮点、近根分支和非线性求值误差。

本稿给出可复核的后验桥：用原输入、参数、每步输入/状态和最终 decoder 原字节，在保存点上严格包围字面源码的实数表达式；把实际保存结果与该包围的距离作为点残差，再用已证的收缩结构传播。该计算是新增的数学源码求值，并非过去观察到的 FP forward，也不是免费读取。

本文的“实数提升”保留原 binary64 常量提升和字面 near 分支。它不是把实现替换成精确 ODE。输出是固定三个输入历史上的数学证书；新 checkpoint、其它输入、其它策略、实际扰动模型的 FP 算子误差仍需另外资格。

## B1. 三个彼此不同的对象

1. 原实际 FP 轨迹：Q2 的输入、hook、状态历史、decoder pre-hook 和最终 output 原字节。
2. 同一参数原字提升后的字面实数轨迹：精确实数线性代数、相同字面常量、相同 near/far 数学条件和激活函数。
3. 参数盒内的另一个字面实数轨迹：原48张量的同一预声明半径；相同 raw32 输入、初态和执行顺序。

新桥界定 (2) 与 (1)。既有全48核心界定 (3) 与 (2)。两者不能相互替代。

尤其半径0的既有界为0，是同一数学模型与自身相同；新后验残差可非零，因为它比较数学模型与已保存机器轨迹。不存在矛盾。若要界定新机器模型与旧机器模型，还需新机器模型自身的 FP 桥，不能只相加已知部分而漏掉该项。

## B2. 实际输入与缺失标量

只接原 Q2 的 T0(image_grid,784,25)、T1(speech_full,4096,128)、T2(speech_33,33,2)。完整 parent tree、原48参数原字、两层每步 hook、四快态历史、完整原 bank、唯一 decoder pre-hook/输出都必须由既有 portable 接受链绑定。

回接使用新的 native portable 完整 RESULT 21067 B / 4fe3162dfe8b77cad543f234f1e66c77f6fb076d1ab5a3cb6aedaa64b03019c6 和 lineage 2808 B / 6aac28d797d1acb9754f6fc4700b1acb6458f2db93b1feacbb81020b05b471b7；原21149 B / 160cf117... 记录不被重构或静默替代。零半径范数原件仍为 151524 B / 6e7ca5877cfeafc96fbd26dc501b3b611488f5fef8a199f366486a0f8be9ae2b。

normal collect 仍是25/26；独立 saved-byte 接受不是把缺失远端 submitted-source 填进 cache。所有新的输入哈希、source-before/after、输出持久化和实际接受均属未来 owner 的义务，源码中的 PASSED 字段不自行证明来源。

原 config.residual_scale 为 None，构造时通过 layers**(-.5) 得到 block 标量。保存的参数张量和 config 没有显式保存这一 resolved float word。本版默认使用 s∈[0,1] 的整个源系数族，不把中心设为精确 1/sqrt(2)，不回填未观察的运行时标量。

因此默认结论对该范围内所有固定 s 成立。将结论命名为某一具体 runtime real-lift，仍要求该 runtime 的标量确属所声明源范围；代码不把源码 SHA 当运行时标量观察。窄化 s 区间是显式外部前件，不能由“看起来接近”准入。若 [0,1] 造成宽界，必须保存 WIDE；本文没有非饱和验收条件。

CALL_A/U/W 使用原 Fraction precursor ±2^-53 区间；CHANNEL_BIAS 的 33/40 同样外包。它们包围源里的 binary64 转换，未把 precursor 当精确提升值。dt_min=3602879701896397/2^56、dt_span=4278419646001971/2^52、1/6=6004799503160661/2^55、rms_eps 和 near threshold 均用既有精确字面提升。

## B3. 原 source map 与继承的严格常数

原 model.py：13012 B / 3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3。
原 image_models.py：5773 B / 69cf56194a6272859d07ff8c460075314b20516fe29ccf5694d9f36bfb9b73fa。
原 speech_models.py：4981 B / 704a024374942aacacaeaa26940291b6e363a587f12d8748d9052ae25317a344。
Q2 原 stream：30949 B / cbbcbe9afaa1965f316deaa1e800e142b28f24e6392323e637d0a4c0e065ab17。
Q2 原资格：41438 B / a692fe9d45fb8fc94f533f4342ab50b467357cdbc42be73e73efcac8a9cbfbd7。

既有收缩核心 hcsn_trunk_tube.py，blob 6f53d8591561afc1c8ca34c9b9e20801392e1979：
κ=40/41+J，J=2^-52/320，ζ=83J/3；
b∈[-ζ,1+ζ]，a∈[0,1]；
同输入/相同 rates 的字面一步在状态无穷范数中 κ-Lipschitz；
改变输入但保持真实 prestate 在该盒内时，理想流 forcing 至多
K_D Δdrive+K_t Δtime，其中 K_D=171/128，K_t=dt_span/4；
字面 near 修正差另用已资格的 near_branch_pair_bound 包围，不能从 forcing 中省略。

状态收缩的全仿射性允许另一端是任意有限保存状态；保存状态不必预先在不变盒内。forcing 的盒条件则不可丢失。后文用特定分拆保证它只作用在真实数学状态上。

归一化 N(x)=x/sqrt(ε+mean x²) 满足每坐标绝对值<6，GLOBAL Lipschitz≤4096。若保存点 \hat x 的 RMS 下界为 l，整个待比较线段距 \hat x 的∞距离≤R，则
σ²≥ε+(l−R)_+²，
L≤min(4096,4A)，只要 A>0 且 A²[ε+(l−R)_+²]≥1。
这里用 RMS 的∞-Lipschitz 性与原32维 Jacobian 行和界；没有从保存 FP 状态自动获得 R=0。

## B4. 新严格原语

所有区间端点为 Fraction。每个基本组合向外舍入至 2^-p 网格，128≤p≤192；默认 p=160。向外舍入、已知域求交、单调 clamp 和有限并集 hull 均保包含。求交为空直接拒绝，不以夹值制造通过。

### B4.1 exp 的单调包围

对 y≥0：
- 若 y≥p，e^-y≤e^-p≤2^-p，给 [0,2^-p]。
- 否则令 z=y/2^k≤1/2。因 p≤192，有 k≤9。
- 交错级数的31阶和为下界，32阶和为上界，因为项绝对值单调下降。
- 先向外舍入并与 [0,1] 求交，再作 k 次非负区间平方。

区间 y 使用上端的下包围、下端的上包围。截尾决定逐端点进行；没有根据区间上端≥p就把整个区间截掉。所有平方继续向外舍入。sigmoid 用正负两侧稳定恒等式；tanh=2 sigmoid(2x)−1，最后求交已知值域。

### B4.2 near/far 积分

φ(z)=∫_0^1 exp(-uz)du 在 [-1,1] 严格递减。用
P32(z)=Σ_{k=0}^{32}(-z)^k/(k+1)!。
积分 Taylor 余项绝对值≤e|z|^33/34!≤3/34!。
故端点 P32±3/34! 加向外舍入给严格包围。这个尾界并不随 p 继续指数缩小，不能称为 p 位准确。

源码字面 near 多项式保留提升后的1/6和精确除24；far 使用与原 slower-decay 公式在实数上恒等的 db·φ(gap)。区间 gap 若跨 near 门，就分别计算可达 near 闭包及两侧 far 的 hull。严格阈值边界可多含一个零测度点，形成保守外包围；不能漏掉任何实际数学分支。旧字面修正 J 仍存在，不被该包围“修复”成 ODE。

### B4.3 整数平方证书

对正有理 x=n/d，令
k=isqrt(floor(d·2^(2p)/n))。
则 k²n≤d·2^(2p)<(k+1)²n，
所以 1/sqrt(x)∈[k/2^p,(k+1)/2^p]。
一般区间按单调性取两端；点区间只算一次整数根。k=0 合法，后续不除以该下端。

保存 RMS 下界使用
k=isqrt(floor(energy·2^(2p)))，l=k/2^p，
并保存 k²d≤n·2^(2p)<(k+1)²d。
平方证书可独立审核，不需要再次调用 isqrt。

### B4.4 线性与输出包围

每个固定原参数 word 精确提升成 Fraction；逐行按权重正负选区间端点，做精确加乘，最后向外舍入。原 affine bias、全部交叉输入和行宽均保留，不用中心范数替代点求值。

归一化的区间结果可与 [-6,6] 求交。这只使用已证数学值域，不是假设 FP normalize 满足该域。decoder 的输入是 Sequential pre-hook 已保存的128维值，已经做过2·state−1；点求值不再重复该变换。

## B5. 点残差的精确定义

以下带帽量全部来自保存的原 word。t=1,...,n，ℓ=0,1。初态的四组半状态 word 必须与原历史逐字相同，因此数学初态与保存初态的距离严格为0。

令 S_{ℓ,t} 是数学状态，\hat S_{ℓ,t} 是保存状态；x_{0,t} 是原 raw32 token，\hat x_{1,t} 是真实第二层 pre-hook 输入。点包围 R_{ℓ,t} 包住
F_ℓ(\hat x_{ℓ,t},\hat S_{ℓ,t-1})，
其中 \hat x_{0,t}=x_{0,t}，F 为字面实数 source map。

定义 η_{ℓ,t}=max_i max(|R^L_i−\hat S_i|,|R^U_i−\hat S_i|)。它是严格残差上界，不是拟合误差、残差的数值点估计或原80步停止残差。

另在同 raw input0 和保存 poststate0 上，严格求值第一层输出 O_0(x_{0,t},\hat S_{0,t})，与实际保存的 \hat x_{1,t} 比较，得到 η^O_t。这一步使用保存 poststate，不把实际第一层输出当数学输出。参数/常量区间依赖被区间运算放宽，只会增加 η，不会制造小残差。

完整点包围可同时含所有 s∈[0,1]；同一 s 在整个数学轨迹中固定。逐点使用较大的区间集合不破坏该共同 s 的包含关系，但也不能由此声称识别了 s。

## B6. 两层的无循环后验递推

设 e_{0,0}=e_{1,0}=0。第一层输入始终是同一个原 raw token，故 rates/gate 相同：
e_{0,t} ≤ κ e_{0,t-1}+η_{0,t}。

第一层输出在固定 raw input 下只通过 b 变化；gate相同、raw residual input相消且 s≤1：
B_t := 6 M_{out,0} e_{0,t}+η^O_t
包围 ||x_{1,t}−\hat x_{1,t}||∞。
M_{out,0} 是原零半径精确行l1范数，未重抽参数或取浮点范数。

对保存 \hat x_{1,t} 计算严格 RMS 下界 l_t；令
σ_t²=ε+(l_t−B_t)_+²，
A_t² σ_t²≥1，A_t>0，
L_t=min(4096,4A_t)，D^N_t=min(12,L_t B_t)。
则真实与保存输入的归一化差不超过 D^N_t。上式覆盖从保存点到真实点的整个线段/球，不是仅在一点取 Jacobian。

固定中心权重相同，bias相消，故
D^drive_t=M_{drive,1}D^N_t，
D^time_t=M_{time,1}D^N_t。

将保存点严格 hit/dt 带按 (3/4)D^drive_t 和 K_t D^time_t 扩大，再分别与 [0,1] 和 [dt_min,dt_min+dt_span] 求交，得到共同 rates 盒。逐坐标调用既有 near_branch_pair_bound，ready差取0，最大结果为 ν_t。若无法证明同一分支，就保留2J；不以保存机器分支代替实数分支证书。

第二层：
e_{1,t} ≤ κ e_{1,t-1}
          + K_D D^drive_t + K_t D^time_t + ν_t + η_{1,t}。

关键分拆为
F(x_true,S_true)−F(x_saved,S_saved)
= [F(x_true,S_true)−F(x_saved,S_true)]
 +[F(x_saved,S_true)−F(x_saved,S_saved)]。
第一项在真实不变盒内使用 input forcing；第二项在固定输入下使用全仿射状态收缩。保存 prestate 不在理想盒内时仍有效，不能反过来把 forcing 施在未知越界的保存点上。

实现可与“保存点到整个真状态不变盒的最大距离”取较小值：
R_b(\hat b)=max(|−ζ−\hat b|,|1+ζ−\hat b|)，
R_a(\hat a)=max(|\hat a|,|1−\hat a|)。
这不是假定保存点在盒内，也不是直接用固定 STATE_DIAMETER 截断任意 FP 点。最后向上 dyadic 舍入仍保上界。

该递推每步只依赖此前 e0/e1、当前严格残差和当前保存输入。第二层没有反馈至下一步第一层 raw input，因此不出现把下层影响常数反复乘128次的额外回边。

## B7. decoder 原字桥与费用范围

原顺序是 layer0 boundary/ready、layer1 boundary/ready，合计128维。保存的 Sequential pre-hook 已经是2·latent−1。

定义 η^R=max|2\hat S−1−\hat d|，用精确 Fraction 计算；它覆盖该 readout 转换的机器误差。再严格计算原 decoder 在保存 \hat d 上的实数输出带，和保存 output 比较，得到 η^D。

于是
E_d ≤ 2 max(e0_n,e1_n)+η^R，
E_out ≤ L_final M_D2 M_D0 E_d + η^D，
其中 image L_final=1/4，speech L_final=1；隐藏 tanh 的 Lipschitz 为1。
还可与保存 output 到完整数学输出域的最大距离取 min。若保存 output 自身不在名义域，仍可给数学距离，但不能直接继承旧 MSE 域公式；该事实显式报告。

没有 target 被送入点求值、策略或 decoder。这里不重新评估 MSE、NDU、H 或实际控制成本。新的区间算术自身有真实离线工作量，另计；它不减少旧 Q2 的物理费用，也不证明 online controller 免费。

## B8. 接现有全48参数盒，不重跑旧 GLOBAL

对正半径的原 GLOBAL trace，保存的每步 parameter layer1_input_error 只由 layer0 递推、gate及out权重盒决定，与 layer1 normalization 无关。

令该保存量为 E^par_t。它已经对原半径全部48参数成立。新的局部管取
R^all_t = B_t+E^par_t，
A^par_t>0，
(A^par_t)²[ε+(l_t−R^all_t)_+²]≥1。
则真实中心和任一该参数盒轨迹的第二层输入都在同一个保存 anchor 球内，新的局部 normalization 常数对整个盒有效。

raw32_local_tube_inputs.py 只核上述平方、所有原 anchor hashes、原 GLOBAL case/半径/generation、完整tick顺序，并输出现有核心所需 local_tubes。它没有再调用 bound core、point model、isqrt 或旧范数抽取。A^par 的构造是调用方另行声明的新算术；源接受门不把外部给的 A 当真值，而是核完整平方不等式。

未来真正使用这些 local_tubes 时，必须保持同一 norm对象、原 output_bits=128、rate_envelopes=None、相同源码/初态/raw历史。这样 layer0 计算与保存 GLOBAL 相同；不能改变别的约束后继续引用旧 E^par。

零半径继续走原精确共享模型恒等分支，不需要伪造local记录。正半径共有3×(25+128+2)=465条声明。该适配器只给准备好的输入，不生成“新的12项通过”或任何改进数字。

外部 strict bridge artifact 的 SHA只是来源字段。完整原字接受、source身份、全部严格包围条件和 owner 的真实执行必须另有证据；接口明确不替调用者完成这些义务。

## B9. 精确工作、资源拒绝和保留接口

完整三条中心轨迹的预声明工作为：
- 310个 state source点（155步×2层）；
- 155个第一层输出 source点；
- 3个原decoder source点；
- 合计468个新增数学 source点，0 Torch forward，0 H/risk/provider。
- 620次 stdlib isqrt：310次归一化点逆根、155个保存RMS下根、155个局部逆根。
- 38928个 affine行，1551360个权重坐标，3102720个明确的权重×区间端点乘积。
- 全48原字哈希3583104 B，只有影响本 terminal 量的32张量解码346384个原word；其余16不被当作可忽略的runtime/费用张量。

620是完整成功路径的次数，不是失败时强行回填的数值。每次 root 记录 attempted/returned，source点记录 started/returned，affine保存最后未完成行/坐标及所有已返回向量。原始字节保持单独private来源，证书保所有primitive/root/状态行与完整失败前缀。

每case的 Grid 限30000000个受监控有理操作、250000条primitive记录、Fraction分子/分母16384位；Upper另受原200000操作门约束。它们不是全部Python、OS CPU或RSS的计数。任何门失败都是FAILED_OR_REFUSED，不能以少跑状态、截掉坏项或提高原成功率处理。

source节点依赖完整原state，而非手工伪造shadow数据。未运行前，没有实际CPU、RSS、压缩率、8MiB/96MiB装包能力或必定完成的承诺。未来owner必须先冻结wall/CPU/AS、完整输出字节上限、分片数、磁盘预留、首次错误/cleanup和外部完整双流；本包没有可自动派发owner。

证书用有符号十六进制 numerator/正denominator 编码，巨大普通整数也用带类型hex；不调用Python全局“放宽十进制位数限制”。source和对外报告应区分：数学点求值、integer roots、条件管输入、实际模型调用。

## B10. 可验证边界与不能升级的结论

本后继允许有意义的负结果：
- 原 source scalar 范围太宽，η_out 和局部半径导致仍为GLOBAL常数；
- 分支区间跨阈值，只能保留2J；
- 严格primitive精度/尾界使点残差不够小；
- 参数盒本身已使RMS下界退化；
- 资源门或证据持久化未完成。

上述情形都不能通过缩半径、换输入长度、忽略near门、假设FP等于实数或把原输出重新称为真实理想值来处理。

这些证书不是全NN训练全局最优证明，不是输入encoder充分性证明，也不是所有未来状态/动作的统一模型误差。要接 Bellman/E2E regret，必须另提供同一可观察历史/行动、同事件law/费用、共同值域和原H斜率等前件；不能把三个固定输入的后验界冒充整个状态空间上的ε。

新贡献是可实现的“保存原字→严格数学点残差→无回边收缩传播→局部RMS输入证书”闭环及其失败合同。旧数学收缩、原Q2执行、原norm资格和原GLOBAL实际均保持其原归属。
