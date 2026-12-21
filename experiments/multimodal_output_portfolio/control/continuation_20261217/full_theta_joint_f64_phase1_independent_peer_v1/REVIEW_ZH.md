# Fresh joint F64 Phase-I：独立源码、数学及执行合同审阅

审阅者：T（/root/torch_finalize_v3）。本件为静态独立审阅；没有运行、import、AST、compile、模型、VJP、范数、LP、codec、cold、H 或 Git ref 操作。ROOT 唯一负责实际派发与结果接收。作者包固定为 76dcdf10df3b5835b7cc7aab01128d1b21c402bf，24 payload / 539539 B。

## 结论与准入范围

最终生产者四源、具体 INPUT/PROCESS、METHOD/WORK/菜单、ROOT 直接 H carrier 补充，以及独立 cold 全代码和尚未绑定的模板，未发现阻止这一固定实验的静态功能或数学错误。结论允许 ROOT 在其已核载体与原件前提下执行这一份新生产者请求；不等于预测完成、原96κ通过、θF存在、模型导数全域正确、全局NDU优化或部署完成。

最终生产者 d6e2e208ac4546c4e54ae36804c974d55c843891 / 124429 B；INPUT 00248b393cd6de4e708762f16011c72934ed8c88 / 28583 B；PROCESS bce5b578a62048b0930114550556750ff26cdaaa。ROOT amendment 5047bf7dc9cd062342a4dd4a1d93d258393b2e95 显式替换旧 PROCESS 的 systemd-run 外层为单一直接 H job；应使用此补充的载体，不能将两个外层同时派发。补充没有改变科学源、菜单、原κ、时间或共同父子CPU限额。

独立冷验 9794b4fa68251ce25cd5323195df529e18f5e46f / 73237 B 的静态审阅完成，但其 INPUT/PROCESS 仍是缺真实 producer terminal/result/manifest 的模板。该模板现在不能执行。生产者和冷验本身的 thetaF_label 均保持 null；任何后续 θF 认定仍需 ROOT 完整实际接收。

## 1. 阅读证据与修订边界

完整阅读 proxy 196行、norm 563行、LP child 778行、最终 coordinator 1887内容行。最初 coordinator461–690的输出被截断，已撤销这段信用并重新分段读完；没有将截断输出算作全文。coordinator 的最后版本相对已读 b87c3c3d 仅一行 COUNTS.get('exact_quality_rows',0)，独立文本替换复核完全一致；INPUT恰相应三个source身份字段改变。

冷验全部新增与入口/准入正文直接阅读；235–751的10个函数逐个从最终生产者提取全文、独立字节比较相等后继承已完成语义审阅。记录每段源位置与完整SHA，不只采用作者 COLD_REUSE_MAP 布尔值。此“独立”指不同进程的完整重新计算，不是不同数学算法实现。

所有24 payload逐件完整Git读回，bytes/SHA256/Git blob一致；独立242项纯metadata检查正常，包括所有绑定、菜单/预算对应、cold函数正文、最终INPUT字段差异及有限模块级名称清单。它们不是科学、Rust或数值测试。完整新源的语义阅读单独成立。没有把作者69项或文本正则当成AST/运行证明。

## 2. 从同一真实锚到48条完整F64梯度

原半径原点677d与当前锚d082严格分离。当前锚的79/96及thetaF=null来自已正常接收的前驱身份；coordinator894–1162逐行核旧96坐标、旧filter原点0f54、当前d082及原θ0关系，而非以文件名推断。旧原件不重放、不改判。

proxy.collect_native_gradients在每个context只建一次quality图，同次前向返回detached references，随后固定6个标量执行6次native VJP。8图合计48行，全部16块每行827123个F64词，完整317615232B先保存再mask；结构性None显式保存全零块，不能以缺数据填充。没有把独立JVP、旧F32导出、旧native或旧Gram代替新VJP。768次块dtype/shape/device断言和逐行finite门有具体调用链。

原F32 primal不因反向升级而换模型：8个新quality容器各3647856B/212段，必须与已正常接收的相同d082原容器完整SHA相等。原13个F32偏置方向失败和接收器v2名称遮蔽失败保留；此前216/960/24与v3接收通过只属于已发生的固定功能范围，不能证明全部新48梯度。

coordinator658–698核8个root和跨context child的literal完整分组。固定half的7个child类是当前锚准入条件；候选由实际codec重新构建root/child集合，不能把当前alias扩展到未来任意θ。fine64行复用continuous提案梯度、legacy采用qH(anchor)+qC(θ)−qC(anchor)，均明确为连续代理；它们不是硬Hamilton、codec、Q32或F32机器函数的导数。

