# 独立审查：稀疏局部记忆、通信表示与因果边界

审查者：独立 literature/theory 子代理。范围为静态源码、证明和固定身份核对；没有运行 fresh、没有打开 fresh source/labels/owner metadata/predictions/grade 结果，也没有改动实验源码、选择或参数。

## 审查结论

在明确声明的研究接口中，局部程序、事件/重试时序、整数范围与训练/验证选择流程相互一致；没有在已读代码中发现 fresh target 或隐藏 role-map 被用作预测数值特征的路径。新 predict_only 修复了原 predict 会对完整 prepare closure 逐文件取 hash、从而打开标签文件的问题。原入口必须继续作为未执行的历史实现保留，不能与新入口的回执混同。

需要保留四项限制：

1. 因果 MSE 下界只适用于真正交给 H.predict 的四个 Q24 payload 坐标与 local query。原始包头 scope 绑定整份 source 文件的 SHA，因而完整 packet 本身不是与未来值独立的随机变量。
2. 0.375 是理想连续模型的总体下界，不是固定 PRNG seed 或任意一次 finite fresh 数组的硬下界。实际 FP32 law 要写成 Var(A_FP32)/2，并注明所用随机性/独立性假设。
3. 新文件 guard 是冻结 Python 调用路径的应用级边界，不是通用抗 path alias/symlink/file-descriptor 绕过的 OS 沙箱。
4. Parent 报告的 NumPy matmul FPE warnings 及 147,456 行 scalar 复核是另一条数值执行证据；本审查不据此猜测 warning 根因，也未重新读/运行 fresh 来替代该证据。

上述限制不要求改变已冻结候选，也不构成从 fresh 结果重选程序/参数的许可。

## 1. 冻结来源与本次读回

原七文件来自本地 commit c0b36bde00721369681e0a1bfc33bb64e91e8c06；新预测入口与两个说明文件来自本地 commit 4226bc0c76c3e7903fffea039cb8735577d25aff。已用 git show 读取这两个 immutable commit，并逐字节比较本轮审查所读 working files，10 个文件均一致。

实验目录：

    /Users/qianqi/hepta-sparse-circuit-5ff3/source/qualification/
      decentralized_learning_20261206/sparse_memory_circuit_20261207/

| 文件 | SHA256 |
|---|---|
| PROTOCOL.md | 6e0629c88e9ca8a4495009b8c5b9f99ad78db390f83fdde238020baff193d0bd |
| data.py | e087c329f2fd85870e2ce8e6877024e561fab44f39cb529310324925b57d68b0 |
| heads.py | fefac8662f2343adb4abb2ed04408a375cd24d1e54c410e14ec209d92c296e15 |
| messages.py | 4fa8276a3d0cd2b7cd11373ec618b23f01959287638fe5b9ef2132e902177053 |
| original_policy.py | bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e |
| outer_run.py | 20472e6fda6f8fa89b8f301bffe91f64645e627c88abb7fa6b956be9c2309a77 |
| run_study.py | a9661f058e99dca152ad5e24d54b74a81f8a9634dcfea28d6f24c400e02b4625 |
| predict_only.py | b9d9820be8ed5dc5b8cccff48a2155432a8d1ae64e9cfcecb0d37b60d9640ed7 |
| MATHEMATICAL_SCOPE_ADDENDUM.md | d5a6f2ff372c6532f68a3a92cf0b75468c91b5041444c59039bacb9db19d4032 |
| PREDICTION_PREFLIGHT_CORRECTION.md | 887c1202b509a92e201eeb7a1661bf9f33310556ed02327b88bf5a141af187a6 |

本次纯 Fraction 代数核对及 source readback 保存在独立目录
/Users/qianqi/hepta-sparse-memory-review-5ff3/{EXACT_ARITHMETIC.json,SOURCE_READBACK.json}。
该计算不 import sampler，不执行数据生成、局部程序、fit 或 fresh prediction。

## 2. 真正的数值信息边界

data.generate 把两个相关流放入固定 template permutation 中，另外五个流来自其他采样序列。写出的 source.npz 仅有 source_q24 与 local_query；target、隐藏 role permutation 和 seed 分别写入其他文件。

