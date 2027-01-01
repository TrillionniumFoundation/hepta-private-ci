# 当前 handoff 费用合同下的立即 STOP 严格支配
## 状态、用途与不可替代的前件

本附注是源码支持的条件证明，不是新模型运行、目标评价、风险计算或 H 求逆结果。它不改变 frozen handoff8 的八项机制菜单、两份生产源码、实际费用、两个 H target、共同父 setup 或任何已保存记录。原八路动作故意覆盖成功、拒绝与部分提交；它们不因此成为最优动作。

结论仅覆盖下述明确范围：

1. 固定同一完整 48 张量 checkpoint、已合法完成的父 image/speech 状态、确定性固定 mask/address、没有新增外生随机性。每动作一个原子，故原 F 的值是 Y，方差为 0。跨动作价格差不是同一随机 law 的方差。
2. 每个声明合法路径上的 guard、decoder 和费用结算均成功；失败的终值和成本没有在当前控制目标中定义，不能把失败自动当免费 STOP。有限剩余经济 tick，当前最多 2。
3. STOP 可在每个未失败状态使用；预算或 tick 用尽时强制 STOP。
4. 原 terminal 质量（额外费用之前）在完整共同盒 [-7/4,-1/4]。这是有界 decoder 输出和独立固定 target 范围所给的条件，不是此 port 读取了 target，也不是本资格已评价质量。
5. 十四类 work 的每单位声明单价均为 2^-20；不是实测硬件美元价格。当前生产 port 的所有成功 verify/STOP 检查实际执行，不能事后免除账单。
6. continue 的原时钟 r=-1/64，且固定显式 H target。两个 target 不能混名：
   SOURCE_COEFFICIENT_REAL_LIFT 的 a 是 binary64 1.02 的精确提升（word 3ff051eb851eb852）；
   PROFILE_PARAMETER_REAL_LIFT 的 a 是精确 1+delta*rho，其中 delta=1，rho 是原 binary64 .02 的提升。
   两者 b=delta*lift(.005)，都满足 b>=0、1<a<33/32、a-b>1。
7. 沿用已审费用位置：
   G(z)=terminal_quality(z)-terminal_guard_fee(z)，
   Q(z,a)=H^-1(V(child(z,a))-c(z,a)-1/64)，
   V(z)=max(G(z),max_a Q(z,a))。
   STOP 不额外通过 continue H。共同父编码/handoff/selector setup C_setup 在最外层按 H^-1(V(root)-C_setup) 计入，rate=0。

若改变 STOP、费用位置、H 时钟、动作集、质量尺度、噪声 law 或失败终值，须重新证明；本附注不覆盖这些改变。

## 一、把源码检查接到实际声明费用

完整参数字节数为 P_image=778368、P_speech=2804736，和为 3583104。

context_input_bank.py 的 _run 在已准入状态先后各调用一次 _check_parameters 与 _check_states；_check_parameters 扫描完整 24 张量；_check_states 扫描四个 width32 binary64 状态。_tensor_record 对每次扫描分别计 copied_bytes 和 integrity_read_bytes。

raw32_generation_handoff.py 的 verify_frozen 与 stop_outputs 都通过该 _run。它们自身没有 decoder/body 工作，成功路径也没有额外状态提交的字节收费。即使 stop_outputs 在 body 内先标 closed，_run 仍继续完成两个后核。因此对任一模态：

- copied_bytes = 2P+2048；
- integrity_read_bytes = 2P+2048；
- 该成功操作的总单位 = 4P+4096。

两模态的一次成功 STOP 或一轮双模态 verify 的费用恰为

S = [4(P_image+P_speech)+8192]/2^20
  = 14340608/1048576
  = 28009/2048。

这里把复制和 hash 读取作为合同中不同工作项相加收费；没有把它们错误称为唯一物理字节量。

memory_generation_live.py 的 tick_fixed 在选中动作执行之前、之后各对两 stream 调用 verify_frozen。即使 action 为 00，也仍执行这四次检查。额外 mask 费用为 (1/128,1/64,1/64,1/32)，body/decoder/其他动作工作费均非负。因此每个成功 continue：

c(z,a) >= 2S+1/128。

该不等式不依赖输出的实际好坏或地址，也不需要未见 target。任何额外外部收费只会增加此下界；若额外成本改变了 STOP 费用，则必须重新用新的 STOP 界接合。

## 二、严格支配证明

记

G_min=-S-7/4，
G_max=-S-1/4。

由质量盒及固定 STOP 费，有 G(z) in [G_min,G_max]。没有经济 tick 时 V=G，因此 V<=G_max。

归纳假设所有剩余 n-1 tick 的子节点 V<=G_max。任一继续动作的 RHS 满足

