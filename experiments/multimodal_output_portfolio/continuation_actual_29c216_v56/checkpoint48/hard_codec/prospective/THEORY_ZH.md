# 真实四模态 hard codec 的前瞻稳定条件与收益漂移界

## 1. 对象、来源与本次结论

本文只处理冻结 217ade forward 及其 ordinary B/W 祖先实际调用的 codec，不把模型的连续输出当作连续评分。父 source manifest 为 `217adea49c0e4a16f896bcb8791b58695735ba8385982d85d0069579dedd10b1`。

全文读取的入口包括 `hq_live_codec.py`、`hq_live_targets.py`、`hq_saved_objective.py`、W 的 `ow_codec/ow_endpoint` 和实际动态 `ds_codec/ds_endpoint`；真实基础实现是 58b6 锁定的 `natural400_media.py`、`memory_codec.py`、`neural_media_codecs.py`、`natural400_common.py`。完整原字、父 manifest 和 donor 来源在本包 readset/provenance 保存。没有执行这些模块。

可证明的接口分三层：

1. 给定完整、正确的 post-head 输出区间，能够在候选解码之前判定哪些 ASCII argmax、RGB8/PCM16 量化格必然不变，并给出明确的 hard 分数漂移上界。
2. 仅知道 baseline 输出点、单点 JVP/VJP 或参数漂移帽，不足以证明上述完整输出区间。把输出格半径转成 W/α/actor 参数半径需要额外的、在整个参数集合上成立的前向误差传播界。
3. 当前真实验收仍执行原 compose、seal、target release、exact_reward 和独立保存来源核。数学上推出 ε=0 不授权跳过既有运行门或重用旧 actual。

本包为证明、有限纯有理参考源及下一实验合同；所有新 actual、完整模型扰动界和执行准入均为空。

## 2. 真实算子表：不能混淆四种顺序或两个 emitter

codec 的 mode 顺序是 **text、image、audio、video**，即 T/I/A/V。动态 exposure 的顺序是 T/A/I/V，其到 codec 的置换为 `(0,2,1,3)`。下文 per_modality 始终按 codec 顺序。

| mode | 完整 head 形状 | 实际可变位置 | 实际产生的整数与媒体 |
|---|---|---|---|
| T | `(64,257)`，finite F64 | packet 中全部 input-derived `missing` byte offsets | 每个位置取列 33…126 的 first argmax；写 ASCII byte；保持原 observed byte 长度 |
| I | `(3072,)`，每词在 [-1,1] | 中间 16×16×3=768 个 RGB sample | `round(RN64(127.5 * RN64(x+1)))`；32×32 RGB8，PNG level 0 lossless |
| A | `(16000,)`，每词在 [-1,1] | sample 4000…11999，共8000 | `round(RN64(32767*x))`；16000 Hz、单声道 PCM16 WAV |
| V | `(12288,)`，每词在 [-1,1] | 第2、3帧，共6144 sample | 与 image 相同 RGB8 量化；4帧32×32，原 DIB/AVI 字节置换可逆 |

`natural400_media.compose` 先复制 observed integer memory，只替换 missing 位置，再调用 `memory.serialize_integers`。可见字节/sample 必须原样保留。它**没有**调用 `neural_media_codecs.emit` 的 text EOS token 256 路径；不能以该通用 emitter 的可变长度规则分析当前文本。当前文本长度来自 observed input，至多63字节，missing 的单字节下划线替换成单字节 ASCII，所以长度不变，合法 UTF-8 不因该替换破坏。

image/video 的 PNG/AVI 容器不是另一个有损量化层；有效解码返回原整数 RGB，WAV 返回 PCM 整数。原 payload 的封装、CRC、顺序、字节身份仍须按实际环境验证，不能只检查一个 quality summary。

动态 `ds_codec.head` 与 W 的 `ow_codec.head` 对第一 missing text 位置加同一个冻结94维 downstream bias，再逐词做受审 RN64；其余 text 坐标 carry，三个 numeric 输出对象原样 alias。这个 bias 不是 encoder 或 T_bias。对新 W 或 root α，原生成器的其余 missing logits/numeric outputs 也可能变化；不能把“head 只改一个位置”误读成“整个新 W 只能改一个字节”。本文的稳定判定针对 **加完固定 head 之后、实际 compose 将读取的全部坐标**。

## 3. 真实评分与读取时序

原 `exact_reward` 重新 decode 全部 payload、核原 decoded return 和 visible conservation，再调用：

