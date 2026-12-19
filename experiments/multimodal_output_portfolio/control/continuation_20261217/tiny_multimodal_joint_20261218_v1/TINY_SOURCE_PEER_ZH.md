# Tiny 四模态字节反馈与共享 NDU：最终源码独立静审

结论：**PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED**。已全文审读最终 471 行科学源、67 行协议、304 行 owner 与五字段 RUN；发现并闭合一处负结果下界错误。当前没有剩余的本范围静态阻断。该结论不表示媒体生成、采样、训练、正常 Colab 准入或收件已经执行。

## 1. 精确审阅对象

| 对象 | Git blob | UTF-8 字节数 | SHA256 |
|---|---|---:|---|
| tiny_multimodal_train.py | ef2825b44be0c48e5c85f189b65eff50343c4681 | 26685 | eed469698c80ae5beef2f4583de94e1b3fcde0168642bfffdacb5d3488eb047e |
| 冻结协议 | 75bb435be3ea4cb880c06a85259b8f5ae6314a59 | 7599 | 84edcbfd9854ee97c88a7f8b93d8ea2eef7259fac74afa9bc9d0949de52ef8ca |
| 独立 tiny owner | 1294098a176312d49695731b12b8a2bf8014e038 | 14423 | 292f1cc5cae9ed40cc289cdd2ec9d8c09579d2f2ee25c641ae23c1c3b710f32a |
| RUN | c7a10ca718f177cb9db0098da18c2338cb0732a5 | 352 | 1a8fce445db3dcd348b516870ce245f4cbc885d76bfed6f1515a4051229c0f71 |

科学源初稿 2f6f1fea99282fc53f739023f8aec1bf482e77f8 的 470 行亦已完整读取。最终版只将原一行净 CE 下界改为两行分段有理下界；精确文本重放与最终全文相等。owner 相对已审 cc07b85c8991b1d6e3c73b3cdd140f158fa5ea2a 的七块差分已独立生成并逐字重放；资源、清理、原身份核验、终态函数未改。原 controller peer a49d000aa5b155dec1ab4b0ff2cde097d95c4314 保留其旧绑定。
以下结论来自源码、协议与手工数学推导；只执行 UTF-8 哈希及源码文本比较，没有候选 AST、import、codec、PRNG、训练、模型、H 或 ref 操作。

## 2. 实际媒体与反馈时序

源码确实构造八份完整规范媒体：两个 UTF-8 文本、两个 32×32 RGB PNG、两个 16 kHz/1 秒 PCM16 WAV、两个 RIFF/DIB AVI（四帧、2 fps）。初始化解析包含 PNG CRC/结构/像素、WAV 参数/过零率、AVI 完整 header/index/frame 与红块位移；源内生成数据的解析特征严格核为 ±1。
FiniteCodec 在每次 emit 中复制完整 bytes；每次 receive 对完整 payload 计算 SHA256，并同时逐字比较已完整解析的原件，再返回该原件的 decoded bit。SHA 匹配不是唯一检查，且没有接受 latent coin 的 decoder 参数。
训练顺序是 emit1 → decode1 → 得到 y1 → 抽取 B → 由 y1 决定 command2 → emit2 → decode2 → 外部评分。policy 的 command2 只依赖收到的 y1 与 B；生成 coin1 虽在同一进程内存在，仅用于生成与随后身份断言，没有直接替代接收端的 y1。
M1、M2 也由收到的 bit 与对应 command 重新计算，再核到生成 coin。T 是固定 fixture 的 XOR；command1 由真实输入字节解码后求 XOR。编码器与 codec 是固定有限前端，不是训练出的自然感知模型。
发送与接收流分别增量哈希 event 编号、模态、长度及完整 payload；结束时比较流摘要、调用数与总字节数。这是进程内完整媒体 payload 链，不是每条轨迹都运行通用媒体 parser，也不是跨设备网络传输的实测。

## 3. 两参数联合目标与实际接受门