## 3. F64投影、精确norm与原θ0球的纸面界

mask先于归一化、headroom及norm；四块共291920词被冻结，其余535203词可动。归一化使用整数指数e∈[-1074,1024]，不构造会溢出的2^1024。实际u=RNE64(ldexp(g,-e))、v=RNE64(h*u)中的非零到零分别记录；原g完整保留，因此不会暗称该基底等于无舍入的原始梯度。

对|v|≤1，subnormal的bucket为0，normal的bucket=exponent_bits−1，因此|v|=M·2^(bucket−1074)，bucket∈[0,1022]。18/18/17位拆分产生5个非负整数系数，每项小于2^37；P<2^20，任何桶部分和小于2^57。一次5×1023 int64 scatter无整数溢出的纸面条件成立。保存的Q满足sum(v²)=Q/2^2148；Q精确描述represented v，不能称它已独立重算实际舍入后的B或神经VJP范数。

k=0..20取最小满足Q/2^2148≤rho²·2^(2k)。rho≥2^-10、sqrt(P)<2^10，故该固定范围足够；零列单列k0。缩放到subnormal区的实际B与理想2^-k v逐词误差≤2^-1075，前提是这里已声明的IEEE RNE/gradual-underflow路径。固定8个13词fixture检验实际实现边界，但T未执行它们，也未把公开Torch源码等同于已安装二进制证明。

原接收参数距离计算n=ceil(1024 sqrt(d²))，rho=(127−n)/1024；n≥127只说明此固定余量方法无正步长，不证明原问题不可行。exact represented coefficient L1≤1给理想方向norm≤rho。48项独立F64乘加、二次幂λ和F32锚加法在有限幅度下的误差由2^-40/词保守覆盖；最终box投影不增加到盒内参考的距离，F32 RNE在[-4,4]的误差≤2^-23。因此
n/1024 + rho + sqrt(P)(2^-40+2^-23) < 1/8。
1/1024余量足够。这个界仍不能替代三个实际完整F32 checkpoint对原θ0的精确平方距离门。

最终保护块不执行add-zero，直接核并复制θ0原字，包括−0；实际free块执行独立F64乘、加、box、RNE32。全16块与box、3个actual L2检查在freeze_endpoints与cold_parameter_receipt有明确代码。

## 4. 全新2304矩阵与有限LP

48条保存F64梯度按202个4096词块（末3827）完整流式重建同一B，全部48×48 G^T B新算、逐文件SHA复核。这里的F64收缩是近似算术；子LP的有理证书只针对已保存represented A，不证明实数神经Jacobian或浮点dot误差。

原96 signed d=κ−Q(anchor)全部保留：text零梯度行、fine代理行、legacy代理行都在原坐标。只有dbar≤−||Arow||∞的负冗余行在数值solver槽置零；原科学行仍保存、exact验算，不删A=0且d>0行。没有重新添加全96 Q≥Q0硬门。

唯一HiGHS-ds采用195×97、γ=ceil2(tbar0)、正dyadic行缩放，固定4秒/10000iter/一线程/原1e−10容差和small_matrix_value1e−12。全部18915项的小系数清单保留；Python warning不能证明C++没有删项。status0仅提供数值候选。

cleanup非负parts按exact总和归一、各比例向下F64舍入；c=u+−u−之后再次exact Fraction核L1≤1。边界正负差的舍入没有绕过此门。原单位dual权重由非正marginal经正行除数还原，再exact归一；γ在目标与质量单位转换中抵消，无遗漏额外γ。exact d与dbar的primal/gap分开。正下界只限制当前48列代理族。

父进程重新做全部96×48=4608个原单位primal乘积并核两个flag，与子进程完整原件一致。两个flag即使false，仍运行全部三个真实端点；没有系数时保存LP无候选事实，并不能伪造零方向完成正常端点菜单。

## 5. 真实三端点与选择语义

coordinator1699–1759先冻结三个checkpoint，再固定λ=1、1/2、1/4各跑完整8context。共24树、1824个head/emit/decode/feedback/quality、216policy、192advance、24initial；每个θ独立重建共享public字典。所有288质量位置保留为实际有理值或显式unavailable，不能以None→0补门，也不能因proxy失败跳过候选。

最后的一行get(...,0)恰修复all-law-unavailable时不存在计数键导致的KeyError。它不会令不可用law通过，因为quality_status要求全部96可用，filter对None返回false，scientific gate同时要求完整domain/text/action/norm/protection。完整负结果可以正常；资源、构图或IO异常则保留不完整前缀。