\[
q_T=1-\frac{d_{\rm Lev}(b,t)}{\max(1,|b|,|t|)},\qquad
q_m=1-\frac{\sum_i(k_i-t_i)^2}{N_m S_m^2},\quad m\in\{I,A,V\}, \tag{1}
\]

其中 Levenshtein 以 **byte tuple** 为符号，不是 Unicode character；`N=(3072,16000,12288)`，`S=(255,65535,255)`。audio 输出生成范围是 [-32767,32767]，而合法 PCM target 可含 -32768，故分母必须保留原65535。

联合分数为

\[
H(q)=\frac18\sum_{m=0}^3q_m+\frac12\min_m q_m.\tag{2}
\]

这不是连续 perceptual quality、语义 encoder similarity 或未声明的音频质量指标。分数是 exact Fraction；text/edit 和 integer quantization 的跳点不可由 surrogate 导数消除。

`hq_live_targets.Targets.release` 在完整 ordinary seal 之后读取/返回原授权 development target；动态路径还要求 dynamic seal 先于 ordinary seal，随后只转发一次旧 release。它明确保存 `old_exposed_development_targets_only=True`，没有重新获得盲测独立性。合法的前瞻判定可以只用 observed packet、baseline post-head words、合法输出盒及 target-free span；如果另用历史已授权 target-dependent margin，必须作为先前原件显式绑定，不能在当前 seal 前偷偷打开新 target。

`hq_saved_objective` 核真实 hard 返回接到五列 terminal，且 `derivatives=(None,)*5`、`retained_hard_constant`；它不会计算新的 codec 导数。`hq_saved_generation/dsr_codec` 完整连接 request/return、head RNE、payload、decoded integer、target 和 mean/min 关系，但不重新执行 Levenshtein/MSE。下面的新独立评分算术核是后继内容，不能宣称原 reader 已做过它。

## 4. 文本 first-argmax 的精确格条件

固定一个 missing offset，记实际 post-head 的94词为 ℓ，baseline first-max 索引为 w，索引按 ASCII 33…126 递增。假设所有候选实际词满足

\[
L_i\le\ell'_i\le U_i.
\]

若

\[
L_w>U_i\quad(i<w),\qquad L_w\ge U_i\quad(i>w),\tag{3}
\]

则每个候选仍输出 w。这是对完整 Cartesian 区间盒的充分条件；在该实数盒各端可独立取得时也是必要条件。真实模型词有相关性时，失败只能表示该盒不能证明稳定，不能断言模型必定换字。

**证明。** earlier 索引与 w 并列就会抢占 first-max，所以需要严格大于；later 索引并列不改变 w，故非严格不等式足够。所有候选词逐个满足这个顺序。∎

若 baseline 有严格最大间隙

\[
\Delta=\min_{i\ne w}(\ell_w-\ell_i)>0,
\]

而每个实际 post-head 改变量的绝对值均小于 Δ/2，则稳定。一般逐词半径 r_i 的充分条件是 `r_w+r_i < ℓ_w-ℓ_i`；边界是否可放宽依 (3) 的 tie 方向决定。不能忽略“赢家不是最小索引”时的 earlier tie。

存在并列时，通常没有正的对称输出球保证；可有合法单侧稳定盒。所有94词都相同而只扰动其中一个 later 词向上，即可改变 winner。保持 logits finite、源码和 argmax 的 first-tie 约定也是前提。

对完整 text，设未获 (3) 保证的位置数为 r，其余位置和 observed 可见字节不变。两次 candidate byte 长度相同为 n。记固定 target 长度 n_t 和 L=max(1,n,n_t)。Levenshtein 的三角不等式与最多 r 次 substitution 给出

\[
|q_T'-q_T|\le\min(1,r/L)\le\min(1,r/\max(1,n)).\tag{4}
\]

右侧不需要 target。不能假定 n_t=n：原 text corruption 可把一个多字节非空白字符替换为一个 underscore。两次输出的分母仍相同，因为同一 observed 长度与同一 target 没变。

## 5. 真实 F64 量化、half-even 和输出稳定半径

下文 RN64 指既定 IEEE binary64、round-to-nearest ties-to-even 的单次运算；必须由运行合同或实际 word 关系支持，不只由源摘要猜测。源码是分开的 Python scalar 加法和乘法，不能用 FMA 或一次实数仿射再 round 替换。

定义

\[
y_A(x)=\operatorname{RN}_{64}(32767x),\qquad
y_{I,V}(x)=\operatorname{RN}_{64}\!\left(\frac{255}{2}\operatorname{RN}_{64}(x+1)\right),\tag{5}
\]

