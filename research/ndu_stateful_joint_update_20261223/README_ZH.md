# 一次 Stateful NDU 联合提案：源码候选

本目录接收已核验的 head8 完整参数和 train 8–15 的编码向量、掩码、四模态原目标。它先生成完整 soft-feedback 树，再计算新代理目标，核对同图递归与原生终端 CE 的全参数梯度，产生唯一投影提案，最后另作一次 no-grad 的固定 after 目标评价。当前尚未导入或执行；旧实验、模型、资格和原件不改。

## 调用和状态

入口是 joint_update.run_joint_update(model, body, projection, embeddings, masks, target_payloads, original_parts, prices, store, origins, progress=...)。返回 JointProposal，含完整22块 after_parameters、summary、原 TargetPanel 校准对象和价格对象。调用者按这些原字创建独立 after 模型，然后调用 joint_evaluate.evaluate_after(model_after, body_after, projection_after, embeddings, masks, proposal, store, progress=...)。before 模型不原地更新。两个函数都不吞异常、不重试、不按收益选择模型。

store.write(relative_name, bytes) 必须 create-only、有限且耐久；独立封装负责源码/输入准入、完整进程日志、异常前缀、最后枚举与归档读回。某棵树的生成若在内存中途失败，只能保证已写出的前缀，不能声称未返回的 RAM 局部树已保存。

before 是新 Stateful 架构装入原 head8 参数，不是旧 MLP advance 的输出律。12块 base 参与，4块 flow 共1968坐标逐字保留但不优化。原24 phase数精确由F32升F64；新增U_0四值固定1/16，44+1投影全正零。全18活动块825228坐标；base F32、body和投影F64，独立叶存储。允许零梯度，包括初始held=0时U_0的零梯度。生成/策略仍只读16维F32状态，完整F64物理状态单独carry；没有cross-attention，也不把读出回写为物理状态。

## 先生成八树，再读取目标质量

每棵9状态、76原head、73终端、81边；初态和8个后继各4宏步，最后输出后不再推进无用物理状态。反馈是原soft_feedback，不是真实codec反馈。第八棵保存后才创建TargetPanel。全608个输出与全部8目标评分，共4864个loss/q。不读eval，不重跑大编码器。

连续策略为原有效F32 logits升F64后的 p=softmax，π=1/16+11p/16。与实际largest-remainder count16是不同律。创新各1/2，完整共享参数、后继反馈与状态链均参与求导。

文本loss仅有效UTF8目标bytes后加一个EOS的平均CE；本profile拒绝超过63 bytes的目标，不将EOS后的padding计入loss，b_text=log257。图/视频目标为uint8/127.5−1，音频为int16/32768；非文字为raw head升F64后的MSE。原音频emit round(32767*raw)、反馈除32768的区别原样保留。

每个非文本b固定为八个目标对raw0的平均MSE，严格正，零拒绝，不加epsilon。q_ij=exp(−loss_ij/b_m)；s_im=1/4+3q_ii/4−mean_wrong(q_ij)/4。错误配对项也求导，不detach。G=sum(s)/8+torch.amin(s)/2，并列采用torch.amin均分次梯度；不能称整个G处处光滑。

保存4个b及全部8×4 zero_loss、normalized_zero_loss、zero_q和实际均值。平均normalized零loss为1，但Jensen仅给平均zero_q≥exp(−1)，一般不相等。此校准不证明常量语义成功；s含绝对项，不适用纯advantage的“正CE排除输入无关”定理。实际配对增益另报。

## 固定NDU、价格与同图比较

本次 c0=c1=0、γ=β=κ=1，中间reward=0，terminal β=0，一次计入完整G−路径价格，是已实现递归接口的terminal entropic CE特例，不是一般Duffie–Epstein NDU已完成的证据。价格固定 initial=1/8、transition=1/32、emission=(1/64,1/32,1/32,1/16)、stop=1/256，属于终端等价研究价格，不是MAC、墙钟或一般γ/β下的发生时刻现金流。

训练J固定mean8条件V。另存−log(mean(exp(−V)))作为只读pooled诊断；二者一般不同，兼容实数模型下pooled≤mean，不按结果替换目标。原生参考在同一已生成73终端图上计算−logsumexp(logprob−reward)，没有第二遍before forward。保存原递归8个root值、每棵315维参数向量/梯度，以及native9节点值。custom backend未暴露的内部Tape不冒称已保存。

两次VJP覆盖同18块全部坐标。事前门：component误差≤1e−10+2e−6 maxabs；每块L2误差≤1e−11+2e−6 maxnorm；每个值误差≤2e−11+2e−10 maxabs。数组在门前完整写出，记录最大误差和零梯度计数。该门是F32/F64组合一致性工程检验，不是新代理/物理系统独立导数验证或全程序舍入证明，不重复旧资格。

## 一次更新与一次after评价

固定18块顺序以F64求平方和和全局L2；step=(1/8)/max(1,norm)。每块独立eager F64 mul→add→box clamp→cast原dtype。U_0、U_1、projection.weight界±1，其余±4。原before、两份全gradient、全after均保存，flow原字不动。记录step原F64字、各块和全局真实word delta；实数投影步≤1/8不自动约束F32 cast后的实际delta，因此不把后者误判失败。

after函数在唯一候选上no_grad，仍先生成全部8树再用同一TargetPanel和b评分，保存全rawheads/state/loss/q/reward/prob/values、8个条件值、mean和pooled差。它不再求梯度、不再更新、不选优；负差完整保留。两个soft阶段完成还不代表真实codec质量改善。

真实前后评价由固定actual消费者单独做：原codec q/G、相同新价格和κ=1，保留每模态质量、完整8×8配对、完成、费用、深度、STOP与count表。原policy均0.2时的最大余数tie可被微小logit变化打破；由此或价格导致的CE变化不自动等于学到条件控制。不得把真实codec CE称作normalized代理J。

## 原件和资源范围

OUTPUT_SCHEMA.json给固定namespace。before阶段132文件，after69文件，共201文件；78 binary、78 layout、45其他JSON。binary精确103,043,248B，压缩前已超过96MiB；每context最大rawhead/grad块3,633,408B，低于4MiB。metadata、actual、输入、源码和日志还要另外计。无损压缩可改变运输体积，不减少逻辑证据；完整压缩归档必须实际核总量。不能承诺靠预期压缩率一定满足native96MiB，超限或封包失败须HOLD owned runtime和全部前缀，不能截断/删字段/自动释放。

保留72个before物理状态与梯度、608个head与完整梯度、全部目标loss/q/score及其VJP、终端和递归向量。after另存同规模forward数组，无梯度。反馈偏导取features[21:37]；原carry ctx内部全RK4 trace未在此接口暴露，不声称新序列化或独立重演它。原件读者可核保存算术和更新字，但不等于重跑模型或VJP。

独立封装必须绑定实际两输入及依赖版本、源前后身份、所有失败原日志和最终archive/readback；SOURCE_BINDINGS并非完整封装执行许可。源审通过后仍须root明确一次运行GO。没有新增训练轮数、eval调参、线搜索、神经全局最优、BP-free或HIA全模型声明。
