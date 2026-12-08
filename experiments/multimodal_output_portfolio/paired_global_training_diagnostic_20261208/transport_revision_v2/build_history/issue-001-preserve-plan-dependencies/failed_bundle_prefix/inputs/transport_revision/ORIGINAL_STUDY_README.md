# Proper pair：18 次更新与完整 checkpoint 冷交接诊断

**本诊断尚未执行。** 本候选只进行源码与协议审查，没有 import Torch，没有 native generation，没有 optimizer update。前置 paired/global 资格使用已经封存的 `37b14af…` source、`1fa9d064…` protocol 和 `f1d0025a…` archive；其全部五个原任务已经完整通过科学与官方 attempted-ledger 双门，原 `QUALIFIED.json` 的 SHA 为 `dd1163b1081d53585dbd94505109ddad2a4e771c674019ce5043beddc86a868f`。新协议绑定这份总门及原科学、官方两份准入 receipt 的精确 bytes。科学源码封存不等于 provider 执行授权，实际执行仍需完成操作封装与原任务完整留存审查。

本次要关闭的是“正确的 paired/global objective 能否进入真实全图 Adam 更新、完整 checkpoint 和固定读出”的接口问题。三步诊断没有训练优越性、跨 seed 稳健性、条件校准或泛化的统计功效。全局 harmonic 目标的正标量梯度重标度本身也不构成一种新的生成机制。

## 1. 保持已封存的数学与生成 law

复用原 `paired_global_objective_v1.py`、`paired_global_multiplier_v1.py` 和 base `88a34c7a…`；这些文件不改。固定外部 characteristic joint kernel、三个带宽、全 63×17 文本字母表、canonical PNG/PCM/APNG/text、native H score 和 conditional-survivor transport。encoder、sampled Hepta core、四个 decoder 保留原可训练参数；actor、critic 与 delivery critic 冻结且不调用。

$$
S=k(Y_1,T)+k(Y_2,T)-k(Y_1,Y_2),\qquad
X=\frac{5-S}{6},\qquad
q=\mathbb E_{(x,T)}\mathbb E_{Y_1,Y_2\mid x}[X].
$$

完整数据期望在取倒数之前。D 与 N12 抽取独立的完整案例和生成 streams，允许有放回抽样自然重复，不去重。保留两条完整路径的 score、direct path、text RB 和同 raw-Gaussian CV；不把量化 cell 的 score 减去 raw proxy。有限 K12 是已证明的有限 primitive 梯度估计，不能称为 exact normalized CE，也不能称为正即时效用 recursive NDU。

## 2. 固定科学人口

只使用原 `hepta-17-32`、`ordinary-17-32` 两个祖先，每个祖先三个 arm，每个 run 恰好三次更新。29-seed 两个祖先仍只属于先前的零更新资格。

| Arm | 实际更新用的 minimizing gradient | 每更新实际路径组成 |
|---|---|---|
| `fresh_harmonic` | 当前独立 `A12 × D` | D4 pairs：8 条带图；N12 pairs：24 条无图 |
| `proper_k8_r2` | 强 proper baseline 的原始 q-gradient | 4 个案例各 K8，固定前 r=2 带图，partial gradient 乘 K/r=4 |
| `predictable_coefficient` | 上一完整更新的 `A12 × D`；第一步系数固定 1 | D/N 人口同 fresh；当前 N12 为下一步保存系数 |

每更新都是 **32 条完整路径、8 条带图、96 次 native transition、128 个实际媒体文件、一次 optimizer commit**。fresh/predictable 各有 16 次完整数据抽样及 source constructor；baseline 各有 4 次。kernel 算术、数据案例数量和 wall time 不相等，不能只凭路径数写成完全等计算。

固定 H3 shared schedule。新 `DIAGNOSTIC_TRAIN` law 是 source IDs 0…7 与全部 15 masks 的均匀乘积，共 120 个完整案例。模型看公共输入，不读取私有 source ID 或评分 target。生成 seed 不包含 target、source ID、模型参数或评分值。

两个祖先的 study seeds 分别固定为 `2026120807` 与 `2026120808`，counter 固定为更新编号减一。同祖先三个 arm 的 D/baseline 数据抽样相同；BASELINE 的生成 streams 与 D 分离。fresh/predictable 的 D 和 N 使用有意的共同随机数，不能把三个 arm 当作独立重复。

训练合计 **6 runs、18 updates、576 条生成、1728 transitions、2304 媒体**。每个逻辑/provider 任务只执行一次更新，共 18 个原任务。不能通过删除 D/N、媒体、Adam 或失败前缀把多步硬塞进一个任务。

## 3. Adam 与真实 None 语义

沿用原 generator-only Adam：lr=0.001、betas=(0.9,0.999)、eps=1e-8、weight decay=0、global L2 clip=5；全部模块仍在 eval execution，只有 generator 参数可训练。