\[
Q_m(x)=\operatorname{roundEvenInteger}(y_m(x)).
\]

整数 k 的 rounding cell 为

\[
I_k=\begin{cases}[k-1/2,k+1/2],&k\ \text{偶},\\(k-1/2,k+1/2),&k\ \text{奇}.\end{cases}\tag{6}
\]

只要候选的实际 y 都在 I_k 内，整数就稳定。所有运算在本有限域单调，所以从完整 head 区间 `[a,b]⊂[-1,1]` 可精确计算

\[
k_- = Q_m(a),\qquad k_+=Q_m(b).\tag{7}
\]

以 exact rational 实现 RN64 时，a/b 不必自己是机器词；单调性仍覆盖区间内所有实际 finite F64 输入。`k_-=k_+=k` 足以保证候选量化整数不变。若两端不同，返回不稳定/待评分，不把该区间强裁到一个格。

若直接已有 y0 和候选误差界 `|y'-y0|≤r`，用 `[y0-r,y0+r]⊂I_k` 判定。严格内部时可用距两侧 half-integer 的最小距离。even 的边界可以包含、odd 的边界必须排除。零 margin 时不能凭一次实际 round 恰好为 even 就宣称存在双侧稳定半径。

一个更便于核查但稍松的机器误差界也成立。在 x∈[-1,1] 上，audio multiplication 的绝对 RN 误差至多 `e_A=2^-39`；image/video 的 `x+1` 误差至多 `2^-53`，最终乘积误差至多 `2^-46`，所以

\[
|y_A-32767x|\le2^{-39},\qquad
|y_{I,V}-127.5(x+1)|\le 127.5\,2^{-53}+2^{-46}=511\,2^{-54}.\tag{8}
\]

相应大小界包含正常数、subnormal 和端点；x+1=2 时精确可表示。由 (8) 构造仿射范围再加 outward slack 可得保守 (6) 检查，不能省掉 slack。参考实现优先采用 (5) 的 exact RN endpoint，避免用该松界把本可证明的格误报为稳定。

compose 对 numeric **完整 head** 做 [-1,1] 检查，即使某个 visible 位置不会被填入 payload。预测区间必须保证全部完整 head 的合法域。否则是候选可能执行失败，不能把它当一个质量为零的成功端点。

## 6. 整数输出到质量的 target-free 与 target-aware 界

对 numeric mode，合法 integer/target 域为 `[a_m,b_m]`，宽 `S_m`。两次输出仅在 missing 位置变化，令 Δ_i=k'_i-k_i。由平方差恒等式，

\[
q_m'-q_m=-\frac{\sum_i\Delta_i[2(k_i-t_i)+\Delta_i]}{N_mS_m^2}.\tag{9}
\]

若仅知道 `|Δ_i|≤d_i≤S_m`，则

\[
|q_m'-q_m|\le\varepsilon_m
=\min\!\left(1,\frac{\sum_{i\in missing}d_i(2S_m-d_i)}{N_mS_m^2}\right).\tag{10}
\]

**证明。** 设两 integer 相差 u。对 target 位于共同长度 S 的区间，`|(k'-t)^2-(k-t)^2|=u|k'+k-2t|≤u(2S-u)`。`u(2S-u)` 在 [0,S] 上递增，再对坐标取绝对值求和。∎

给定 baseline integer k 和 (7) 的整数区间 `[k_-,k_+]`，可直接用更紧的

\[
M_i=\max_{x\in\{k_-,k_+\},\ t\in\{a_m,b_m\}}
 |(x-t)^2-(k_i-t)^2|\tag{11}
\]

替换 (10) 每项。固定 x 时平方差对 t 仿射，绝对值的最大值在 target 两端；target 为域端点时平方项随 x 单调，所以 x 两端足够。这只需要 baseline actual integer、完整 head 区间及合法域，不读取 target。

如果旧授权 target 原字本就可以作为本次明确输入，(9) 可给 signed drift。对 candidate integer 区间，最小平方误差在 target 到该整数区间的投影，最大值在两端；把这些逐坐标端点和起来即得严格 candidate quality 区间。不同坐标有相关性时，区间仍是安全外包，不声称所有 Cartesian 极点均可由模型实现。

不用任何 head 稳定信息也可得一个不读取 target 的粗界：每个 changed sample 的质量差至多1/N。原固定 masks 因此给

\[
\varepsilon_I\le1/4,\qquad \varepsilon_A\le1/2,\qquad
\varepsilon_V\le1/2.\tag{12}
\]