source_only 对字段集合做等值检查，检查 i32 source shape、int8 query ∈{-1,1}、marker∈{0,Q}、幅值≤1.5Q，以及 inactive 时 value=0。拟合函数拿到的是由候选 pair 的四个最终 receiver 坐标、query 和允许的训练 labels 构成的数组。mean/std 来自训练数组；没有 valid/fresh 归一化。

local_traces 虽以整批 tensor vectorize，但每个状态坐标的更新仅使用自己的上一状态和自己的 value/marker；没有跨 source 或跨 episode 聚合。sink 的四个数值坐标仅由 receive 解码的两个选中 source 的 payload 改变，H.predict 只接受这些坐标和 query。

head 对不同 query 使用两个预先拟合 affine head。这是显式写入的局部 query 路由，不是从目标中推断 query。新实验直接保留被观察的标量值，确实改变了旧 HCSN 的通信表示；它不能被描述为“未改原 HCSN 的 readout 终于恢复了缺失信息”。

template 决定使用哪组预选参数；law 只参与数据组织、验证要求和报告，没有一个 per-law fresh router。role permutation 在同一 template 的 train/valid/fresh 之间保持不变，因而这是新 episode 的检验，尚不是 unseen role permutation / topology 的泛化检验。

## 3. 离线 first/argmax 是否偷看未来

emitted[:,t] 在摄入 observed[:,t] 之前写入，所以它只依赖该 flow 的输入前缀0..t-1。

flags 用全数组 first=argmax(active) 表达，看起来像提前看完序列，但当前谓词存在逐步等价形式：

- event_t 为 active_(t-1)=1 且所有更早 active=0；
- retry_t 为 active_(t-2)=1 且所有更早 active=0；
- heartbeat_t 为 t mod 8=0。

有无更晚的脉冲不改变这些谓词在当前 t 的真假；没有脉冲时 exists 门控把 argmax 默认0消掉。因此在该实现内，emitted_t、event_t、retry_t 都对相同的本地过去前缀不变。它们可以流式实现，当前离线向量化没有给这些数值/发包决策引入未来值旁路。

这里仍是首次脉冲事件，不能把它扩大成多事件会话的可靠消息协议。文件内原 sampler 只产生一个 constant-valued pulse/flow，宽度至少2，正好符合构造。

## 4. 全部局部整数程序的范围证明

Q=2^24，B=3Q/2=25,165,824。归纳不变量是

    |value_state| ≤ B,       0 ≤ marker_state ≤ Q.

instant 直接复制已验证输入，满足不变量。

EMA 具有分母 b∈{2,8,32}、分子 a∈{1,7,31}，更新为 ties-away 整数舍入的

    (a state + (b-a) input) / b.

这是两个界内实数的凸组合。因为边界 B、Q 本身是整数，nearest integer 舍入不会越过这些整数边界。负号由幅值舍入后恢复，恰好是 ties away from zero。

最坏幅值中间分子为 bB≤32B=805,306,368；加上 b/2 的整数舍入偏置至多805,306,384<2^30。marker 对应界更小。故 int64 乘、加、abs 和整除均不接近溢出；写入 int32 的值也严格在合法域中。这同时排除了对 int64 最小值做 abs 的特殊风险。

gated 程序 active 时复制本地输入；inactive 时按 a/b≤1 衰减已有值；第二坐标为 marker 的历史 max。gated_hold 的 a=b=1 保持值精确不变。因而同样满足不变量。

FP32→Q24 的输入量化是声明的 nearest ties away，误差相对已存在的 FP32 值≤1/(2Q)=2^-25。代码先把 FP32 转成精确 binary64、乘2^24；在本幅值域内 floor(abs(scaled)+0.5) 不会跨过错误的整数阈值。非常小的值即使加0.5时舍入，也仍保持在正确 floor 区间。这个界不包括原 continuous→FP32 sampler 的误差，也不自动证明 float64 训练/预测头误差。

## 5. hold + event/retry 的可用性定理

设某 flow 的唯一常值脉冲在 step s≤36 开始，值 v 为已经量化的 Q24 整数。gated_hold 在摄入第 s 步之后把该值和 ever-observed marker 存入本地状态。

因此第 s+1 和 s+2 步的发送前状态都精确为(v,Q)。event 与 retry 是两个不同发送时刻；即使其中一个和 periodic heartbeat 重合，它只合并成该时刻的一包，不会使两个时刻重合。