H/S固定filter与排序不变：H不增且H减少1/16或S减少Hbar/16，按(H,S,实际原点norm²,固定λ序)。Q0非退只报告；NDU不参与恢复选步，eval和目标训练臂均0。CELL_EXIT/PARTITION_CHANGED单独记录，不冒称局部线性模型仍全域适用。原κ仍是原32阈值在3laws下的96要求。

producer的selected_common_feasible_label_pending_cold只能是原固定选择后实际全部门通过的点；thetaF始终null。局部恢复、原global NDU目标与未来同θF公平训练仍是不同层次，没有用H/S结果代替NDU目标训练。

## 6. 父子共同资源与ROOT carrier

原工作180CPU/240wall、出版189CPU/250wall、RLIMIT189/190、service255s、CPU5/100%/1GiB/swap0/nice15不变。source guard取自身+已回收子CPU与唯一实际cgroup累计usage的最大值，组usage不减去bootstrap或LP入口值；child运行中也计入。quota和RLIMIT不能被表述成一个独立的内核“父子总CPU189秒”硬门；共同累计上限由显式guard观察，单核quota/CPU限额/service外层分别补充约束。

isolated_lp只有一次Popen；先要求尚余17CPU/27wall，child15CPU/25wall不是另赠额度。child核相同cgroup/affinity；父在poll及终态后核每条log≤1MiB，wait/异常终止后完整收入真实child前缀和exit。没有已知terminal不能继续compose。8个正常LP文件逐一完整manifest/bytes绑定；退出0本身不等于数值候选或exact成功。

ROOT bootstrap425dc505完整全文审阅：核最终两pin与所有源，要求新actual_one及ROOT_BOOTSTRAP不存在；从本PID /proc/self/cgroup解析自身新H unit；只对该unit正常systemctl set-property收紧swap0/RuntimeMax255；实际回读memory/swap/quota、固定本PID CPU5/nice15后exec相同源。它不创建另一个科学service，不改历史unit，不设HOME/home/CODEX_HOME，不增加模型/LP菜单。一次systemctl属于科学入口前载体并计共同cgroup。直接H outer270、1GiB替代旧systemd-run外层128MiB，是明示载体调整；不是把旧128MiB外层原样冒称仍在使用。最终实际request和终态仍由ROOT负责。

本轮output帽从旧256MiB明示变为512MiB，因为48F64本身317615232B；单件8MiB，另8个forward29182848B。四遍完整native读1270460928B。没有假称字节预算未变或保证在原时间内完成。215个inclusive scopes/430边界/432snapshots只作观察，SELF RSS不等于共同cgroup峰值。

## 7. 独立冷验的覆盖与仍缺的实际绑定

cold固定全部三个checkpoint，而非只重验高分点。新进程重新读取F32/layout，逐词finite/box、原θ0精确norm、四保护块原字；24完整TREE/CALLS/76媒体ZIP逐字相等，三份整个assessment/structure/endpoint/decision JSON也必须相等。算法函数与producer相同且固定helper原字，因此它认证清洁重建和字节确定性，不能称不同算法的独立数学证明。

冷验不import joint/proxy/normkernel/LP，不读317MB native，不生成新候选，不重算D或cleanup。它保留两proxy flag而不作实际gate。完整cold正常也可能是partial/negative；common_feasible_label_after_cold_pending_ROOT不自动写thetaF。

独立预算90CPU/140wall、99CPU/150wall、1GiB、256MiB/1024次instrumented reads及128MiB输出。另bank helper完整两遍3579054B明确列出，不把动态库loader IO冒称全部已逐字计量。固定时间是验收上限，不是T实测性能。冷验失败保留原件与非零状态，不回写producer的历史正常或负结果。

模板只允许11个明确身份字段：complete标志、唯一job、三个原件的bytes/SHA/Git。producer INPUT固定最终5322cc79…，实际terminal采用原native JSON而非伪wrapper；具体cold INPUT全字节冻结后才替换PROCESS两个SHA占位。此时无真实新producer终态，不得填写或运行。

## 8. 保留边界

当前证明/静态代码没有闭合：17个原κ不足、原问题是否存在θ0球内共同可行点、全48神经VJP的独立逐词真值、2304 F64 dot的严格误差、方向到实际codec/Hamilton质量的全局保证、encoder训练、HIA接线或目标训练臂。旧UNKNOWN原请求不可重放；已正常前驱及旧13失败各属自身身份。本次审阅也没有执行任何生产者或冷验。

ROOT应按实际原件报告complete/partial/incomplete及资源结果，然后完成固定冷验和相应数据接收。不能因为静态未见阻断而预先宣称κ或θF已成功。