令 ω∈[5/8,3/4]、p∈[1/4,3/4]，固定 η=ln2。三枚条件独立理想 coin 为 M1、B、M2；实际外部 R=M1+1[B=M2]，因此 q=ωp+(1−ω)(1−p)、Z=(1−ω/2)(1−q/2)。源码 partition 与 gradient 均对应这个完整两阶段目标。
共享 ω 的 score 是 (M1+M2)/ω−(2−M1−M2)/(1−ω)，同时包括两次生成；p 的 score 是 B/p−(1−B)/(1−p)。计数索引 4M1+2B+M2 与八类枚举一致。以 W=2^(−R) 直接累计 Fraction 均值，没有自归一化风险梯度的随机分母。
在 (ω,p) 顺序下 Hessian 为 [[p−1/2, ω−5/4],[ω−5/4,0]]。其对称矩阵范数不超过最大绝对行和 7/8；源码使用 L=1 是有效保守界。|WSω|≤8、|WSp|≤4 与参数 box 一致。
候选为逐坐标投影 θ−g_hat，d 为实际投影位移。仅 m=−g_hat·d−(1/8)|dω|−(1/16)|dp|−||d||²/2>0 时选择提交。在坐标误差事件内，Taylor 上界直接给 Z_before−Z_after≥m>0；不需要把投影位移当无约束梯度步。
源码先完成全部采样并固定 proposal/selection，再调用真实解析 gradient、partition 作 audit。参数正式写回发生在本轮原件落盘后；这不使解析真值参与选择。若 audit 中误差事件成立却违反下降蕴含则失败；若事件不成立仍保存该事实，不据此改 seed 或追加样本。
完整研究接受与逐步门分开：最终要求两参数均改变、真 Z 降低、所有已接受步真下降，以及同最终 ω 的费用后比较下界>0。这个已知有限 law 的后验精确审计，不是自然任务泛化或重新抽取 validation。

## 4. 固定排程、概率假设和失败原件

四 seed 固定为 28001…28004，每轮 16 context×4 pair×1024=65536 条；总 262144 路径、786432 次已返回 randrange、524288 次 emit 与相同次数 receive，256 次初始 context decode。源码在每 cell、每轮与末尾均校验相应计数。
64 个 cell 是固定分层排程；完整媒体轨迹不是从随机 context 分布抽取的 IID 样本。在理想独立 coin 条件下，各 cell 的 (M1,B,M2)、R 与 WS law 同构；也可直接用独立非同分布 Hoeffding 及固定分层平均证明。当前轮参数可依赖过去，但每个条件尾界须依赖新一轮独立随机源。
单坐标界分别以范围宽 16、8 与 ε=1/8、1/16 得 2exp(−8)；两坐标四轮 union≤16exp(−8)<0.006。源码用 exp(8) 的有限正 Taylor 和给严格有理上界。固定 PRNG、不同 seed 或完整状态记录均不能证明真实 IID，报告已明确该限制。
每轮保留全部 64×8 模式计数、64 个首路径、seed、前后 PRNG 状态、proposal、score 表、实际误差和解析审计。rounds.jsonl 逐完整轮 flush/fsync；异常时 pending_round 保存已完成 cell 计数、当前未完路径阶段与异常时 RNG 状态。
没有保存 262144 条明文轨迹；流承诺不被表述为完整轨迹归档。Python 可捕获异常会尝试发布 pending 数据；硬终止、写盘失败或输出超限不保证最后的内存状态已落盘。保留已有原件并失败，不重放缺失部分。
同批未门控 candidate 的真 Z 单独保存；它不是一个独立运行的四轮“无门控训练”对照，源与协议均没有作此升级。

## 5. 同预算比较、反例与已修下界

源码在实际最终 ω 下分别计算当前反馈 Z、两种 static command2 的最佳 Z，以及完整反馈 a²（a=1−ω/2）。static 不接收 Y1；任何与 Y1 无关的 command2 随机混合不能优于两个端点中较小的 partition。比较保持相同生成器与两次生成次数；它不是相同实测 CPU 的对照实验。
单列的类内解析值 55/128、29/64、253/512、15/32、25/64 均核到其声明的 box 或固定参数：分别为联合共享类、static 优化 ω、ω 固定 5/8、p 固定 1/2、当前两阶段完整反馈菜单。它们不是五次附加训练。共享类至完整反馈仍有 log2(11/10) 的最优 CE 差，不能称完整反馈全局问题已由两参数训练解决。
ω=p=3/4、T=0 的真实联合输出概率是 (9,15,5,3)/32；在回报权重 (1/2,1/4,1/2,1) 下为 110/256。相同边缘独立重组给 (21,27,7,9)/64 与 119/256，跨过 static 的 116/256，确实错排。这只反驳丢弃该输出对依赖的 critic；不反驳正确条件分解，也不证明所有 factorized policy 劣等。
费用 κ=1/64 是事前逻辑模型规定，非由 CPU 拟合。在本反馈类中为常量，所以 base Z 的下降与费用后 CE 上升排序相同；static 的费用另声明为零。共同生成费若一致可抵消，不得把本例的 κ 当作已测量部署费用。
独审发现初稿净 CE 下界 1−r−κ（r=Z_feedback/Z_static）在 r>1 时无效。合法计数可产生此情况，故不能假设未观察到就不报告。最终严格修为 [r≤1 时 1−r，否则 2(1−r)]−κ：−ln r≥1−r，且 1/2<ln2<1，分正负两域后方向均正确。
该修正不改变正号接受规则或训练样本，只使负结果的声明也为真实下界。浮点 log2 仅诊断；实际接受使用 Fraction 有理式。整个初稿到最终稿的唯一科学源差分已精确重放。

