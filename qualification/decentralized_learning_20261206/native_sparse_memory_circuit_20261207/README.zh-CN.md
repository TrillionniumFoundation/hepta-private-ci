# 原生稀疏记忆 Circuit：现有 CellHead 训练、实际消息与独立 fresh 评分

## 本轮结论

新原生profile在六个事先冻结的位置模板中全部选中两条真正相关的流。6144条独立fresh episode，normal与丢首次事件包的24主组全部达到预注册MSE≤0.05；最差MSE4.466175100101276e-9。每个模板均选择FirstEventRetry，使用两条流的四个实际接收Q24坐标，加query路由到现有CellHead。

主候选平均1597.2467447916665应用字节/episode，dense为9280字节；减少82.78828938802083%。这是实际编码字节统计，没有测量物理网卡/多主机通信。发送后被丢或迟到的包仍计入。

delay3压力12组只过6组，late六组全部失败：MSE0.15205417889643866至0.23058937469388224，均值0.1858202470870892；dense在相同late输入上同样失败。晚到A在36出现、37最早发送、40到达，而当前deadline为39。训练不能补回未到达的信息。本轮保留这个失败，没有fresh-guided重选。

该任务是明确设计的局部hold、有限选边、两路query标量预测。它不是通用文本模型、真实用户群体、自发组织演化、外部teacher融合、Evaluation owner或PoUW；所有native observations均DENY_ALL。

## 真实代码和测试

基线为upstream19abea1ce8eada2716361c87f8113f1af3b7c227的精确codex-rs树97921812e7b0c4b595ad429f4a0441500a7efc5b。本地基线aec41debd0e940cad7d0cd0ea55d83c1d7365a83只在根目录.github/qualification投影上不同，来源记录在BASELINE_PROJECTION.json。

新增library profile hepta.neuron.sparse-memory-hold-q24-message-v1：七个source ID、40ticks、两源receiver、四个发送policy。source只摄入自己的value/marker；先发送上一步状态，再摄入当前输入。状态只保留最近一次active值；不同来源不能直接抄入sink。实际116-byte HNM1消息包含source/destination、序号、tick、flags、episode scope、profile、两个i32 payload、32-byte HMAC。receiver在修改状态前核对完整编码、认证、域、时间、replay/out-of-order和数值界；无效输入不改变状态。fixture keys为公开确定性synthetic keys，不声称用户身份或Byzantine权限。

Stage A source9294690602fce1ea3c6105a898e5b4fe5130819d，实际just test --locked --offline -p codex-hepta-neuron运行442项/4个binaries，全部通过、0skipped；Nextest632f248a-655f-4c64-b50f-c761899e1c73。六项新测试覆盖独立Python golden HMAC包、因果前缀/原子拒绝、onset0..36与五幅值丢包恢复、late+delay3、认证后坏字段、replay/domain。完整stderr SHA997131fa7d98398d7bed680f3f35c8da2da7a9ebe834f31e62f79e3e83064fd2。

真实runner source d620c55017bec4a4cab7cf6fc298f12bd2dedf94，codex-rs956c9144e989c8390a138671abc36100fbdd9fd3。另2项example测试通过，并实际构建2528008-byte debug本机可执行文件，SHA7d2aa7f57e14c64a63501c7c97416247ba75f6e4c30496b0bb3bce88b321399c；它是本轮真正执行的macOS arm64程序。

实际fit调用未经替换的fit_cell_head_ridge，SUM-ridge λ0.01、bias及parent prior均参与，两个query head各4个特征，每head256训练行，generation2。action/value拟合同一目标，uncertainty冻结Q/2、abstention阈值Q。实际预测使用原Q24 evaluate和原codec，未用Python浮点模型代替。每个候选head的cell/encoder identity固定绑定task、pair、policy、query；错误pin、夹带labels、改pair后重新hash模型实际拒绝。

## 预先冻结的协议和顺序

模板66231/66239/66247/66311/66319/66323，七源中两源相关、五源独立decoy。原任务采样器original_policy.py逐字节保留SHA bd9fe3668265f785c41d73bf9196511b669415e619e599f5479c655a500ae78e。训练3072、验证1536、fresh6144独立episode；训练前冻结全部seeds、角色置换、样本数、目标和选择规则。详见PROTOCOL.md，不将确定性seed当作秘密或独立随机数学证明。

4policy×21pair×2head，每模板84候选/168fits，共1008次主fit。每个候选的训练和验证都真实pack/HMAC/queue/accept；没有只用线下wire-count估算省掉搜索执行。四个validation MSE均≤0.02才合格，选最少平均发送bytes，再最坏MSE，再lexical ID；每policy的候选同时冻结。另有独立小fixture168fits；example单元回归1fit，crate原有测试内部fit未并入实验调用总数。

| 冻结边界 | 不可变身份 |
|---|---|
| 实验协议源码 | commit97bafb664cfd2a3da7edbe6b1fb698481cc1186b |
| 实际OS/原生负控制资格 | closure5b6643fa61fd9919f1cd2ed61e96caab913cf91dc97ff788620b74e4718ae49a |
| 六模型及完整训练证据先封存 | commitf655707b74c436a133da5afb8235a2e9a228b306；fit closurefe555c307c5068bb1e59a278bec935e61fa22614c85ad81751b294c81133ce25 |
| fresh生成 | closure178835574170d3a86be1d41dc77026f1a358d5227bbd907f8863cdb8685c83de |
| 预测先于评分封存 | commit5f509a7a90c4913488d4388612c47599c354112a；closure8524d8a7fd8053b3da23fb4674a3d478175a7b8337ac0066fbd1e2867bc8e39a |
| 独立整数/通信复核 | closurea780f02f6c7f844eb92902ce86853f961909b765f39e63fffd74847e05ef033f |
| 最后打开labels评分 | closure1e6a8265288e7252e900bfe416ef0dda3a2c7a5f4918e0e89d956b695406235b |

