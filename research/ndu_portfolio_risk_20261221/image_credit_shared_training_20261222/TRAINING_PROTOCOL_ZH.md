# 批内共享图像：固定三 fit 对照

本轮只将已经完成有限资格的 `conditional_credit_shared.credit_losses` 接入原三 fit 训练更新；同一 batch 的 root-T 联合行只建立一次正确 token 图像计算图。actor 保持逐前缀，encoder/draft/image 梯度完整累加。既有模型、OCE 部分梯度、`midpoint_q_integrand`、`iid_grid`、beta5 与5e−6部署MAC费用保持；不改变真实终端联合质量，不追加分模态奖励。

固定7103、8207、9301，各600步、batch32、K4，共1800更新/230400 selected paths，仍为原512训练输入。三组Adam学习率1e−4、3e−4、1e−3，foreach/fused False。完整22参数、buffers、空Adam、独立sampling/global Torch RNG和600批次与各seed旧IID初值逐数组核对；旧非共享信用结果也须绑定同初态。没有新seed或新holdout，不重跑任何旧fit。

科学前置为本次共享资格真实H0、Popen.wait0、ECHILD、39科学payload完整字节闭包，以及18对/396张量/768路径的固定范围。训练只消费其中10个已资格核心源和3个训练NPZ；8个用于恢复/回放的资格输入、fixture/比较器/资格runner不进入训练导入路径。原有数学/有限格点边界保持，不把有限兼容资格升格为任意参数或600步逐位恒等。

主端点仍为旧同seed IID600的generator+actor+critic forward预算：298757024、297792896、299500256。仅由费用选最后闭合更新，超过预算的首个forward实际已经支付，单列且不计入matched前缀；其前一闭合参数、Adam、批次游标及抽样前RNG保存，保存不得改变继续训练的真实RNG。随后固定完成600步，保留未匹配部分全部费用。

每seed最多评价matched和600两个端点，二者相同只评价一次；matched0复用已核旧初值。仍用原同512训练输入完整树诊断，更新禁止进入tree/action_probabilities。最多六个新端点，诊断费用单列；不因共享节省再增加训练步数或诊断。初值指标继续由已核相同状态的旧记录复用。

新forward每步按实际返回Work计：selected原费用、CF actor为288N，CF image为4928M，critic为32×4128；N是T前缀数，M是本batch唯一T行数。记录union原始行号、N/M、所有逐lane权重/核cellcounts和已支付调用。`5216N`是同一已观测前缀集合的旧表达式计算量参考，`4928(N−M)`是消除重复表达式的MAC计数，不能冒充再次执行旧核的实测时耗。自然正确TI图像没有额外复用。

K4下每步前向上界32×(5792+4×8704+4×288+4928+4128)=1626112，三fit总2927001600 MAC；实际通常更低。backward MAC未知。排序/查找/索引/累加开销由总credit-forward与完整loop wall承担，未给其独立MAC或wall分项；不把它们当免费，也不把forward MAC比例换成速度比例。

原更新中None梯度显式补零，全部22个Adam时钟同步；记录每步四图像refiner张量非零梯度、最终参数/矩变化。抽样表、类别选择、selected/critic/credit forward、backward、optimizer、检查、checkpoint、序列化、日志、完整loop wall/CPU均沿原实现分开。精确旧三fit、九fit源/结果不改。

逐seed报告六项既有指标：stochastic CE0/CE5、greedy CE0/CE5、joint quality和critic gap。主比较为新matched对旧IID600；次比较为新600对旧IID600、新600对已保存非共享信用600，以及共同预算各自最后闭合步的共享/非共享信用差。逐项保留负值；后两者实际花费可能不同，明确列出更新数与实际MAC。旧新loop比只作历史同host观测，不是同时受控吞吐或大模型提速证明。

保留原初始、matched、600完整参数/Adam/RNG/批次，600条更新及所有draw记录。首个错误停机，留下已完成状态、原始stderr及可取得的partial Work；不能把未返回局部值写成已记录。源、依赖、输入、旧结果和运行时先冻结/发布/回读，再执行唯一既定三fit。没有改变资格容差，也没有在观察新质量后挑选预算、seed或checkpoint。
