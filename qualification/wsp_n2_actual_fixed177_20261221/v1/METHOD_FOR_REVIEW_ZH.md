# N3：同一 N2 存储点的原数值环境 Actor 与双法则价值诊断

## 1. 唯一对象与问题

只读 N2 已保存的完整 gzip（SHA256 b34630c5a9aada30226d6f23d2389e2e5a680feaa3389022e2e7ae2c80c8dc6b）和 Q147 F32 原字（73afbadc4b9ea2eebf99776a0ebb0d0d9a0e4ebd8e007ea4103d0bad2e66405a）。没有新求解点、重新舍入、参数修改、候选选择、训练或新世界。原字运输不计为生成新权重候选。

N2 的原 46,686 条约束、147 坐标原 Fraction 盒和完整 196 维 R4 已通过；精确存储评分仍有 223 组、289 状态不在冻结 full-safe 集中。这个失败保持。N3 检验实际 NumPy Actor 行为及其价值后果，不把必要 126 singleton 闭合写成整体修复。

## 2. 支持集与精确值语义

复用原 177 个已曝光世界、76,984 状态，按 old33 的 13,452 状态、已曝光 fresh5/exposed16 的 7,140 状态、exposed128 的 56,392 状态排序。Fresh6 和 blind 数据均不读取。两法则 independent、learned 仍为原保存的 fixed law，不宣称候选自己的观测法则。

原 frozen_value_core.py 原字不变。tick 为 0…6；continuation 后继索引严格增大且 tick+1。保存的非负概率以保存总和精确归一化；费用非负。折扣为 1；动作 0/4/5 返回原 law 的 terminal reward；动作 1/2/3 满足

\[
V(s)=\sum_{(p,s',f)}\frac{p}{\sum p}\,[V(s')-f].
\]

这是固定策略的有限 DAG 反向递推，不在 DP 中选择动作。双 law 共 354 个新 DP、153,968 状态更新。全部旧值只解析和比较，0 旧模型执行、0 旧 DP。

## 3. 原环境准入与输入桥

保持原 ai395 Python 3.14.4、NumPy 2.4.6、原核心共享库、OpenBLAS 0.3.31.188.0、SkylakeX、单线程、little endian、FE_TONEAREST。只读 host health、解释器/核心/BLAS SHA 检查已完成；它们不冒充活跃进程 profile。

真正入口在模型或世界 JSON 解析前核对原完成 profile 的 11 字段：python、python_executable、numpy、byteorder、pointer_bits、machine、uname、FE_TONEAREST、numpy_core、numerical_libraries、thread_environment。结束后再次核相同 profile。实际资源限制另核，不把原三臂 CPU299/300 与本次45/46混为同一资源预算。解释器/NumPy核心/BLAS字节身份另逐件核。

不宣称完整 OS/全部包封闭性、全域 DAZ/FTZ 或所有异构平台等价。2026-12-21 05:00 EST 的历史根观察为两个 Colab T4 ready（仅历史观察，不声称为当前候选状态）；不使用全部云不可用的旧说法。选原 CPU 为保持冻结数值语义；本次小模型与有理 DAG 算术不需要 GPU。

原实际 Actor/观测器以及原 legacy_task、joint_task、joint_deploy 身份不变。构造一个 Actor，执行 76,984 次 predict。保存每行 50 个 F64 输出字，观察同一次被原 head 使用的 tanh H48，0 额外 body/forward。

177 个新 H48 文件的完整长度/SHA 必须等于原 e6 同调用捕获的 CASE_AXIS 记录；计 177 次文件身份比较，不写成重新读取旧29MB H 或完成逐字比较。固定 terminal 两分数按每世界原字投影 SHA 核对，共177次。mask 来自同一个原 frozen world。另与原 R3 保存的 forward 比较全部47个非Q字，共3,618,248次，要求零不同。

身份通过后，对实际 Q 作每世界一次 masked NumPy first-argmax，共177次/76,984行。与 N2 已保存精确整数动作逐行比较，保留全部不同，绝不用精确动作替换实际动作。

用原完整组档案的 CASE_AXIS 与 ROW_TO_GROUP 原字 join，0 新完整组键生成。首次建立48,139个组动作；其余28,845行核相同完整输入组的实际动作自一致。若 H、terminal、nonQ、分组或输入身份失败，停止后续工作、保留消费，不选第二点。

