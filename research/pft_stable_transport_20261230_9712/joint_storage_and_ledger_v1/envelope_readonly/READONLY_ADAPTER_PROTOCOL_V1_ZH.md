# 现有 C/D 多坐标账本：一次只读实例协议 V1

状态：源码与合成资格准备；真实运行须等待 root 审阅该适配器 freeze。
不得因本文件存在而读取实际 NPZ 或提交实际进程。

## 输入与固定上下文

唯一解码的实际 archive 是既有 JOINT_SCALE_ANALYTIC.private.npz，固定
SHA256 e698ea5a5e3697c9ce0dadb83aef0fe3c3d763f79706df6661b82b50fc728b19。
只解码 C、D 两个 F64 数组，均为 42×764；分别验证完整 array record。
原输入 NPZ 与 FIXED_COEFFICIENTS NPZ 只做前后文件身份哈希，不解码。
因此计划为三份实际 NPZ 文件经过 raw hashing、一份 archive 解码、
两个数组加载；不得把“只解码一份”写成“只读取一份文件”。

input manifest、原 construction manifest、原 source manifest/protocol、
global manifest/freeze、strict freeze/protocol，以及既有 ledger source
freeze 与资格结果均固定。展开原 producer source manifests 的全部源码
记录，但不执行原 producer、提取器、优化器、候选构造或 forward。

Context 的 parent 来自已绑定 global manifest 原始十字段 parent_id；
basis/gauge 身份由同一 analytic archive 的 K、gamma0/gamma1、原 head
记录及固定 a0/a1/v/w coefficient records 联合绑定。全程不重新计算 K、
gauge、basis 或任何权重。rows 精确为 4..767，顺序固定。

域按 root 指示为 [0,1]，kappa_j(u)=max(0,max_i[6−Cij−uDij])。
零线在中央、四分片及撤销参考路径均由同一冻结内核显式加入。
u=0 仅是仿射约束包络的闭域端点；head 的 1/u 不在本任务求值，
不据此声称 u=0 是可存储权重或完整模型的可行参数。

全部 F64 元素按其精确二进制实数转为 Fraction，随后精确计算 alpha=6−C、
beta=−D。禁止先用 F64 减法产生 alpha，也不使用浮点断点或 tolerance。

## 固定计划与操作数

四逻辑 shard 的约束行索引固定为 [0,11)、[11,22)、[22,32)、[32,42)。
这些是同一源 archive 的本地逻辑分片，不是物理节点或运营商数据。
恰好六次 prepare_batch：中央全集一次，四分片各一次，撤销 shard1 后
的独立中央参考一次。没有全排列重放，没有优化 u。

恰好三次实际本地 CLI：

1. 正序添加 shard0..3，再重发 shard2，共五条操作；最终 visible 与
   中央全集 canonical 完全相等，重发前后完整 State 身份不变。
2. 反序添加 shard3..0，共四条操作；最终完整 State 与正序相等。
3. 从正序完整状态撤销 shard1、重发旧 shard1、重发撤销，共三条操作；
   最终 visible 与独立中央排除 shard1 的 canonical 完全相等，迟到添加
   和重复撤销不改变已撤销状态。历史 Adds 和墓碑按既有语义保留。

共十二条 CLI 操作。比较为规范精确结构相等，不用采样近似替代。
完整中央参考、消息、状态、CLI 输入输出含实际系数，只保存 private
artifact，权限 0600，后续进入 Library private 包；不提交 Git。
公开结果仅含身份、计数、聚合段数、字节、成本、相等断言及范围。

## 预算、身份与失败

先沿用既有 ledger 默认预算，不扩预算：768列、每批每列128原线/段、
union每列8192线、global每列4096段、4096-bit Fraction、每API五百万
work units、raw8MiB、payload2MiB、state4MiB。42条线加零线每列理论
最多43段；各 shard最多12/12/11/11段。域裁剪不会增加段数。
预算包括中间有理数，任何超限均保留失败及部分计数，不临时扩容。
实际各消息/state/CLI frame bytes 在提交 CLI 前测量并过门，不能仅以
原始 C/D nbytes 估计文本包络大小。不同字节或 work 预算是新 Context。

外层唯一进程组：单 pinned CPU，threads=1，nice15，每进程512MiB
address-space，180秒CPU/wall，单文件8MiB。三个 CLI 串行各至多55秒，
继承 pin/limits；外层 wall 超时终止整个组。所有 attempted/completed
及 finally phase timing 必须在异常时保留。不得重提未知终态任务。

源文件和输入文件先全部按身份核验，再读 archive 内容。按唯一 pathname
哈希，记录 binding keys 与不同 pathname 数，明确 aliases。最终对全部
绑定逐项复核；单个复核失败不得中断剩余项的采集。before/after不一致或
任一 CLI/比较/权限/预算失败，整体状态为 failed，保留已生成 private
证据和真实成本。输出目录必须新建，不覆盖旧结果。

既有 CLI 的 json.loads 不拒绝原始 JSON 重复 object keys；其严格 codec
是解析后字段资格。适配器只产生 canonical JSON，独立解析输出时拒绝
重复 keys；不把旧 CLI 扩称任意 wire 重复-key 拒绝或身份认证系统。

## 成本与准入

记录完整 child-tree wall/CPU、waited-process RSS、各 CLI wall/CPU/RSS、
阶段计时、原始 decoded nbytes、消息/状态/frame实际字节、全部 core trace。
hash reader 的实际 read 返回 bytes 单独计为 instrumented binding bytes；
模块导入及其他未插桩 I/O 不算入该数字，不宣称测得总逻辑/物理 I/O。
编码 bytes 不当作真实网络流量，四逻辑分片比较不称为去中心化训练。

先冻结并执行一次独立 synthetic binding/runner 资格：小 C/D archive，
metadata交叉绑定、文件/array SHA错误、shape/dtype/nonfinite、source/final
identity失败、无覆盖、CLI失败/错误返回的部分计数、固定context及
canonical JSON、完整小矩阵三CLI路径。不得读取真实 NPZ 来完成资格。
资格通过后提交最终 source/input/context freeze，等待 root 审阅后唯一
actual。候选构造、模型 forward、优化、网络分布式实验始终为0。
