# PRED 连续参数诊断：独立 fresh-seed v3

本包仅准备一次新科学执行。原 pin `5965ebe7f99e8214a2352b40e2cf7920cd7c9d06` 的 r1/r2 原件保留；其 fresh-seed 门失败，不能据原名称直接执行并声称未曝光。当前没有新科学运行、模型调用、样本生成或结果。

## 为什么必须另立 v3

已完成六 actor 实验的 64 个原 `record_000.json` 至 `record_063.json`，逐字节长度与 SHA256 均匹配其原科学 manifest。它们的 32 个 seed 为：iid 的 `[202701010900000,202701010900015]`，high-hazard 的 `[202701010910000,202701010910015]`。这两个区间与 pin5965 完全相同。六 actor 实际 RESULT、原 source freeze 和已发布独审共同证明，旧生成器与全部 64 条镜像轨迹已经执行并计分。

本次没有重生成旧 INPUTS。旧 INPUTS 的 37,624 B / SHA256 `f3af255f8e3666d2f28b69f2bbe05345b4089e5a6db36d1720c55598cebfd77f` 来自原 manifest 与实际独审；64 条记录的 seed/家族/pair/mirror 则由本次直接读取原字核验。因而不能把本次源审说成再次读到完整旧 INPUTS 字节，也不能把已消费过的种子重新叫作 fresh。

Root 授权仅换固定种子区间。新 `SEED_BASE=202701030900000`，两族仍相隔 10000、各 16 独立 seed，每 seed 固定正负镜像，长度仍为 64。该整数只是 PRNG seed，不暗示未来市场日期或未来行情。对已知 11 组历史/预留协议的 70 个区间做 140 次精确整数不交检查，全部通过；两个原 bootstrap seed 保留并另外排除与科学 seed 的重叠。此检查有明确范围，不是对所有仓库或所有 PRNG 流的全称证明。

18 个科学文件中只有 `diagnostic_contract.py` 的一个整数常量改变；其余 17 个文件原字保留。用 AST 将该唯一新常量替换回旧值后，整个模块 AST 相等。5 个 method、32 pair、64 dependent mirror flows、所有 numerical gates、全量状态保存、费用上限、bootstrap、score 和 independent verifier 均不改变。原数值 schema 保留 r1，是实现接口版本；新的实验身份由 v3 protocol、registration、freeze、环境和唯一 owner 共同给出，不冒充旧 run。

## 这次实验具体回答什么

两个已知家族都用 p=4/5，h 分别为 1/8 和 1/4。五条轨迹是：33×33 Gaussian-node joint reference、direct-complement count reference、原 rho=1/128 的 F32 bank、原 rho=0 的 F32 bank、知道真实 p/h 的 oracle。前四者只按当前观测和自己的状态更新；oracle 单独标明有特权。参数在每条真实 flow 内固定，第一步没有 hazard；神经元的参数 reset 与真实隐状态 flip 不混为一谈。

主要比较固定为 Gaussian 减 rho=1/128 的平均 latent NLL。其余预声明指标包括 latent Brier/分类正确、观测预测 NLL/Brier，以及利用同一 history 下真参数 oracle 得到的 conditional latent KL/Brier、conditional classification regret 和 conditional observation 风险。它们将检验“观测预测改善是否伴随任务状态价值改善”，并检查两种连续参数表示的一致性。条件风险不是额外抽到的新隐标签；oracle 得到真实参数不能当作可部署策略收益。

Gaussian 与 direct 两个算法面向同一固定 continuous prior，主要是表示与数值实现的交叉核验。不能把它们算作两种独立训练得到的能力提升。6 个摘要不构成更新所需的全部状态；程序保留完整 joint。原两个 bank 则共 181 个 F32 word，仅第 180 个 reset word 不同，原 prior 的 24 个 word 没变。这与已做的 prior-only 24-word mass edit 不同；本次五方法没有加入该编辑作为第六方法。

