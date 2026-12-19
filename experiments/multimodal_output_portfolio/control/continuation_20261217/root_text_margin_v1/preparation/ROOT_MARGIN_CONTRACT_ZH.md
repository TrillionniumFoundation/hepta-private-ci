# 固定训练根文本 margin 修正：四臂后继 V1
状态：仅源码与普通请求准备；本 agent 未执行候选、AST/import、H 或 ref。旧 A+B 九源、实际 hold及失败原件全部保留。
## 1. 原结果与唯一新提案
A+B verification a4bd652b738bf9d422a9ab3c5211ad55246b3dc2：16个CE门全通过、12个gated全hold、16个文本μ增量精确0、incomplete全0；三个gated各自四次候选SHA重复。22项纯JSON核在d74ccbf782f56dd431fec2fd0cb47c357212bef0，不代替490原件全接收或外部全媒体重评分。
EOS初始化bias0.5与首EOS禁用后单字符退化机制相符，但它不是实际合法gap测量。soft CE下降不保证离散argmax跨界；hold后同参数的确定性提案不会累积未接受更新。
保原soft_partition、全参数梯度、名义STEP=1/8及原clip步骤，在所得soft候选后进行一次head0修正。四臂四轮、static/factorized区别、同8train/8eval、原实际CE∧四质量门全部保留。
修正只用8个train root在soft更新后的h，innovation=0；eval及其target不参与。实际forward与codec不接target或ID。监督插值可能只记住固定训练锚，不据此声称语义生成或总体泛化。
25个活跃槽各有1..8行Z=[h,1]、17列；固定文本长度10,14,13,9,24,21,13,11，含EOS共123锚、22009合法竞争不等式。
每槽T的目标token为2γ，其余256类为0，γ=2^-8。固定CPU float64、gelsd、rcond=2^-40，求ΔΘᵀ=lstsq(Z,T−ZΘ_softᵀ)，一槽一次；记录实际rank、奇异值和显式重算残差。
## 2. 等式、半径与真正字节条件
这比margin不等式更强。精确一致系统的伪逆解具有等式最小范数性质；F64求解与F32转换不被称为精确最小值，也不是margin不等式QP的全局最小解。代码要求满行秩，是固定保守准入，不把拒绝称不等式无解。
R=8是新算法参数；全部25槽暂存，不逐槽安装，不clamp、增R、降γ、换solver或重试。正常rank/finite/box/radius/margin失败返回未修改的soft候选并记录；lstsq抛错、残差非finite及共享deadline异常直接由原外层失败处理。
F32原word按整数单位2^-149精确转换：subnormal为有符号mantissa，normal为有符号((2^23+mantissa)<<(exp−1))，exp255拒绝。实际head完整64×257必须finite。
25槽的109225个F32权重/偏置词，逐项对soft候选求整数差，其合并平方和≤64×2^298；其余text槽逐张量相同，全部参数仍在[-4,4]。这认证合并R8，不是每槽各8。原soft浮点舍入不在此证书中，不声称总位移精确≤65/8。
每个目标前缀对全部合法竞争者的整数差须≥2^141；再调用原target-free UTF8 tokens→emit→decode，实际payload须逐字等目标。8根全过才返回完整trial；非text参数及根h须与soft候选相同。
仅保存root/head SHA、实际payload、最小整数margin、每槽SVD诊断和编辑范数整数。未保存h、全logits或soft checkpoint；外部不能仅凭这些记录独立重算max competitor或该半径，不把原生产者自检冒为外部重放。
## 3. 原接受门与条件结论
根text在73规范路径中被43条保留：root STOP 1、首非text后STOP 3×2、两次非text 3×2×3×2。8根实际target完全匹配时，新text μ≥43/73；当前旧μ=0时可推出text严格增益。不能把根证书外推±1/反馈h、其余三模态或CE；后续旧text>0时也不自动保证继续改善。
static状态不读输出反馈，给定soft候选后的纯text修正不改numeric heads或policy。这个限定与原first-soft实际证据可形成条件推论，不能省略下一次完整树和严格门。每轮三gated仍要求CE和四个μ严格增益的交集；ungated仍无条件commit并完整报告两门。
初始state、全部encoder bank、target、score/fee、合法菜单、FAIL概率、严格interval、oracle、eval分割与128代表媒体选择均不改。所有global/population/deployment负断言保留。
## 4. 工作量、时钟与输出
原固定工作仍224树、17024树head/byte decode、2016policy、16352leaf、28strict、4oracle、17checkpoint。新增16次修正×25=400个小F64 solves，A≤8×17，B≤8×257；额外initial/head/decode各128..256，成功总输出head/decode17152..17280。额外合法整数比较≤704288，整head finite词≤4210688，编辑词对≤1747600。
每个lstsq及整个repair记录CPU/wall F64 bits，它们是worker总成本子集，绝不再相加。所有checkpoint回调沿原out.check，不重置时钟；异常中途调用无法由已返回diagnostic重建，失败记录不伪造准确调用数。
原normal H600s/1GiB/CPU100/nice15、父START+576共享子窗、CPU480/481、清理2秒、FSIZE4MiB及继承限制不提高。有限矩阵与循环计数不是LAPACK native内存或时限通过证明。
原485 child+5parent=490、所有路径及per-file cap、96MiB总量和512KiB parent reserve不变；静态cap100104332+524288=100628620，余34676B。无新输出文件。
proposal仍≤32768。PROPOSAL_JSON_CAP_PROJECTION把相斥成功/失败字段一起计入、两组各8个最长63-byte payload、90位margin整数和100位范数整数、全部原梯度字段，compact上界25815B，余6953B。它是明确过近似，不是实际测量。其他旧单件/总门照常拒绝超限。
## 5. 新身份、物化与接收
独立TASK=/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-root-margin-20261218-v1，独立schema/key/run_01。只改变model、worker、父门对新diagnostic的验收以及来源身份；codec1e6ede、treea7a224、coree51a、admission51318、phaseb6e6原字保持。
父门完整核485原件、原decision交集，再逐16份proposal核固定solver/123锚/25槽/对应checkpoint、全部诊断形状与reported证书/计数，并核总计400solves。它不是从未保存soft参数恢复半径的外部计算；普通H终态及完整原件验收仍由ROOT。
复用已审18项纯数据materializer，仅十个新TASK路径改变，payload换新九source+RUN；八外部origin保原字，第九runtime_installation仍原位置只读。source/RUN目录不使用native CAS旁侧文件，不删除历史锁或放宽exact namespace。
RUN仅新schema/task_root，原真实P/E/ROOT reception、39包安装与来源原件全部不变。生产者codec7f2与新训练codec1e6ede角色分开，不替换encoder输入来源。
正常materializer 60s/128MiB/1CPU/nice15、内部50s、stdin≤1MiB/18文件总≤512KiB沿旧。主请求仍一次ROOT正常600s，实际job/终态/接受数/repair数/成本均null；不自动下一实验。
## 6. 主源与复核
PyTorch 2.14官方API明确CPU gelsd与固定rcond的有效秩规则：https://docs.pytorch.org/docs/2.14/generated/torch.linalg.lstsq.html 。不依赖未固定的默认driver/rcond；文档不替代这次实际数值或预算。
数学同行草案701978c222745ccabfda927453727aeccae6357f提供等式/不等式、F32证书与43/73的独立限定；最终实现peer另附。所有新源与精确正反delta均由Git原字保全，不修改旧实验。