在零额外延迟、每 flow 至多丢失一包、相关两条链接均选中、没有伪造或损坏有效载荷的条件下，两份副本至少到达一份，且最迟在 step38 到达。其后的 heartbeat 仍携带同一 held 值，所以不会被后续零输入覆盖。

这证明信息可用，不证明拟合 head 一定足够准确。它也不包含两包丢失、任意延迟、乱序、Byzantine source 或多个后续脉冲；这些不能从当前测试通过直接外推。

当前 drop_first_event 恰好只删除每 flow 的唯一 event-marked packet。若 event 与 heartbeat 重合，删除的是合并后的同一包；retry 标记不同，不会被这条规则一并删除。代码与“丢一包”构造一致。

## 6. delay3 下的受限视图下界

40步索引为0..39；消息发送在摄入当前输入之前，固定延迟3步。

late law 的 A onset 为35或36。s=35 时，最早携带A的包在36发送，可在39到达。s=36时，最早有效包在37发送，要到40才到达；retry38→41也越过截止时间。任何同样遵守“发送先于摄入”的策略，即使 dense，都不能在step39前通过 payload 传来 s=36 的A。

在理想独立 law 中，query选择A的概率1/2，s=36的概率1/2，A与其他可见payload独立，因此期望 MSE 至少

    (1/4) Var(A).

若 A~Uniform[-1.5,1.5]，这个总体下界为3/16=0.1875。它是明确未训练的 delay stress 场景的因果限制，不是任意 finite fresh 误差必须≥0.1875的断言。periodic8 还有更强的0.375限制，见下一节。

一般地，若有 L+1 份相邻时刻副本、固定额外延迟 D、最多丢失L包，则保守到达保证需要

    s + 1 + L + D ≤ deadline.

当前 s=36、L=1、D=3 要求 deadline≥41，即至少覆盖0..41共42步。若继续固定40步，则必须缩早最晚 onset、降低时延/丢包要求或修改观测/发送时序。单纯扩大 decoder 或更换优化器不能跨越这个条件。

## 7. periodic8 的因果下界及 scope-hash 限制

periodic8 只在0、8、16、24、32发送；A 到35/36才出现。所有列出的局部程序都从零状态开始且前缀因果，因此从A源传出的最后一份 payload 不含A值。

设 Z 是最终传给 head 的四个 payload 坐标，T 是在独立训练/验证资料上冻结的所有参数。若在随机模型中

    A 与 (Z,T) 在 query=-1 分支独立，

则对任意仅使用(Z,query,T)的解码函数 f，

    E[(A-f(Z,-1,T))² | query=-1]
      = Var(A) + E[(E[A]-f(Z,-1,T))²]
      ≥ Var(A).

另一 query 分支的损失非负，所以总 MSE≥Var(A)/2。这个下界不依赖当前 affine head 的容量；它可以推广到任意具有同一受限数值输入的 decoder。

**不能推广到可自由读取整个原始 packet 的 decoder。** 当前 scope 是 SHA256(source_file_SHA + row)，source_file_SHA 本身绑定整条未来 source 序列，包含A。它是未来A的函数；哈希难反演并不等于信息论独立。包头中的scope/profile/flags/sequence也没有进入H.predict，代码因此仍满足当前受限视图的无旁路前提。但“完整packet receiver无A信息”或“任意header-aware decoder都受0.375限制”都不是已经证明的命题。

类似地，候选选择进程、生成器或主机能读取完整 source、public seed 或别处的标签文件，不在此解码器接口定理范围内。公开 synthetic HMAC key 也不构成对恶意主机的保密或不可伪造保证。

## 8. 连续 law、FP32 law 与固定 seed 的区别

原 sampler 调用 NumPy uniform 后 cast 为 FP32，target再转成FP64。因此精确问题应先写成 Var(A_FP32)/2，而不是把连续均匀方差3/4当成该固定有限数组的精确方差。

NumPy 2.0 官方 uniform 文档也明确其浮点 affine 变换会受舍入影响，甚至一般参数下上端点可能包含：
https://numpy.org/doc/2.0/reference/random/generated/numpy.random.Generator.uniform.html
这份文档不是固定 seed 独立性或某一批数组方差的证明。

### 8.1 现有保守方差界是正确的

若 U 真连续均匀[-B,B]、A=RN32(U)、|A-U|≤ε，则

    Var(A)-Var(U)=2Cov(U,A-U)+Var(A-U).