episode scope hash固定namespace/template/phase/law/row index，不含未来source值；外部整文件SHA仅用于文件pin，不进入数值head或包header。新profile修正旧Python包把整份未来input hash放入scope的问题；不能倒写旧结果。

fresh预测由12个独立native进程执行，只传model/source及byte pins；macOS profile拒绝fresh/private整个目录的file-read-data并禁止network。每次实际启动前，以隔离Python -I -S probe确认model/source可读、labels/owner读取分别PermissionError；12probe/24实际拒绝。close_fds=True，没有继承label文件描述符。该profile允许其他默认操作，是针对private路径内容的边界，不是恶意主机/default-deny全机沙箱。初次default-deny探针连允许文件也abort，按失败保留；第二次边界及真实native资格均通过。

## 独立实现核验与质量

全部144预选policy/fault视图共73728行，复用6144条episode；不能当73728个独立样本。独立Python实现从最后可见事件解析receiver状态，再用整数dot+bias与向零截断复算所有head值，全部精确一致。它还核对每视图sent/delivered/lost/late/bytes及每个首episode的实际struct/HMAC包；复核不读取private labels。不是形式化编译器/硬件证明。

| policy | wide normal | wide drop | late normal | late drop |
|---|---:|---:|---:|---:|
| EveryTick | 6/6 | 6/6 | 6/6 | 6/6 |
| Heartbeat8 | 4/6 | 1/6 | 0/6 | 0/6 |
| FirstEvent | 4/6 | 2/6 | 4/6 | 0/6 |
| FirstEventRetry（主候选） | 6/6 | 6/6 | 6/6 | 6/6 |

表为每组MSE≤0.05的通过数，完整MSE/连接/成本在AGGREGATES与原RESULTS。各policy按自身validation选pair，因此差异不一定是只改发送策略的单因素效果。主候选wide平均1570.4934895833333bytes、late1624bytes，六pair为0-2、2-3、5-6、2-3、1-6、4-6，评分时才核对隔离角色。

零延迟、每流至多一次丢包、最大onset36时，首次消息s+1、重试s+2可在38之前恢复held value。一般必要到达条件为s+1+L+D≤deadline；s36/L1/D3要求deadline≥41，即至少42ticks。当前40tick合同不满足，不能靠扩大decoder或更换更新算法消除这个信息障碍。当前实现/实测的具体loss mask是drop-first-event，并非任意多次丢包或任意分布式网络可靠性证明。

## 完整成本与训练优势的含义

实际整个fit外层318.504725875秒（内层318.390337791秒），predict48.618852125秒，reference5.361466625秒、prepare3.064808291秒、grade0.177675958秒。加单独qualification，六不重叠phase outer wall合计378.232680124秒。编译/test/style/失败OS探针另列原记录，不能抹掉或与嵌套时间相加。

主搜索实际编码14,923,632包/1,731,141,312字节：训练7,462,008包、验证7,461,624包，验证其中197154包模拟丢失。codec段合计298.512998697秒。1008fit收据时间合计2.195643812秒，其中solver合计0.011112530秒；这些是嵌套区间，不能再加到318.505秒。fresh所有视图另编码2,131,755包/247,283,580字节，41.970568414秒codec。消息在本机模拟传递，未声称有1.98GB网卡流量。

debug二进制、目标函数、样本数和搜索执行方式与旧NumPy实验均不同，不能直接拿其4.75秒做速度比较，也没有相对BP的基线。本轮的具体发现是：在这个实现/构建下，重复消息编码认证比solver更昂贵。下一步应以同输入/同目标的release基线、实际完整成本和数值一致性检验，研究复用受检接收观测；不得只挑一次权重写入耗时宣称整体优势。

物理网络、能耗、恶意主机、编排全部研究工时、跨用户权限、独立评价/预算/奖励不完整，full_cost_completeness=false。既有原生Memory/Artifact授权CLI是另外的切片，此研究runner没有借其名称取得当前ModelUpdate或训练收益资格。

## 发布与复现范围

受验源码、实际binary、全部inputs/labels/models/候选/预测/closure、完整stdout/stderr、原探针失败及成本保存在EVIDENCE.tar.xz，MANIFEST逐文件记录SHA与大小。平铺README/PROTOCOL/关键结果便于review；原目录/argv在archive中保留，复现时需显式映射host路径。完整源baseline从所列Git提交获取，新增源码逐文件绑定，Cargo.lock与manifest保留。

按仓库AGENTS完成just fix -p codex-hepta-neuron与just fmt，返回0；只改变library sparse_memory_hold.rs格式。格式化commit b60ba75e685ab6cf2058aead416fa9f217d13f35、codex-rs a86b58bd67e41ae60a1c85f4011ff42752915a44；原实验codex-rs956c9144…和受验binary独立保留。没有格式化后重跑测试，未声称全上游仓库测试或Bazel资格，未增加依赖或改lock。

实际流式组件、原生头训练/推理和固定任务的通信保真已在有限范围内成立。真正用户在线循环、任意拓扑/节点失效、自发结构学习、共享生成表征、独立用户和teacher权限、全成本/贡献/采用/PoUW仍是后续任务。