六 actor 旧结果已曝光，不能用于本次换 seed 后选择参数或成功阈值。旧结果在 high-hazard 上显示 prior edit 的 NLL/Brier 改善，在 iid 上也改善这两个 score，但 iid accuracy/terminal accuracy 有下降。因此 proper score 的方向不能自动代替任务分类门，更不能代替 NDU。这里不改任何旧候选、12 质量门、两项 high-hazard 门、Pocket checkpoint 或生产模型。

## 精确数学与 F64 实现的边界

固定 p,h 条件下，T 次观测的未归一化 likelihood 对 p 的次数不超过 T、对 h 的次数不超过 T−1；初始隐状态均匀且第一步无 hazard。所需 p/h 一阶矩及 p×h 矩至多把相应次数增加 1。33 点 Gaussian quadrature 在每轴精确实数积分到 65 次，因此在 T≤64 的声明 prior 和观测模型中，可表达这些有限期限 predictive/summary 积分。这个结论只在理想 Gaussian 节点/权重和实数运算层成立。

程序消费原冻结 F64 节点/权重，先做一次 joint F64 normalization；direct 表的 truncated-Beta moments/ratios 用 Fraction 构造后转 F64，补概率由 `float(1−exact_ratio)` 得到，而 Gaussian 使用 `1.0−node`。两个完整 joint 的独立保存验证，以及 forecast/summary 的 2e−12、累积 evidence relative 的 2e−11 门，验证本次实际数值轨迹的一致性。它们本身不是相对于理想连续 posterior 的全域统一误差定理，也不是对未观察序列的全称浮点资格。

原 known-law oracle 的整数/Fraction 通路独立于这些 F64 actors。原始 raw 输出与 strict plus>minus（tie→minus）动作保存不变；只对计分副本做二项质量归一化，不 clipping，不把负的微小 F64 KL roundoff 抹为零。新 owner 不重新计分，也不重做任何 oracle；它只核固定源、实际输入身份、完整调用账及原结果封口。

## 样本与完整费用

32 个科学 `Random` 构造、4096 次科学 `randrange` 调用，生成 2048 个 base observations，再送出 4096 个含镜像观测。两条 bootstrap stream 共 64000 次 resampling draws；全部比较共享各家族固定重采样矩阵。合计有 34 个显式 Random 构造、68096 次显式 randrange 调用。拒绝采样底层 getrandbits 数/位数未插桩，不能填 0；stdlib/NumPy 的未使用初始化 RNG 也不声称全局不存在。

独立统计单位是完整镜像 pair，而不是 64 条独立样本。bootstrap 共 4000 个索引重采样向量，6 比较×14 fields×2 家族×2000 次为 336000 个 bootstrap estimate，按每次 16 个 pair 累加为 5376000 个标量项。区间仅描述性、未作多重性校正，没有通过区间正负自动 adoption 的规则。

两个 continuous trace 共 20,775,168 个完整 F64 slots；光 raw F64 槽为 166,201,344 B。每家族保守 trace 上界为 92,452,972 B，已包括全部 slots、bitmap、最坏 frame/header；它不依赖随机序列恰有稀疏支持，也不依赖压缩。两家族各一个 ZIP_STORED archive，均必须完整，不能删 trace、换压缩率假设或截断样本去适配云端限制。原 `maximum_calls` 29 个接口计数全部保留。main 20480 个 per-step score rows 及 saved verifier 再核 20480 个计分行必须分别计账。

## 正常资源优先与本次隔离 fallback

Root 的实际只读 route 观察显示 Colab qiqian authenticated/ready，但正常 plan 的 profile 仅有 public32MiB 与两个另授权 private96MiB；旧 `research-3600s-128m-v1` 不在正常 CLI 范围。Kaggle qiqian 则返回 401/UNAUTHENTICATED，refresh 的 remote effect 状态未知，没有科学派发。这些是 Root 的实际观察摘要，最终执行 review 须绑定其原始公开投影回执；本包不把摘要冒充本 agent 直接读取的 provider 原字。

