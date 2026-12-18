# 四模态联合 NDU 首跑：实际结果

普通 hepta-compute Colab 的唯一执行、立即收件与释放已完成。独立纯文件复核确认：固定四轮共262144路径、三个接受更新与一个hold，两个参数从(5/8,1/2)到(3/4,3/4)，完整联合partition从33/64降为55/128。冻结两参数box内的解析最优角点已实际达到。

同一最终生成器ω=3/4、同样两次生成预算下，最佳static的partition为29/64。扣除事前规定的反馈策略逻辑费1/64，净CE增益的严格有理下界为67/1856>0；原浮点诊断约0.06099628，仅为点值。更大完整反馈菜单仍可达到25/64，当前受限类与其CE差为log2(11/10)。

## 固定对象

科学源commit b81acc30874e195d15b22c0a9745c5805996f268，Git blob ef2825b44be0c48e5c85f189b65eff50343c4681，SHA256 eed469698c80ae5beef2f4583de94e1b3fcde0168642bfffdacb5d3488eb047e。实际前后源相同。

这是NDU的η=ln2 entropic特例，Z=(1−ω/2)(1−[ωp+(1−ω)(1−p)]/2)。共享ω的score保留两次生成因子；p的动作使用真正接收到的第一媒体payload解码结果。64个固定context/pair分层cell、四个seed和工作量事前冻结；真模型梯度与真Z只在选择固定后审计。本文中的“真值”指已知理想有限law，不把PRNG宣称为独立概率空间。

前端XOR、八种有限媒体codec、四种模态pair及外部奖励固定，只有两个共享随机参数被训练。本门没有调用Rust Neuron生产learner，未学习encoder、任意媒体decoder、模态分配或STOP。自然模型与foundation接受项仍false。

## 原件

原科学ZIP274385B，SHA256 3f8a351a2f79cdd748503f461429ca27f46a61ade414d5c7e780dcadd528e223，13个成员。trained_model.json为132B，SHA256 632105447980bde962fe5f9ee6ca703799b3eabd5337860b1f0add16558adc53。

八份完整规范原件包括文本、PNG、PCM WAV与RIFF/DIB AVI；独立reader逐份格式解析。524288次实际emit和同次数receive使用完整payload复制/哈希/逐字比对，再返回已完整解析的有限原件bit。按全部模式计数和实际文件长度独立重算累计5871566777B。它不是5.87GB逐路径明文归档或网络传输；未从聚合计数重建完整事件顺序/stream SHA，也没有重放RNG。

原生成过程总786432次已返回公开randrange。归档保留完整64×8×4计数、256个cell首路径、PRNG状态和流承诺。三个严格margin与下降、四个实际误差事件均由独立Fraction计算核对；理论16exp(−8)<0.006仍保留理想条件独立前提。

## 真实生命周期和资源

business request ndu-tiny-four-media-joint-20261218-v1；adapter job730eeadf-3a29-442d-9d6c-552cd62875e3；原H管理job1a2894e9f48-774e-56ad。

同父只一次execute、一次collect，原三个阶段均exit0/reaped/group absent。COLLECTED/released原回执已取得，产物、双完整日志和原collect JSON合计283395B。管理读取出现的连接关闭与读取重试保留；科学任务没有更换ID或重新提交。owner原transport字段不倒改，独立科学结论单独保存。

worker发布前CPU54.849714s、wall55.092880809s、maxRSS109805568B；owner不同口径生命周期198.272983229s。Python3.13.18，CPU/AS rlimit无限，33554432B是FSIZE而非RAM上限。普通profile未改，T4分配记录不等于本标准库程序使用了GPU。逻辑费不是实测CPU/GPU/云价格。

## 完整独立审阅

readonly_review/ACTUAL_RECEPTION_REVIEW_ZH.md解释原件、每轮精确参数、全部比较、资源与证据范围。其reader首次纯文件运行即通过，子CPU0.327531s、wall0.385684162s、RSS16908288B；原源/输入未变、组消失，未执行科学源或RNG。

完整冻结源、两份原科学产物、媒体/计数/模型、owner原回执、完整传输历史与独立reader/报告均随本证据包保存。该实验闭合有限联合反馈训练机制；真实大模型输入、可学习encoder/decoder、生产CellUpdatePort和自然任务质量/成本继续分别推进。