所有 raw q-gradient、实际采用的 unclipped minimizing gradient、clipped gradient、X、当前 A12、实际使用的历史/当前系数都完整保留。actual unused 参数保持 `grad=None`，不补零；未使用参数的参数值与既有 Adam state 必须逐 tensor 不变。checkpoint 验证逐参数的 Adam step 恰好等于已完成历史中 non-None gradient 的次数，完整核对 moment shape/dtype/finite/nonnegative second moment。

clipping 和 Adam 后的参数更新不再宣称严格无偏。给梯度乘正 scalar 也不自动等于给 Adam 的 learning rate 乘该 scalar。三步发生在不同参数处，只记录 raw 梯度范数、方向及其全向量；不能用这三点估计固定参数处的 Var(D)。

## 4. 完整初始化和冷 checkpoint 链

每个祖先的三个 run 独立初始化 model 和空 Adam。`numerical_identity` 对全部模型 tensors、所有 persistent/nonpersistent buffers、执行 flags 和 Adam state 作精确 tensor-tree 哈希，排除 arm/transport 标签。完整 cohort collector 实际读取三个 step-1 的原 receipt 并比较该哈希；不只依靠一句“初始化相同”的声明。

每个完整 checkpoint 保存 model、buffers、execution、全部 Adam moments/step、完成历史、当前 A12、初始数值身份、原前驱 provenance，以及下一步 owned-stream 的 study seed/counter/role 定义。没有持续运行的训练 RNG；数据/core/emission 都按预定 seed 和 counter 重建。进程 global Torch RNG 只检查前后未污染，不伪称两个冷进程的任意初始 global RNG 必须相同。

第二、三步必须恢复同 ancestor/arm 的唯一前一个完整原 checkpoint。先核官方原任务与完整留存准入，再逐文件 SHA/bytes、payload tensor identity、model/flags/buffers、完整 Adam 和 history 校验；任何改变都不能进入下一次梯度生成。没有从 failed prefix 恢复、自动 retry、替代 endpoint 或新 key 重跑。

完整 18-update collector 再逐 run 比较 `current.before_checkpoint == previous.after_checkpoint`，同时比前驱 TASK 和 official admission SHA。它还从真实 D/BASELINE RESULT 检查三个 arm 的数据 seed、RNG 前后、case indices/source/mask 相同，BASELINE 生成 seeds 与 D 不交叠，以及 fresh/predictable 的实际 D coupling。

## 5. 私有、固定原版本输入；零神经检查属于原任务

**不另开 mount probe。** 官方 `owner/slug/version` 的静态支持只证明存在代码路径。每个正式、预登记的原任务先在自身操作外壳内完成 0-neural 输入准入；首个合法任务通过后才在同一个原 key 中进入科学阶段。协议中的 `cold_transport_admission=null` 表示执行前还没有这个实际事实，不会在执行后改写封存协议。

固定使用同一 Kaggle account、`owner/unique-original-slug/1`；拒绝 bare latest、其他账户、版本不符、manifest、archive 或 checkpoint 不符。初始训练任务与初始 readout 以同祖先已经完整通过的 qualification 原 notebook/version 为挂载锚点，核其完整 archive 和原 `MODEL_BEFORE.pt`。这个初值 packet 没有 Adam，不会被描述成 Adam cold-restore 资格；初始 optimizer 是相同的空 Adam。续步和最终 readout 使用同 run 的完整已准入训练 checkpoint，包含全部 Adam/history。

挂载集合严格指原 Kaggle working artifacts。两个初始资格锚点各为原 `COLLECT.outputs.files` 中的 30 件 artifacts：29 件被原 hepta execution manifest 索引，加 manifest 自身；其完整排序 `{path, bytes, sha256}` 列表及 canonical SHA 写入协议。原 provider stdout 与两份 router/controller sidecars 在前驱中完整、独立保全，不能假定它们随 `kernel-source` 挂载。后续训练前驱也从其原已准入 COLLECT 固定完整 working artifact 集合。

操作外壳先对选定 source mount subtree 作完整 inventory，逐 byte 核对该原 artifact 集合，再核原 execution manifest、全部 26 分片、整 archive SHA、完整 raw exact set/每文件 SHA、原 TASK、目标 checkpoint bytes，输出属于**当前原 task**的 `COLD_INPUT_ADMISSION.json`。未知、重复、缺失、symlink 或特殊文件先记入实际 inventory 与计量，再阻止科学准入，不能悄悄忽略额外文件。

版本证据是**固定 `owner/slug/1` source intent 与全部挂载 artifacts 对原 version 1 的 byte identity**。没有 provider 返回的 mounted-version metadata 时，`provider_reported_mount_version` 必须为 null；不能把上述组合证据写成“服务端已观察到挂载版本 1”。原 source notebook 的版本 1 已由前驱官方 receipt 绑定，与后继实际 mount 尚未发生是两件事。

输入准入绑定当前 source/protocol/key/logical ID、原 owner/ref/version、artifact 集合、archive/tree/checkpoint，以及实测输入和临时存储计量；这一步 model construction、Torch import、neural call、optimizer update 均为零。科学 outer 读取并验证该原事实后才 import 神经 runtime。任何 mount 或绑定失败会冻结这个原任务并保全 failure prefix，不能换 key 再提交。