用 |U|≤B、|A-U|≤ε 得

    |Var(A)-Var(U)|≤2Bε+ε².

B=1.5、ε=2^-24 给出 addendum 中的半方差误差界1.5ε+ε²/2。它是一个正确的保守 bound，不能与实际 seeded PRNG 分布的证明混为一谈。

### 8.2 对“连续均匀再精确RN32”还可以求出精确半方差

这段是附加数学结果，不使用任何 fresh 数据。

对相邻两个非负 FP32 数 a,b，间距Δ=b-a。在区间[a,b]上，nearest rounding 的平方输出积分为 Δ(a²+b²)/2；真实 x² 积分为 Δ(a²+ab+b²)/3。二者差恰为 Δ³/6。tie点的连续概率为零，round-to-even 不改变积分。

[0,1.5] 的端点都是FP32数；按所有相邻间距求和。subnormal段贡献2^-424；完整binade e=-126..-1各贡献2^(3e-46)；[1,1.5]半个binade贡献2^-47。令

    S = 2^-424 + Σ_(e=-126..-1) 2^(3e-46) + 2^-47
      = (9/7)2^-47 + (6/7)2^-424.

分布对称、均值精确为0，于是

    Var(RN32(U)) = 3/4 + S/9,
    1/2 Var(RN32(U)) = 3/8 + 2^-48/7 + 2^-424/21.

半方差相对0.375的偏移约5.075305255429287e-16。独立 Fraction 计算逐项验证了有限几何和与闭式完全相同，不是抽样估计。

该精确结果依然只属于“真连续均匀再精确RN32”的 law。实际 NumPy double 格点、浮点 affine 生成、固定 PCG seed、同一PRNG流内各变量和不同派生seed流间的关系，不由这个积分证明覆盖。若未来单独证明生成器与连续 law 的CDF差或耦合界，可以再把它传播到离散FP32方差；本轮不伪造该缺失证明。

### 8.3 不能要求 finite fresh MSE 严格高于总体下界

即使理想独立采样假设成立，有限数组的 MSE 也可在总体下界之下波动。固定种子下数组是确定的；若不指定 seed 的随机分布，便没有可自动套用的独立性定理。当前模型接口不读取 seed 和 metadata，阻止的是特定数据旁路，不等同于证明公开PRNG seed隐藏或不可推断。

此外，query通过打乱平衡向量产生：总体/每批比例平衡成立，但不同episode的query并非独立伯努利。对单episode总体下界没有问题；若需要 finite-sample concentration 或独立试验计数，必须另外处理这个条件化结构。

## 9. selection 与 fresh 分离

源码的顺序是 qualify → fit → prepare → predict → grade，各成功阶段用完整文件hash closure固定。fit 的候选枚举只访问 train/valid 的数值数组；SELECTION 在fresh生成前固定。每个候选的 head只在normal训练视图上拟合，valid在wide/late×normal/drop_first_event四个组合上评估。

选择规则确实首先要求四个valid MSE都≤0.02，再按平均发送字节、最坏MSE、lexical ID排序；无eligible时采用最小最坏MSE并标失败。每个policy另固定同规则候选。fresh代码只读取已固定SELECTION和all_heads，不再调用H.fit，也没有根据fresh结果筛选candidate。

数目可从循环直接核对：

- 每template：7 programs ×4 policies ×21 pairs ×3 λ =1,764 candidates。
- 6 templates：10,584 candidates；每candidate两query heads，共21,168 affine head fits。
- 主候选必然也是某一policy的最优候选，因此5个role标签去重后是4个不同policy candidates/template。
- 6 templates ×2 laws ×4 candidates ×3 faults =144个fresh view；每view1024行，共147,456次预测。
- 独立生成的fresh episode只有12,288条；不同candidate和fault复用同样episode，不得称147,456条独立样本。

这些是源码计数和阶段接口审查，实际执行数量仍应以parent已归档的phase receipts核对。本审查没有读取fresh结果来确认或推断MSE。

## 10. 新 predict_only 与旧入口的区别

原 run_study.predict 对prepare调用 checked_phase；该函数会遍历closure.files并对每个文件读字节取hash，所以会打开labels和owner metadata。虽未decode为目标数组，也不符合“不打开fresh label文件”的更严格声明。Parent在首次预测前发现并保留原入口未执行记录，这是有效的接口修正，不能倒写成原入口从来没有问题。

