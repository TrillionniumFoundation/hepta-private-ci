# PRE_RUN_PROTOCOL_V2 — Copy15 retained storage 新 profile

状态：SOURCE_ONLY。这个文件不构成执行许可；ROOT/Natural 先审源码，runtime 才可在单独最终 RUN/运输门后执行一次。原 Copy15 的 source、16门实际结果和现有出版物不变。

## 1. 冻结问题

只处理同capture、batch1 image28×28/video32×32、原4轴 full limits=(2506240,10,476,52288)、32 owner ops、4MiB retained 的新序列化 profile。固定8槽/15计划、原费用不变。当前付费决策点是 setup 完成后的 controller+decision 双pending；没有中途重新规划。

新编码 HCSCF32 typed-tree 是新格式、独立新身份。原 ZIP快照/旧resource Binding 不允许伪装成本格式。BindingScope 保留原完整5字段，并明确包裹 resource_profile_digest；新bridge register/restore/verify_local核全四成员。新的execution/selector generation由未来pruning factory显式绑定，本候选没有实现该factory或5-plan selector，不能声称已经完成剪枝或执行资格。

## 2. 固定资格

唯一完整入口预定210条，44拒绝；没有结果驱动删例、改阈值、追加训练或重试：

- 150条阶段schema例：3image模式×5video前缀×(8槽+cleanup+close)，每条对image/video两完整payload往返。
- 3条最大decision/proof与两种emission例。
- 3条真实原JointOwner正例：普通双pending、setup空outbox已ACK、setup后真实全成员restore再双pending。每条读回180行全部前缀和全部原账，不能用mock dict作为owner。
- 6条同实际Torch2.9.1+cpu的CPU F32位往返，含正/负零、最小subnormal、最大finite、copy/learned/video状态和metadata。用原state_codec.tree_digest独立比较，检查全部storage无hidden backing。
- 1条实际codec attempt/complete计数。
- 3条实际原类方法来源正例（两处声明no_grad与一处未包装方法），以及8条隔离函数副本负例；不实例化原decoder，不调用原方法。
- 16条wire拒绝与20条真实owner拒绝（新增四成员各一条额外初态字段拒绝）。owner拒绝前后真实inspect逐字相等；故意损坏的ledger只属于独立disposable fixture，明确标注，绝不改已有数据库。

拒绝不返部分可用scope；所有输出authority=DENY_ALL。失败保存进入记录、主异常、secondary retention错误和所有已产生记录。Codec任何实际尝试均进计数，不以失败免除host工作。所有Owner夹具明确是owner-and-wire-only；未实例化原decoder，也未执行observe_producers。新增来源资格只核实际函数对象，另报actual_declared_method_origins_qualified；actual_producer_guard_qualified仍false。新profile的成功只说明编码/owner/bound功能资格；不说明原decoder重新执行、native质量、15→5 selector或完整setup净收益已经通过。

## 3. 资源与一次运行方式

建议后续批准合同：1个CPU affinity、CPU quota≤1、逐进程AS16GiB、当前真实cgroup memory.max=2GiB、自身PID属于该cgroup、RLIMIT_FSIZE4MiB。内部90s，外层120s整树截止。entry读回实际限制，不能从请求参数推断。无需媒体、训练权重或native ELF输入。不得加载或恢复任何旧实验数据库。

入口必须从source模块运行。由单独runner先固定资源、把新namespace父目录加入sys.path，按冻结basis_repo布置既有依赖，再调用：
    python -B -m shared_capture_copy_retained_v1.qualify_storage
      --source-root <本SOURCE根>
      --basis-repo <freeze中的唯一旧science_repo>
      --source-freeze <SOURCE_FREEZE_V2.json>
      --freeze-sha256 <最终SHA>
      --output <全新且不存在的私有结果目录>
上面的参数是接口，不是已发起命令或占位RUN授权。SOURCE_FREEZE列全新源与精确旧basis；entry逐件前后复核，不修改source/sys.modules中的旧实现。

本资格无神经forward/backward、参数更新、NDU根、ODE/数值参考、HIA/native、provider或Git。Torch的6条buffer/clone/finite/hash往返是真实Tensor操作，应据实计时；不是zero-CPU工作或原模型执行。

## 4. 产物与隐私

完整保留QUALIFICATION.json/PARTIAL.json、entry stdout/stderr、所有资源/源身份、原异常及临时fixture目录。fixture内新SQLite及副本均私有；不访问原owner。公开只给源、聚合/逐例JSON与哈希；即使fixture是合成数据也沿保守私有处理，不借此扩大白名单。

每个JSON≤2MiB；全部原件上限32MiB，任何超过均失败保留原件，不删除承诺证据或拆多job。正式运输须在其真实单job artifact caps内，含平台reserved位；本文件没有声称普通Colab或任何其他provider可承载该cgroup合同。

## 5. 后继实现门

通过源审后还须把支配证明记录与真实copy5 native value一起放进新decision schema的两个独立有界字段。源码上分别验证value≤65536、proof≤16384，不能把完整proof依赖留在未计量外部文件。旧payload没有该字段，必须新schema，不能给旧freeze打补丁或伪造未求解GroupValue。

仅在同一actual pending scope成立、所有真实资源条件成立且独立支配证明成立时，后继selector才可省略原10项。每次原始执行仍由JointOwner票据决定；ProofScope永远不是执行授权。所有prefix retained上界已有结构性证明；未闭合的是新selector/实际模型/真实codec路径的后继端到端资格以及它的实际W、host和完整setup比较。新边界不满足时返回unsupported，不退已尝试费用、不回滚owner余额、不静默再运行全15。

## 6. V2 固定新增来源门

在相同资源/截止、原195例不删除的前提下新增15例：四成员extra-metadata拒绝、三实际方法来源正例、八来源拒绝。总数210，正例166，拒绝44。八例依次为缺失wrapped、wrapped与closure目标不一致、两层wrapper、enable_grad替换factory、伪造wrapper文件名、内层code变化、内层globals副本、未声明方法新增wrapper。各例仅创建隔离FunctionType/装饰器对象并检查，绝不修改原类/方法/sys.modules或调用function。

全套先保留entered/原异常/完整实际grad-mode与方法metadata前后观察，再判定预期拒绝。包装对象构造不进入context，grad mode必须逐例相等。Torch源码编译用于读取CodeType，编译和来源哈希均为真实host工作，纳入90秒总计时；无新Tensor/forward预算。仍需单独ROOT源码门与runtime运输门；本文没有授权任何运行。

V1的195例尚未执行，不把V2新增来源门称为补跑或已通过。原V1 source/manifest/候选/作者回执逐字复制到 source_history/source_v1 并保留在原目录。