R = V(child)-c-1/64
  <= (-S-1/4)-(2S+1/128)-1/64
  = -3S-35/128。

对负数 v，logcosh(v)>=0，因此 H(v)>=a v。又 a<33/32、G_min<0，故

H(G_min) >= a G_min
         > -(33/32)(S+7/4)。

所以

H(G_min)-R
 > -33(S+7/4)/32 +3S+35/128
 = (63S-49)/32
 = 1664215/65536
 > 0。

H 严格递增，得到 Q(z,a)=H^-1(R)<G_min<=G(z)。每一个 continue 都严格劣于该状态实际 STOP，不是只劣于一个使用 target 的理想 STOP。于是 V(z)=G(z)<=G_max，归纳闭合。

结论适用于任何有限剩余 tick，并非只检查了当前两步的某一条轨迹。当前的 2-tick 树是其特例。共同 C_setup 通过同一个严格递增外层 H^-1，因此不改变动作排序；没有删除、重定价或重复计入父费用。

上式 1664215/65536 是 H 空间的严格余量，不冒称它是实际 Q 值差。若还需要 Q 空间的统一差界，可利用负域 H'<=a<33/32，得到 G_min-Q> (1664215/65536)/(33/32)。本附注不新增任何数值求逆。

## 三、部署信息与训练含义

立即 STOP 是一个不读取 target 的合法部署策略。条件质量盒成立时，上述证明用最好的可能后继质量给所有 continue 上界，所以不是 target-aware 事后 oracle。若目标/输出超出该盒，则结论不自动成立。

这项结论不否定真实 handoff 的工程价值。八路资格仍可检验：父原字恢复、完整 memory 地址实际消费、原两层 HCSN 与 decoder 调用、预算/时钟、另一模态不变、真实失败前缀及提交不确定性。它不能被称作 NDU 最优选择的收益证据；当前合约下最优部署恰好不做新生成。

同样，这不证明所有 NDU 多模态控制都只能 STOP。它精确定位当前试验目标：声明价格与逐动作完整检查工作相乘，超过整个可获得质量改善范围。通过原 inverse 扩域解决了“值能否定义”，并没有解决“继续生成是否有经济激励”。

在同一固定 checkpoint 下立即 STOP 最优，不等于共享 checkpoint 的训练完全没有作用：父 encoder/decoder 产出的初值质量仍可能随参数变化。不过当前动作控制没有从继续生成获得收益，不能把这种训练效果写成多步最优生成或风险分散。

## 四、原叙述勘误与下一闭合义务

handoff V2 THEORY 原句“质量/费用/STOP控制仍非平凡”对于此冻结价格与质量盒过强。准确替代为：

“该接口保留质量、费用与 STOP 的完整控制语义；在本次冻结工作单价和完整质量盒下，立即 STOP 可被证明严格支配所有继续动作。首次八路资格验证物理接口及失败证据，不验证非平凡最优控制或模型收益。”

原 V2 及原句保留，不覆盖历史证据。两生产模块不变。接下来若希望获得非退化的实际输出控制，必须先说明真实业务效用尺度、实际硬件/时延/存储成本含义，以及可由新生命周期真实减少的重复生产工作。不能仅调低单位价格、删掉现有 guard 的费用、隐藏规划/保存工作或挑出一次更好的输出。

对未来不可变模型/单 owner 后继，只有在新源码确实移除重复工作、且原来检查所维护的不变量由明确的新所有权与不可变前件接替之后，才可以按实际新工作记账。当前候选的 guard 与费用全部保持。

## 五、源码身份与非执行范围

- raw32_generation_handoff.py：Git cfddb0ffdf8b4eb775a2684c95411c9b856dff7e，30362 B，SHA256 ce8493492d5660025d18465dae7570989d1dd14319e4bcfb9d2099eaf34bdf77。
- memory_generation_live.py：Git b2b74e785c9afce0d4b008626a17c2cfd073e2ce，11714 B，SHA256 10aa78b6110b80e0d9a8545aa5dae6e767eedf731cae681278de088c99e3ee8c。
- 完整 handoff8 PREBIND 42 件包：4a85dd65f9f7a96eb7398652ed5d693dd2f93cf9，625583 B，SHA256 2520fa4483e54caf446a78a6cacc8507328ea5f38094b0705fbb7b054b560cdd。该包完整保留原 context_input_bank.py、独立费用公式及所有 runtime 原件。
- 原严格负 H 数学与费用位置来自已冻结 negative-H 主稿；本附注只用全实数单调性、logcosh>=0 与精确系数界，没有新 H/F/sqrt/isqrt 计算。
- 本附注的检查仅为原源码阅读、纸面代数和保存文本封装；没有 Torch、模型、provider、AST、运行 owner 或普通 ref 修改。
