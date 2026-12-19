# Tiny 四模态联合训练：首跑原件独立接收与算术复核

结论：**完整收件与精确算术复核通过，原 finite synthetic_mechanism_accepted=true 可由归档原件独立复现。** 原自然模型与 foundation 接受项保持 false。这是本次已知有限 law 的实跑结果，不是自然多模态训练或总体泛化结论。

## 1. 实际复核范围

只读 verifier 首次执行即 exit0，没有失败 reader 或修改后重试。科学源未被 import、compile、exec；没有 RNG 重放、媒体 emit、模型 forward、训练、H 或 ref 操作。只运行独立文件读取、八份有限格式解析与精确 Fraction 算术。

reader 科学依赖是 source ef2825b44be0c48e5c85f189b65eff50343c4681；自己的 checker 为 444d3df6b836339a834ede77374b37c23aad284f，媒体 helper 为 52fcb1df6021ae1d57bb774bd221d128eec817c1，单次纯文件监督为 256a6fe2e609d77ff0c16909172de948f29c4e5e。所有代码在执行前 create_blob/原字读回，执行后 SHA 相同。

原 bundle 274385B，SHA256 3f8a351a2f79cdd748503f461429ca27f46a61ade414d5c7e780dcadd528e223；worker receipt 301B；原 collect JSON 8636B；stdout 73B、stderr 0B。此五项合计283395B，与 owner 口径一致，小于2MiB。科学源另计26685B。

ZIP 恰13个预定普通成员，12件原文件合计271839B。逐成员 CRC、长度、SHA、清单和全部媒体结构/像素/PCM/frame 内容均通过；没有从 archive 提取执行任何代码。六输入读取结束时逐字不变。

收件结果保留原 request ndu-tiny-four-media-joint-20261218-v1、adapter job 730eeadf-3a29-442d-9d6c-552cd62875e3、固定 intent 摘要、terminal succeeded/stopped、COLLECTED/released 及完整双日志。另只读 owner status/phase 摘要确认一次 execute、一次 collect、三个本地阶段均0退出/reaped/group absent；原 owner 的 synthetic_mechanism_gate_passed=false 仍保留，不能倒改成此次独立验收的结论。

## 2. 由计数独立重算的训练结果

四轮64个固定 cell，各1024条、各八类整数计数，全部闭合。从 count moments 重新计算两参数 score 梯度、box 投影、误差门、hold/commit；再独立枚举八条 coin 路径的概率多项式，重算真梯度、真 Z 与原 after-selection 审计。

| 轮 | 更新前 (ω,p) | 更新后 (ω,p) | 门结果 | 真 partition 下降 |
|---|---|---|---|---|
| 0 | (5/8,1/2) | (3/4,76137/131072) | accept | 249613/4194304 |
| 1 | (3/4,76137/131072) | (3/4,409628476254983/548219924643840) | accept | 86954993/3346068876 |
| 2 | 上行末参数 | (3/4,3/4) | accept | 1536467227897/3508607517720576 |
| 3 | (3/4,3/4) | (3/4,3/4) | hold，margin=0 | 0 |

四轮原坐标误差事件都确实成立；三个接受步 margin 均严格正，真实下降均不小于相应 margin。这里的“真值”指已声明的理想有限概率 law，不把固定 PRNG 程序另称为该概率测度的精确实现。完整大整数 margin、每轮总计数及 line SHA 保留在 reception_review.json，未用浮点近似改判号。所有原 proposal、score 表、audit 副本与重新计算值逐字段一致。

起点 Z=33/64，终点 Z=55/128，累计下降11/128；相同反馈固定费用下 CE 增加 log2(6/5)。终点恰是既有两个参数 box 的解析最优角点。这不等于完整历史反馈策略类的最优，也不构成自然大模型最优证明。

## 3. 同一最终生成器的比较

ω=3/4 固定时，两个 static command2 候选的 partition 为31/64与29/64，因此最佳 static 是29/64。实际反馈为55/128；完整反馈菜单在同ω下为25/64。

反馈逻辑费κ=1/64、static逻辑费0后，严格有理净CE下界为
1−(55/128)/(29/64)−1/64 = 67/1856 > 0。
这约为0.03610；原 log2 点值诊断约0.0609962816被原样引用，reader没有把 libm 点值当作严格区间。费用是冻结模型中的逻辑价，不是CPU或云费用。

共享类仍距完整反馈菜单 log2(11/10) 的CE差。关于错误独立边缘 critic 的反例，原联合四格重新由八路径积分为(9,15,5,3)/32，真Z=110/256；相同边缘独立重组为119/256，确实错误排到static116/256之后。它不反驳正确条件分解，也不是另一条 factorized 训练轨迹。

## 4. 生成与统计证据的边界

原计数支持262144条路径、786432次已返回公开 randrange、524288次emit与同数receive；256个归档首路径均核到原媒体hash、命令和reward。由每个cell模式计数及真实文件长度，可精确重算5871566777个累计本地payload字节，与收/发记录一致。

这不是5.87GB原始轨迹明文或网络传输的独立归档。只核发送/接收摘要相等和累计receipt链，没有由聚合计数重建完整事件顺序或重新计算完整stream SHA。全部 MT state 的结构、word范围与自哈希核过，但没有从seed重演随机过程。

64个 context/pair 采用固定分层排程，不能称为随机context的自然IID媒体轨迹。理论16exp(−8)<0.006继续依赖理想条件独立coin/固定分层平均合同；本次PRNG记录不证明这些条件。特定已知有限law下，实际四轮误差事件和收益则已逐项精确核到。

## 5. 成本与只读复核的实际执行

原 worker 的发布前观测为 CPU54.849714s、elapsed55.092880809s、max RSS109805568B；它们已核数值类型、加和与Linux单位，未扩展成完整云端成本。原报告中 Linux CPU/AS rlimit 均为无限，FSIZE为33554432B；不能把legacy profile的32m误称为内存硬上限。没有GPU计算使用证明。

原 owner 的 elapsed 为198.272983229s；它覆盖不同生命周期，不能与worker CPU混成同一种成本，也不能把固定κ替换成实测成本而维持原比较不变。

只读复核自身实际：子CPU0.327531s，监督wall0.385684162s，子峰值RSS16908288B；源前后不变、leader reaped、进程组已消失。child限额实际记录为单核[0]、nice15、CPU8/9s、AS128MiB、FSIZE256KiB、CORE0。监督总命令/资源原件另存，未执行任何科学过程。

reception_review.json 为6476B，SHA256 176ab047c5dc2549194f69822ef2b82076b733bb5bf31e12b144c0002262f1dc。命令、limits、reader stdout/stderr 和监督receipt均保留；原接收连接失败及TRANSFERS历史归ROOT原目录保留，本复核没有更换科学请求或触发重跑。

## 6. 可报告结论

本轮在固定两参数、固定有限媒体前端/外部评分/两次生成预算内，真实运行样本score-gradient联合更新，达到已声明box内解析最优，并通过事前固定误差接受门和同ω费用后static比较。它具体支持这一有限机制，保留固定前端、固定模态pair、无STOP、无可学习encoder、非自然质量评估的范围。

完整source causality仍依赖已审源码及ROOT保全的执行链；收件hash与自报字段不是独立远端执行证明。原full-modality foundation与natural acceptance均为false，不因本报告而提升。后续若要不同目标或真实媒体改进，需要另立对象、误差与资源依据。
