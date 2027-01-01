# H36 I/S 内容终值：离线原件回放接线 V1

状态 SOURCE_ONLY，作者检查；新源码、普通测试、模型与 native 均未运行。
只新增 h36_is_quality_replay_v1，不修改已接受 H36、Family6、P256 或其他源码。

## 1. 增量与已有证据

原 controller 01d44c82ea27bc3d9bedaf21d589cd3b7262963a、
portfolio 2e9f2d58eddecf851c54a7541d30ccb637edfb6c、
four_contract 2a81319695a53f1fccffd69c459e0a35b0b17ed3 仅按完成进度给终值；
固定进度时对 decoder 内容参数的导数恒为零。
原 gradient_checks c90fa83e624be5295a71ca3d2ac825d5abeb5093 有内容损失，
但其训练样本不是同一 H36 输入/owner。原 I/V 配对评分
61e3b7c1e0f3b698862a1c97bda5d8a6ebc21b34 的输入、费用和动作族也不能迁入。
本包使用 H36 原真实 I/S 输出和原重建输入；四请求 independent_requests=True 保持。

## 2. 严格终值

p=(p_T,p_I,p_S,p_V)，最大进度为(32,2,2,8)，c_m为完成指示。
x_I为原1×28×28 F32输入，x_S为原1×4096 PCM/F32，原可观察有效长度1≤n≤4096。
y_I,y_S为相同输入、冻结参数和原真实readout的实际F32输出。
ℓ_I=Σ(y_I−x_I)²/784；ℓ_S=Σ_{i<n}(y_Si−x_Si)²/(4n)。
image域[0,1]，speech输出[-1,1]、PCM目标[-1,1)，因此两损失均在[0,1]。
padding也必须有限且在域内；只有有效前缀进入speech平方和。
d_T=1−c_T，d_V=1−c_V，d_I=1−c_I+c_Iℓ_I，d_S=1−c_S+c_Sℓ_S。
令u为未完成模态数，声明连续终值
G=−[0.6d_T+0.3d_I+0.4d_S+0.5d_V+(u+1)/10000]。
原四权重和cleanup保留，故−1.8005≤G≤0。未完成不因历史结果获得完成信用。
完成时未量化梯度为∂G/∂y_I=−0.6(y_I−x_I)/784，
∂G/∂y_Si=−0.2(y_Si−x_Si)/n；它们不是对所有内容恒零。
本包无反传/更新；更换θ须重新绑定模型/目标/质量原件。
冻结旧输出不能代替新θ的损失，也不对整数舍入层求导。

## 3. 精确 F32 与原整数协议

有限F32均为z·2^−149。正常数z=((2^23)+fraction)·2^(exponent−1)，
次正规数z=fraction，最后施加符号；直接解原little-endian字，不先转F64。
image差≤2^149，speech差≤2^150；
平方和及除数最大4096·4·2^298=2^312，均≤313bit。
两方向长度固定3136/16384 B；拒bool count、任意形状与非bytes。
保留±0、次正规原字；损失为最简Fraction，记录必须逐字等于重算num/den。
终值两个Fraction通用交叉乘/相加的保守中间界为660bit。
S=10^10，新debit=原terminal_loss+ceil(3·10^9 c_Iℓ_I+4·10^9 c_Sℓ_S)。
只对两项之和舍入一次，G−1/S<G_S≤G。
附加项的ceil≤对应整数完成权重，仍在原M=4终值盒内。
原fee、F64 profile、quota、物理预算和行动顺序逐字保持。
原确定性backup有h′≥1+rho−lambda>1，h⁻¹单调非扩张。
故固定有限条件模型中，各完整策略及最优值的终值扰动均<1/S；
原合格数值包络的初始策略gap转回连续目标可另加严格上界2/S。
这只处理终值量化；native数值误差、模型错误、条件律覆盖和额外费用须另外成立。

## 4. 历史来源与信息前移

用途只允许OFFLINE_REPLAY_SUPERVISION_ONLY，PREPAID_ONLINE等直接拒绝。
capture要求原nominal JointOwner/FourRegistry/NativeIdentity；
实际读取两种readout batch及retained outbox，评分后原样再读核对。
每批是原controller零费dispatch及原member收费readout的两票据。
输出必须stopped、未ack、原bytes与原digest相符；输入走原registry.raw_input验证。
源参数/源码前后核；完整binding、票据、输出/目标原字和精确loss进入有界记录。
capture不扫描registry，不restore/ack/dispatch，不执行模型或native。
双读/hash不能证明对恶意同UID写者的原子快照或真实历史认证；
scope明确historical_not_live_snapshot=True，不称当前live状态。
若输出已ack/丢失/身份不符就拒绝，不自动重跑decoder、换key或补造原件。
read_evidence只是声明记录与算术一致性门；真实使用须沿capture及保留的原owner/运行原件。
digest和Python私有字段不提供真实来源认证；普通synthetic记录不代表实际历史。

历史decoder费属于原历史run，不退款、不搬到新owner作信用。
capture、评分、来源核验都用同一caller Work；原四轴tariff没有给这些主机工作定价。
完整decoder真质量不能免费前移给旧H36在线决策。
真正prepaid online仍需先付decoder/评分费用、绑定信息集和余预算，本版明确不支持。
不报告在线经济收益，也不把离线oracle优势写成自然模型提升。

## 5. 新 run 与原 owner

create先核完整质量/来源/图，再调用原owner.create_run；
new_run不得等于历史source_run，已存在run由原owner拒绝。
全五成员共同绑定新objective/source/quality/graph，原旧run不迁移。
保留原controller storage schema，新增profile、用途、source generation与完整质量JSON。
setup/step/close继承原代码；cleanup只替换terminal debit。
原预约、pending、complete_batch、outbox、ack和失败不退款不改。
I/S wrapper调用原NeuralAdapter；原model/state/quotation不变。
初始化核实际target原字；readout后、原complete_batch前核实际output原字。
若输出不符或deadline失败，原JointForward.fail_batch保留已收费失败，无替代输出或免费重试。
text/video原adapter不改。restore沿完整五binding做原epoch fencing，
复用plan与质量；只重算保存F32标量/核加载参数元数据，raw/forward/native均不重读或重跑。
外部重新加载weights的成本仍由Runtime另外记录，不称零成本。

## 6. 完整 continuation 接缝

build复用2478状态、7844 service、2415 TAIL、37层及原合法顺序；
更新所有terminal，保留原fee/edge/state-map，重新绑定完整新上下文。
原NativeRunner针对新完整图一次求解；plan、stdin和setup receipt留在原owner协议。
complete_plan_record导出完整原表及当前owner frontiers，严格标
ORIGINAL_BINARY64_CODEC_NOT_P256；不造P256 ActionValue或Rust authority。
原ACTION为最优孩子backup，不是任意固定continuation的Q值。
选定完整policy和根包络沿原表保留；TAIL只表示吸收WAIT。
已等待后宏起点与当前剩余时长不同，因此current_state_value=None；
不将原宏初值冒充任意时刻replan值，不将单步gap当完整策略regret。
新P256固定-family producer仍是下游缺口，不能靠类型改名闭合。

## 7. 验证边界

INTERFACE_AND_VALIDATION_V1_ZH.md列调用、容量、Work及有限原数据设计。
普通12方法只检整数/record，不mock Torch/owner，不代替真实capture/H36。
38件原依赖完整保留；新8生产源各<500行，每源读取≤65536B。
source generation覆盖新8件，basis generation核26个原模块。
本包实际计数全0；源码身份、范围证明和原资格均不自动证明新集成实际通过。