文本 missing 至多 observed 字符位置的一半，而每个 observed 字符至少一个字节，故 (4) 的粗界也不超过1/2（空串时为0）。这不是质量下界，更不是模型有用性保证；它只是两次同一 observed-visible 合同下的输出质量能相差多少。

## 7. 联合 hard 分数与 NDU 传播

若 `|q_m'-q_m|≤ε_m`，min 的 sup 范数非扩张和线性均值给

\[
|H'-H|\le \varepsilon_H
=\min\left(1,\frac18\sum_m\varepsilon_m+\frac12\max_m\varepsilon_m\right).\tag{13}
\]

不需要假定哪个模态保持 minimum，也不对 minimum 求导。若只有文本改变且最多 r 个字节，界为 `5r/(8L)`；若全部量化格与文本赢家稳定，则 ε_H=0。

把 (12) 与文本≤1/2代入，原整个可见修复合同的统一粗界为

\[
\varepsilon_H\le15/32.\tag{14}
\]

每个 leaf 都可有自己的更紧区间界。以下传播明确限制在当前现金可行图：实际硬表与冻结代理硬表及其插值均在[0,1]，同一候选的cash账保证完整continuation处于K=[−1/16,1]。flow使用h=1/4、β=1/2、γ=4/5；initial使用h0=1/2、β0=1/4与固定μ=(1/2,1/2)。域内q导数非负且和为1，故有sup范数非扩张；不能把它扩大成原平方根算子的全域保序。

对固定候选概率、固定候选生成图、固定合法 π 和费用，沿已有 hard-drift 定理取 Stop 的 E=ε_H、reset 的 E=child E、flow 的 `E=(4/5)max child E`。费用逐项沿真实row.fees：四模态flow为refine+4P，root静态前缀为10P+common；比较两张同候选硬表时它们相消，不另重复扣现金。初始固定 μ 的风险聚合再取

\[
E_U\le\frac{81}{128}\max(E_0,E_1)+\frac{47}{128}\min(E_0,E_1).\tag{15}
\]

当前预定策略 root 必选 flow，故 (14) 还给统一 `E_U≤(4/5)(15/32)=3/8`。这个大上界通常不足以接受候选，但它是前瞻合法界；不能因不够好就删除。若全部 reachable Stop 的输出稳定，则候选真实硬表与冻结 baseline 硬表相同，E_U=0。候选 p 仍允许变化，其影响保留在候选 surrogate，不能偷换成 baseline p。

这些 G、γ 和 μ 是动态 U 的合同。ordinary J 实际使用原 raw recursive CE/C0 和其既定费用；`hq_saved_objective` 明确区分二者。不能将 (15) 的4/5递推当 ordinary J 的误差界。ordinary J 严格门仍由其原真实端点和独立 reader 核验。

## 8. 从输出格到参数球：缺少的最小条件

设参数 θ 可以是 W、ROOT α 或未来 actor。若在整个可行参数球 `||θ-θ0||≤r` 上，已经证明完整 post-head 坐标范围 `[L_i(r),U_i(r)]`，并且真实 source/RNE/domain error 均包含在其中，则代入 (3)、(5)–(7) 即得前瞻稳定半径。一个常见充分形式是

\[
|\ell_i(\theta)-\ell_i(\theta_0)|\le L_i r+\eta_i,
\]

其中 L_i 必须是全域导数/区间传播上界，η_i 必须覆盖实际机器偏差。text 取赢家与竞争者两项之和与 baseline gap 比较；numeric 取完整区间经过 (5)，不能只把参数 r 当像素误差。

root α 的 held drive 在固定 node/atom 的第一步满足真实 affine exposure：`held=Σα_m drive_m`。在该点四份 drive 被固定且依赖不被遗漏时，`|Δheld_j|≤Σ|Δα_m||drive_{m,j}|` 是一个局部输入界。但它还不是 final head 界：后续16tick、readout、Actuator、cache、下一 law、reset origin、共享 W 输入和初态等全部路径都需要兼容区间传播。W 改动时四 drive 自身也变，必须加 `Σα'_m Δdrive_m` 项。原单点 q.pullback/JVP 不提供这些统一上界。

### 8.1 反例：零单点梯度不提供正稳定半径