实际动作与原 full-safe group/row mask 比较。目标仍是双 law 逐状态 A_R3≥0，交原 required_allowed/legal，再按完整输入组求交。有限不安全动作只记录，继续本固定策略值诊断；不安全不单独证明根价值下降。

## 4. 比较范围

复用已完成 reference_r3、native_final、adam_final 三端点值，追加同版本 e6 值，原拒绝/准入标记不变。四端点各76,984×2个精确值，合计615,872个新差值；原49历史门另有109,272个差值，总725,144行。原三端点值 Fraction 解析461,904行，e6为153,968行，历史49为109,272行。原三端点 forward 531件/92,380,800B仅作原字绑定及非Q比较，0旧argmax。

保存每世界、每law完整新值与所有精确差值；报告全状态/根正负零、最小/最大差、原分层指标，以及固定177根等权均值。该均值只是已曝光集诊断，不替代一般 NDU 全局目标或泛化结论。

若实际动作均属 full-safe，则有限 DAG 性能差递推给出双law全状态相对R3非降的充分保证。失败只否定该充分检查，不直接判收益下降。相对R3非降也不能推出比e6好。原49结构、11条路径、严格价值谓词照原代码报告。原46686不冒充实际NumPy/Actor/价值准入。自动部署和候选晋升始终 false。

## 5. 唯一执行、成本与失败

key：wsp4f65-n2-original-profile-actual-value177-20261221-v1。最多一个child，一个Actor实例，76,984预测、177 argmax、354 DP、153,968更新。新solver/训练/权重候选/F32舍入/native/新优势行/旧端点执行均0。

worker主动CPU阈值42秒，OS软/硬CPU45/46秒，地址空间1GiB、单文件4MiB、FD64、core0、CPU0、nice15。worker wall阈值450秒；父wait阈值480秒，之后TERM宽限2秒、KILL回收5秒另列。准备、输入复核、持久化和父回收另记，不声称整个作业wall≤480。

worker输出总上限192MiB。CLAIM前真实可用空间至少256MiB，不降低门。父使用实际wait4子user/system/RSS，父CPU单列；worker阶段CPU包含在child中，不重复相加。

每64行首个predict前持久化ACTOR_BLOCK_BEGIN，随后原始forward/H前缀fsync。每个argmax、DP也有intent/completion。started/returned/completed、当前阶段、部分原件均保留。无完整成功RESULT、schema非法、计数不齐、未回收或输出不完整，按unknown/partial加原intent/资源上界记账，不写0。连接超时按原durable job/key查询，禁止新key重跑。

## 6. 当前阶段与准备记录

完整科学入口尚未启动。本地离线期间五个source草稿经h文件工具保存于ai395的preparation_v1/draft_offline，0 shell/模型调用。恢复后五件长度/SHA逐一一致。首次本地恢复因worker结尾一个原始空行被trim而SHA不符，失败与短件保留；恢复该原字后再核全部SHA通过，未改科学算法。

资格只测合成metadata、严格终态schema和有界fake-child，不读真实模型/世界，不执行Actor/DP/solver。15项终态schema与5项实际N2 metadata/变异检查已通过。第一版控制资格的首个fake child在Python -I下漏加自身source路径而导入失败；父正确记录child退出1和unknown。该失败、夹具、日志、原协议全部保留。第二版只补假入口路径，生产18源不变，不重复15+5项；三个fake child（正常、非法bool计数、partial）及一个CLAIM前空间拒绝均通过。第一版qualifier CPU0.049253387秒，加所等待子树0.158053秒；第二版qualifier CPU0.233812295秒，加所等待子树0.771044秒。嵌套父/假worker值不再次叠加。两版真实Actor/DP/solver/model/world解析均0。

全部source、输入、依赖、method和资格结果冻结后交独立审查，再仅翻review标志形成唯一科学协议。旧模型与e6各动态输入均由其冻结结果manifest给出完整SHA，每件在读取时前后绑定；不声称把未实际全存入Library的远端旧档案完成了Library保全。

## 独立审查后的控制差分

仅收紧入口与worker两边的exact-int计数schema；将Support既有四项restored计数（13452、7140、8202、4448）显式列入固定名称和值，拒绝未知计数名；bridge组/状态数也要求非bool整数。16个其他生产源、原数学、参数、Actor/DP和预算不变。新增15个针对性纯schema用例通过，CPU0.020550168秒，0假child/模型/Actor/DP/solver/native，不重复先前15+5或父控制资格。原v1协议、18源与方法快照完整保留。