前驱原 full raw/archive 已在其原任务中完整、独立留存。后继保存完整被消费的 checkpoint、sidecar、原 STEP/TASK/ADMITTED receipts 与前驱 archive/tree/provider identity 引用，**不递归重新导出全部旧 raw**。挂载输入、临时重建、解包和 checkpoint 副本仍完整计入本任务存储。所有本次新输出和失败前缀都必须保全，不能用引用旧任务为借口删本次数据。

`ADMITTED_TASK` 与 `COHORT_READY` 是前驱收取后由 controller 产生的小原 receipt，原 provider working 中不存在。它们以完整原 bytes 与 SHA 固定进下一原任务的 source CONFIG，再写入该任务专属输入目录并逐 pin 检查；不能描述成从 mount 读回。原 STEP、TASK、完整 checkpoint 及其 sidecar 仍只从原 version 挂载 archive 提取。这个小 receipt 通道不承载新模型权重，不上传公开 checkpoint 或新 dataset，也不递归复制前驱 raw。

已有云实测仅用于预算参考：hepta17 零更新资格的 68 条路径实际用约 26.10 s，raw 99,334,088 B、完整 gzip 50,646,094 B；新任务另有 Adam/checkpoint，不能按路径比例声称已符合预算。证据为原 `part-1` 的 `PAIRED_RESULT.json`（SHA `18bd1f508ef29f19758bb7bad1ae172da765a7667bff348f8257ff0c2efe568f`）、`VERIFIED.json`（SHA `2e0829c1b548805e387bd3af787479afc89e8aa206a0028c100c114e13e27e22`）与 `TASK.json`（SHA `7b8489b73586c4ff59bc9b9d5f4fcfd4a284546cdda35da57ad6d9c74069a677`）。固定每任务总 600 s、science 480 s、留存余量 120 s；完整 export ≤128 MiB/32件、每片 ≤8 MiB、全部 raw/archive/copies ≤2 GiB、派发 free disk ≥8 GiB。任何实际超限保留已存在完整前缀并拒绝准入，不裁剪人口。

Kaggle 会导出整个 working directory；任务 raw 必须留在专属 `/tmp`，working 只放完整归档运输分片及 metadata。新权重不上传公共 GitHub。

## 6. 固定八个读出，必须等待全部 18 次原更新通过

两个初始模型与六个 step-3 endpoint 都读出，不挑最好模型。四个固定 validation cases 为 `(0,1)、(1,2)、(2,8)、(3,15)`，分别覆盖 image-only、audio-only、text-only、all-modal。使用新 `DIAGNOSTIC_VALIDATION` namespace，原研究 TRAIN/DEV/TEST 均不开，TEST 不构造。

每个模型/案例用两个原 frozen no-grad K2 draw 调用获得四条独立路径，然后从真实媒体及完整 text probabilities 重算全部六个 K4 pair；不能把两个 K2 score 的平均冒充 K4。额外 K2 score 原件保留，但不是报告目标。共 **8 个 readout 原任务、128 条生成、384 transitions、512 媒体、0 updates**。

readout seed 固定为 `2026120817`，case/pair/particle 拥有不同 streams，八个模型间有意使用共同 innovations。记录 proper score、target/pair kernel 项、明确的 text off-target mass、模型/RNG 不变及真实 CPU/wall/RSS；off-target 不叫非法 ontology。四个固定案例不能充当总体质量、条件分布校准或泛化证书。

## 7. 模块与尚未关闭的执行门

| 模块 | 新增责任 |
|---|---|
| `paired_diagnostic_contract_v1.py` | 固定人口、目标、seed、资源与必须拒绝的 draft 协议 |
| `paired_diagnostic_checkpoint_v1.py` | 完整数值 checkpoint、None/Adam history、严格冷恢复 |
| `paired_diagnostic_step_v1.py` | 复用 frozen D/N/K8，单次完整 optimizer commit 与失败 live-state 保存 |
| `paired_diagnostic_readout_v1.py` | 固定 K4 全配对读出，不选择 endpoint |
| `paired_diagnostic_admission_v1.py` | 纯文件资格、前驱、18条完整链与8读出总门 |
| `run_paired_diagnostic_v1.py` | 外层源/runtime/input gate，覆盖 init/CLAIM/科学/封存失败 |

真实 complete-five-part gate 与两个初始私有 anchor 已由原件绑定；它们证明前驱科学与完整保全，不证明新任务实际 mount 已成功。执行只允许封存协议的 26 个原 logical keys；每个原任务内部还须通过 0-neural 冷输入门，并独立通过最终科学、资源、留存与官方原任务账本准入。外层捕获 initializer、INITIAL_CHECKPOINT、CLAIM 及其之后的异常；如果 optimizer 曾返回但最终 receipt 未产生，失败记录会保留实际可观测进度，不把缺 receipt 误报成零更新。

成功只关闭这一新 proper-pair 目标的有限更新接口和完整续训链。它不提供 dynamic portfolio choice、actor improvement、learned critic 校准、STOP 标尺或全模态大模型能力的证据。
