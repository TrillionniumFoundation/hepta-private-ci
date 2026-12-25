# Baseline forward reuse：最小源码候选

## 当前身份和范围

父科学源码是 25bf188261c28bd02aff01ad4dbac23101ae6a3a 的124文件冻结树，SOURCE_FREEZE 为 20410 B / 5540ccc6723ea595efeb5ac7588e2483a19d26550239e0721bdc3266055e434c。
本目录是独立 source-only 核心审阅稿；execution_ready=false。未 import、AST、执行资格、forward、梯度、LP、科学端点或 Git。父树和全部实际原件不改。core_review_v1保留；本修订闭合独审发现的IO预留与首错保存边界。
发表理论为 research/ndu_completion_20261219/baseline_forward_reuse_20261222/theory_v1/THEORY_ZH.md，已按固定正常 ref 读取完整正文；本稿不是模型实际提速结果。

## 最小改动面

| 文件 | 责任 |
| --- | --- |
| source/baseline_state.py | 当前21角色、固定模型类/方法、模块和全局hooks、linear绑定、全局Python/NumPy/Torch CPU RNG、线程/推理/梯度/数值模式的语义身份；物理记录和逐行字节指纹 |
| source/baseline_blocks.py | 固定26个原始物理数组，沿原 NPY 解析和相同 ZIP 库存门解析完整已绑定卷，解压前显式预约；从保存整数权重构造 ReferenceNode，不重跑 q+ 编译 |
| source/baseline_io.py | 只读当前作业的完整闭合来源文件，普通单链接、完整EOF/SHA/首末stat；预留字节后才读取/解压，实际返回与cleanup分别留账 |
| source/baseline_reuse.py | 首个完整trial的32卷文件及TRIAL_RESULT/MODEL_ROLES作为唯一来源；未完成不得ready；命中按32行只读；无fallback |
| source/endpoint_pass.py | baseline走来源或命中；candidate仍调用原 endpoint_row；两角色仍调用原 cheap scorer/law/metrics 和原 CE |
| source/backtrack_runtime.py | 原10条实际witness不变；命中trial的role-copy由2069变1045，全部恢复和关闭门不变 |
| source/backtrack_prototype.py | 原24槽k-major和Search首过规则不变；每seed首个trial关闭后登记来源；保存缓存IO/未完成事实 |
| source/staged_work.py | 实际来源和命中计量分开；命中不冒充forward、Dense、节点编译或参数copy；cheap/CE证明工作保持真实重算 |

## 原始字节与状态

每个seed的第一次完整trial产生512行、16个ARRAYS卷和16个TRACE卷。TRIAL_RESULT、MODEL_ROLES、所有卷全部实际写入/fsync关闭，模型和observer恢复成功后才登记ready。
科学门拒绝的完整trial仍可作为baseline来源；资源或恢复失败不可以。来源固定为该seed第一次trial，后续不得换来源、重算或用另一缓存命中递归充当来源。
每个命中完整读取来源NPZ和gzip原字节，核原SHA与普通单链接身份；消费完整32行及gzip EOF。逐行同时绑定seed、ID、输入/teacher原字节和标签。
26个物理数组每行171952 B；重建后的NumPy数组是独立copy。保存数组的精确counts、images、logits、features、leaf语义不经浮点重构。
来源节点中的整数weights/total产生精确Fraction p；原endpoint.validate再次核概率字/计数/完整表格。原score_row、history_law、paired、512行均值、CE fresh-pair顺序和向外舍入图均保留。
标签和teacher仍只用于离线scoring及来源身份，未送入model/actor的live特征。
固定源 JointLowCost.draft/mlp/linear/context/features 及 row_ops 只读给定参数、buffer和输入；没有随机抽样、时钟或账本状态作为生成输入。
EndpointLedger仅临时替换linear并记录测量；BiasEdit仅copy指定64 bias并恢复。禁止已有instance方法覆盖、模块/global hooks和梯度状态。复制次数不同导致的Tensor内部版本计数没有进入这条无autograd固定图；不能把该声明泛化到任意PyTorch模型。
每次来源执行前后以及命中前后核同一语义状态。共享Python状态、局部generator或额外可观测写效应若以后加入，必须重新建立合同；eval()本身不是纯函数证明。

## 真实费用与资源边界

原物理路径MAC仍按完整q+ law和320叶费用重算；缓存不把这项科学门的baseline MAC置零。
原10条witness每trial都实际执行。origin trial仍1024端点；hit trial只有512个candidate新端点，另512个明确缓存引用。
原24trial逻辑上界不扩。来源数恰3、命中最多21。H/owner/child时间、2GiB内存、4GiB输出、start6GiB和keep256MiB保持父计划；新增缓存读取另登记，未隐藏在forward MAC中。
缓存读上限：900次完整文件读取、8GiB累计；NPZ最多336、选定NPY成员9408、解压读取3GiB；单压缩文件128MiB、单trace行16MiB/整卷原始128MiB；检测行/卷越界与EOF所需最多1 B sentinel另外明确记录，不能悄悄多读一个16MiB块。
按闭合路径最多878次完整文件读取：SOURCE_FREEZE首末2；3×34来源首末204；21×32命中672。这个是调用上界，8GiB数据门可先耗尽；资源不足为incomplete，不保证所有24槽完成。
所有读取、解压、SHA、Fraction构造、scoring和父端比对的实际CPU/wall另报。当前不新增独立缓存文件，来源就是本次完整trial已有证据。
如果实际重现原16trial和3个选点，静态新forward MAC预计为6290280448（原10592931840），调用9888（原16544）、Dense3736864（原6292768）；这不是观测值，也不保证墙钟加速。
原上游4608 reverse API仍计账；本候选不产生新reverse。CE阶段不缓存，实际计数必须由新结果核，不能先写成相同。

## 必须完成的父端与运行接线

1. saved_rows须分别验证origin实际dense和hit来源。hit只引用同seed较早完整trial，校验物理记录/26数组指纹、状态、完整节点以及重算metrics；不得沿旧 SavedWork 把hit当新forward。
2. saved_hard_mac_arrays原18选定成员扩为37：额外19个baseline物理成员。完整18旧门、整数q+成本、payload和reward键不删；新增开销按实际成员重新登记。
3. hard_mac_work_registry须核每trial512/1024实际端点、全部原cheap/CE计数、缓存引用数及实际来源读取；原未知字段拒绝门保留。
4. staged_history须以父已通过的staged实际16trial为历史；比较全部cheap逐行负项、三个完整CE的原区间、24槽和3选点。baseline hit比较已核来源的语义forward指纹，不能要求不存在的新dense记录；candidate仍全文比较实际dense。实际工作下降和CPU/wall分开记录。
5. 当前核心未改这些父检查器，故不能直接装配/运行。复用原88项入口/意图并补必要origin/partial/alias/key/IO/reuse计量边界，资格要绑定新current source，不能沿用旧receipt冒称新源已过。
6. 父旧legacy_gate仍要求libc10 nlink3；实际恢复是同原SHA、明确nlink1的新inode。后继明确接已通过的恢复profile；旧RUNTIME/legacy_gate和机械映射保持，不作monkeypatch或允许1/3任一值。