取两个 logits `ℓ_0(θ)=0`、`ℓ_1(θ)=-d+Mθ²`，d>0。θ0=0 处 gap=d 且两个导数均为0；但 winner 在 `|θ|=sqrt(d/M)` 附近改变。M可任意大，故 baseline gap 加零 JVP 不能给统一的正参数半径。这个例子只否定缺少二阶/区间前提的推理，不否定在已给统一 L/Hessian 界时的半径公式。

### 8.2 反例：真实量化的跳点

image/video 在 x=0 有实际 y=127.5，half-even 输出128。取 x=-2^-50 与 x=+2^-50，由 (8) 的严格 slack 可核实际整数分别为127和128；对其中一个合法固定 target，质量差非零。audio 在 x=1/2 有 y=16383.5，输出16384；向下2^-50得到16383，向上仍16384。text 两个 logits 并列0时 first-max 取ASCII33，给ASCII34增加2^-50即换字。

因此不能写“tanh 输出连续，所以 exact reward 连续”。固定F64集合本身有限，当然可能有一个巨大离散 Lipschitz 常数；这里否定的是无 margin/量化余项的实数平滑延拓界，以及将该离散常数当有效模型训练界。实际符号零、rounding tie、validity 和固定shape也不能略去。

### 8.3 为什么仍可能必须重评分

未证明 winner/quantizer 全稳定时，(4)/(10)/(11) 只能给范围，不能确定变化的符号。固定输出差对两个不同合法 target 可以带来相反的质量变化；相同 visible damaged input 并不唯一确定 hidden target。若候选生成失败、目标law改变、packet/mask改变、策略改变或没覆盖所有reachable Stop，原漂移定理不适用。即使稳定在数学上成立，原正式 actual 合同仍要求实际 scoring；优化掉它需要单独源后继及执行授权。

## 9. 下一项有限、可证伪实验

建议先做 **两个真实已准入 packet 的 codec 边界 assay**，不训练模型、不重新生成DS图。输入为每 row 一个事先固定的 ordinary Stop 完整 post-head、observed packet、baseline payload/decoded/source/target-law来源；target数据只在26个候选全部生成并seal之后进入评分。

每 row 固定13个case：原完整baseline1个；text first missing 的并列/向赢家/向later三case；image第一missing的 x=0、-2^-50、+2^-50三case；audio第一missing的 x=1/2、1/2-2^-50、1/2+2^-50三case；video第一missing与image同三case。每个case只改声明的 post-head 坐标，其余完整词按base carry。text使用ASCII33/34的0/0或单侧2^-50，其他92候选=-1；这是明确的新诊断输出，不伪装成原W或原固定94head自然产生的候选。

共26完整四模态bundle、104payload、26实际reward。沿原codec_hooks定义，完整338个生成调用与234个评分调用，共572：serialize104、decode208、visible208、compose26、outer reward26。模型/native/encoder/DS forward为0。这里需要新诊断专用的 release 门：在26个bundle完整seal之后，才读取已经授权的旧target原件；不能把26-bundle seal送给只接受18/72的旧 `Targets.release`，不能借旧seal假装本次生成。所有失败/HOLD保留。resource与新运行source须另注册，不复用旧actual。

独立 reader 不导入原 codec/quality 或本包 interval producer：它从完整原整数、head words和保存RN中间项，用相邻float midpoint/half-even检查 RN，再用完整 Levenshtein递推、整数MSE和mean/min重建26个已保存score。数值项上界为26×31360=815360，text DP cells至多26×63²=103194；每个数组完整保留或用明确base+完整补丁可无损重组，不能只留summary。candidate预测必须在当前target release前封存。

该实验可以直接证伪 mode置换、argmax tie、numeric RN顺序、half-even parity、visible mask、audio span或score映射错误。它没有资格证明 W→head 的统一半径、α→物理图的完整区间传播或全模态训练。下一真正模型阶段应在完整区间传播可用后，再固定同一参数球与同π进行候选实测；若所需区间尚无证明，状态保持 `PARAMETER_RADIUS_HOLD`，不能用这26个codec case替代。

## 10. 当前完成与未闭合条件

本次完成的是实际源码映射、输出层稳定条件、integer score漂移界、joint/NDU传播、精确反例和一个固定26case实验合同。参考 `codec_bounds.py` 只计算纯有理输出区间，未执行；原项目源码不变。

仍待闭合：完整真实baseline字节的本次准入；所有候选post-head范围的独立证明；机器RNE资格及完整前向区间误差；新codec assay真实producer/reader与运行身份；保持原目标的候选端点严格门；hard codec边界及π切换下的实际训练接口。所有这些 actual 字段均为 null，不能以本理论改写旧HOLD或failed记录。