## 6. 输出与时间边界

科学源检查每个 JSON≤256KiB、累计 round log≤256KiB、原件合计≤768KiB、ZIP≤1MiB。正常成功时只生成固定小集合；原件清单逐文件 SHA/size 进入 ZIP。8 个媒体实际 hash 尚未产生，审阅没有预造。
START 在标准库 import 后建立；科学检查/计时器 480 秒，发布另留 30 秒且最终检查 elapsed≤510。signal 对原生库调用并非严格实时抢占证明；外部原 profile timeout600 仍独立必要，不能将该源码静读称为真实资源准入通过。
resource.getrusage 在发布前采集，CPU/RSS 是该时点的进程观测；不把它当作已经覆盖发布尾部和云端总成本的全账。源只记录 rlimit，不抬高 AS/CPU/FSIZE，也不凭字段名宣称 cgroup 或硬内存保证。
最终输出若超限或发布失败，进程 exit 非零；可能已写出的 summary 中 complete 字段须连同最后进程状态、receipt 和 owner 收件状态解释。实际全包是否落在原限额与是否完成仍需唯一运行，不以本审查预测通过。

## 7. Owner 与 RUN 的窄接线复核

owner 明确固定新 science SHA，RUN 的 source_bytes/SHA 与上述原字匹配；只允许源码初始化的独立 tiny 研究，没有输入模型/权重引用。旧大模型 guard 与其阻断状态没有被修改，也没有把新研究说成原大模型已准入。
七块逆差仅为说明、schema、artifact 名、固定 science pin 与独立任务 admission；sha_file/save/group_absent/cleanup/phase/record/terminal 七函数逐字未变。完整 304 行亦已审读。
仍通过普通 CLI plan→唯一 execute；不确定终态只对同 request ID 最多两次 inspect。terminal 需原 adapter job、stopped 标志及一致 outcome；终态后立即 collect。plan/collect timeout 或非零不作为成功，不重发 execute。
每个 CLI 子进程独立组，2 秒共享 TERM/KILL/reap 清理；不将本地 CLI 组消失当远端任务已经停止。unknown 保持未闭合，而不是换 ID 重放。
收件核两个指定 artifacts、完整双日志、路径、size、SHA 与 terminal manifest；把 artifacts、两日志及原 collect JSON 合计到 2MiB。这个 cap 不声称覆盖 owner 所有阶段的目录总量。已存在原件不因超限被删掉。
owner 的 synthetic_mechanism_gate_passed 始终 false；transport exit0 只代表其收件/释放流程，不能由 caller 字段变成业务通过。协议要求随后独立解释原 science 原件。
2100 秒是命令窗口；owner 明写 strict_final_publication_within_2100_proved=false。正常 provider/CLI 可用性、完整外层执行与释放结果仍待真实观察。

## 8. 最终解释范围

该候选检验固定有限生成 law 的共享 ω 与历史反馈 p 联合改进，具有两件实际媒体 payload 的因果链和精确接受门。模态 pair、前端、评分与 η 固定；不学习 encoder、模态分配或 STOP，不检验自然媒体质量、基础模型、深层反向传播或全局神经网络最优。
完整执行失败、完成但 synthetic_mechanism_accepted=false、或接受门只 hold，都是须原样保留的合法结果。所有有限样本概率结论保留理想条件独立前提；实际 PRNG 运行及媒体原件须由后续唯一执行提供，本静审没有产生新的科学样本。