按 Root 授权采用新的 ROG isolated CPU root，维持原 main wall360 s、CPU soft300/hard330 s、outer390 s、AS/cgroup1GiB、1 CPU、nice15、单文件128MiB、family archive120MiB、total artifacts256MiB、工作区512MiB。既不创建/修改 provider profile，也不借其他账号或旧 UNKNOWN task。metadata 是另一次独立45 s wall/30 s CPU（hard31）准备，读取固定源/版本/字节并 AST parse，不调用 actor 或生成数据；必须另记实际消耗。

`control/owner.py` 只有一次 Popen，create-only intent 在派发前 fsync。child wall360 s 从 spawn 前计时，包含 Python 启动，比原 child 内时钟更保守；整个 owner 为绝对390 s。父进程保留 WNOWAIT 身份，单次 killpg 清理后 wait4 reap。最终总日志上限、输出全树尺寸、源/环境 SHA、完整结果和实际 fresh-seed 身份均为成功硬门。额外 owner+child aggregate CPU≤300 s 是收紧的成功资格，不扩张原 child300/330上限。provider 的真实 exit/terminal/deadline 必须再独立匹配；任何文件里的 completed 均不能覆盖真实 exit1 或 UNKNOWN。

## 尚待实际绑定的最小事项

源码封存不能替代目标主机实际环境。metadata 必须在指定新 root 下以真实 CPython3.12.3、NumPy2.3.5 的安装元数据/字节闭包完成，并留真实外部终态；没有 NumPy/actor 数值 import。随后独立 review 要同时绑定本 freeze、ENVIRONMENT 原字、Root 普通云不匹配观察及精确 ROG390 s 请求。最后 Root 签一次性 admission 并唯一派发。本包所有模板均拒绝直接科学执行，缺一项就停止。

不运行旧重叠 seed、不重做 prior24、不改 source methods/预算、不用本诊断替代旧 12 门。结果无论正负，都只能按预声明范围报告。

 
## v4 控制层修订：虚拟环境入口与读取上限

v3 源和请求原字保留，stage、metadata 和科学均未派发。Root 独审指出，resolved executable 只标识解释器二进制；把它用于 Popen 可能绕过 venv。v4 始终用实际记录的 nominal invocation path 启动唯一 child，解析目标和符号链接链单独绑定。

metadata、owner、child 均核完整 Python 版本、nominal/base/resolved executable、四个 prefix、原 pyvenv.cfg、include-system-site-packages=false、-I -B flags、初始 sys.path、启动 .pth/customize 文件及 NumPy spec。只定位 NumPy，不执行 NumPy；元数据另核 spec 与 distribution 的 initializer 相同。运行时原有前后全哈希门保持。

新增 control/scientific_entry.py 在原唯一 child 中先写 CHILD_INTERPRETER.json，再以同进程 runpy.run_path 执行原字科学入口。所有新控制工作都在原 360 秒和 300/330 CPU 内。该启动收据不能当科学完成。科学 18 文件、协议、种子注册及所有数学/统计/输出门逐字不变；owner 390 秒、内存及全 trace 预算不变。

metadata_output_file_byte_cap=8 MiB 是新增 metadata 文件与 RLIMIT_FSIZE 写上限；runtime_member_read_byte_cap=128 MiB 是已有运行时文件的读取/哈希上限，累计仍 512 MiB / 8192 文件。读取上限不提高写上限。

Root 的实际正常路线公开记录已逐字加入冻结，包含 2027-01-01 的真实观察与原 job 身份。Colab 正常 research-3600s-128m 合同不存在，Kaggle 401 与 remote_effect_unknown 保留；不切换账号、不改变 profile、不截断 trace。独立环境实测和 Root 新一次权限仍是科学前置。