新入口：

1. 核对完整prepare closure文件本身及其哈希；
2. 仅验证允许的manifest文件和source NPZ字节；
3. 验证FIT_BINDING、source SHA和source schema；
4. 注册实际Python open audit hook，限制该fresh目录的文件名白名单；
5. 尝试打开一份labels和一份owner metadata，要求两次都抛PermissionError；
6. 只把白名单source的4个receiver坐标与query传给冻结head；
7. 在EXECUTION/BINDING记录新runner SHA，并用原seal固定prediction输出。

允许读取的DATASETS/CLOSURE里含文件名、hash、template/law等meta信息；这不等同于隐藏了所有metadata。代码承诺的是不打开label/owner内容文件，且不把这些manifest值作为数值特征。实际manifest可以知道某份label的hash；它没有被送入head。

guard.root 使用resolve，候选路径使用absolute，且整数fd打开事件不在这个pathname guard的处理域。故不能宣传它防御任意别名、symlink、../或fd绕行。对于本轮冻结代码按同一dataset路径生成的受控、单层文件名，source hash/schema以及两个真实拒绝探针提供可审计的应用边界；这不是OS隔离或独立管理员制度。

Parent后续报告新predict成功、两次private-file打开被拒绝、实际private文件打开数0。此处明确是parent提供的执行结果，本审查未重新执行预测。

## 11. transport、算术与费用的剩余边界

receive 检查长度、允许source、HMAC、magic/destination/flags、scope/profile、发送时间≤到达时间<40、sequence及replay、payload范围。wire_view 真正pack/authenticate/queue/unpack后更新sink；offline_view只用于结果一致性检查，出错就失败，不将offline结果作为fallback送给head。

delay3 的offline保留发送step≤36，与真实队列中arrival=step+3≤39一致；固定延迟保持同一flow顺序。drop_first_event的offline mask和wire删包条件也一致。

116 B是实际应用packet的84 B body+32 B tag。lost和late包仍计入sent/encoded bytes。两个链接、rise1_retry每flow最多7包，故每episode最多14×116=1,624 B；dense为80×116=9,280 B。heartbeat和event/retry重合可以减少实际数量。这是应用编码成本，不是测得的网卡/TCP/TLS流量或分布式吞吐。

codec计时从local_traces之后开始，因此不包含局部程序仿真或head预测；完整outer process计时才覆盖更多阶段。研究应继续分别报告，不把codec片段当成端到端训练速度。搜索阶段只使用offline views，没有为每个候选实际认证所有模型包；协议对此已披露。

heads.fit 的真实Gram是带4个正ridge惩罚和未惩罚intercept的5×5问题。在每query组非空时实数Gram正定：对(v,c)，二次型为mean((Xv+c)^2)+λ||v||²，非零(v,c)不能为零。当前平衡query保证组非空。它仍使用NumPy float64 solve，有限输出检查不等于native residual/condition certificate；本轮没有复用之前新Neuron ridge资格API。

Parent报告matmul的FPE warnings以及全147,456行独立scalar复核通过。不能据此猜测是无害sticky flags，也不能把warning自行删除。本审查没有重新检查这些实际预测数值，根因/容差/完整stderr应在parent数值证据中保留。

## 12. 对原目标的含义

本实验可以回答一个具体问题：当旧receiver缺失可恢复的局部原值时，改为本地保留值并用事件/重试发送、再从有限候选中学习相关链接，能否在相同任务中用更少编码字节保持质量。这里有明确可证明的信息到达条件，也有不能靠优化器弥补的时序下界。

它尚不能回答任意agent轨迹如何形成共享抽象、神经组织如何在非平稳任务中自组织、多个教师能力如何组合、训练是否具有长期扩展律，或者谁有权因某条轨迹获益而获得PoUW奖励。有限候选的离线有监督选择、固定synthetic任务、明写的gated-hold inductive bias，需要继续和原目标区别记录。

在当前有限范围内，没有发现要求修改已选head或重跑fit的阻塞问题。最需要修正的是报告的定理作用域：受限payload视图、理想/FP32/固定seed三种law、delay3不可达事件，以及应用级文件边界。所有这些都能在不接触fresh标签、不改候选的情况下准确说明。
