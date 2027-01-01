# Native176 → 变量索引 ABI → Runtime Provider：源码接线 V1

状态：SOURCE_ONLY。本包未 import/编译新模块、量化实际 geometry、调用 HIA/模型或更新 ref。两份新源码是可审阅的数据边界适配器，不是已部署的 Provider。

## 1. 结论与当前证据

有可实现的接线，但不能将布尔 Provider 只改名为索引 Provider。Native176 实际候选是十二份三行权重；现有 Pythia Provider 只接受 route∈{0,1}、一份3×128 candidate和一个candidate_head。最小增量包括新 profile、packed body、12份patch选择、13种完整head身份，以及正常拥有者下的真实HIA调用。

本包已经写出两份纯标准库源码：

- `native176_geometry.py`：固定6528 B geometry→6272 B变量索引body；原24 B系数保持不解释。66对严格不交的整数门保证首命中可代替原全扫描/重叠拒绝。只按身份加载Native176新候选，不重新构造权重。
- `hia_index_wire.py`：准备现存`run_native_batch`的精确参数；验证完整原生返回、post-exit只读buffer身份、ABI与Core状态。模块自身不启动进程、不实现lease或授权。

真实可复用入口是`hepta.hia_agent_runner.run_native_batch`，不是自造mock。它已经有自有子进程、密封ELF、实际符号映射与只读buffer核对。但Runtime里尚未证明存在可导入且身份完整的Hepta调用闭包；直接`ctypes.CDLL(path)`不能替代该生命周期。

Root现已把Native176和Variable24新旧原件推至公共提交 **581196b68135359984db7028c2ce8c397344eb97**。Root亦已从该提交以base64完整回读22224 B ELF和13600 B object，关闭早先二进制GET缺口。本包不重复这次读回或任何科学。

### Native176实际：模型通过范围，HIA=0

运行53138931715/job164552028040，来源69484581c57cac09b493b52e65925f0df83f0212。当前只读取已保留JSON的身份和必要字段，没有解码NPZ或重算构造。

| 对象 | 字节 | SHA-256 |
|---|---:|---|
| MATCHED_NATIVE_RESULTS.json | 1111164 | 39ab3451f49791e4ab073f31374b56c13f29ef2210bc6c735643c182cc690fc2 |
| ROBUST_CONSTRUCTION.json | 1075036 | f612d9b7f06b0119d9e389dd512d698a7452f7fe58e87b47285fd3feb0d2d1b9 |
| 新十二份三行候选 | 18432 | b7b9ad7b51183facad448d451d29adc5bbbc4b47ac9f0f72e030af43eded924a |
| 原geometry | 6528 | 031175e7f2cb9608df42d478b2ae83315d795667e815989b42f0f9117be0f48d |
| 父三行 | 1536 | c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab |

原status为`completed_matched_pass_historical_drift`：176forward/2272位置、八个同进程配对门通过；historical=false、combined=false不改。此时router是Python精确整数，HIA=0。旧65e92cc3…十二patch和旧3b02be7c…单patch都不能冒充新b7b9…候选。新构造每Cell仅改target行，另两行复制父；消费端仍保持现有三行布局与原full-head图。

### Variable24实际：有限HIA资格，模型=0

实际tree4df6c07b581079a1e81f5acea22ec31d2205377d，context ctx-8bdc440e67b84b85987dd7a706bd9bcc。8个mutation、2build、48VM+48native，326保存检查通过。仅24固定literal、N=1/2/12；没有验证全部模型hidden、N64或所有机器输入。

ELF为22224 B /4366a3b64b8e74c62dc56f44be9b6c319154fc72d81d79e5c9fdaaf92603cae2，blob c58c86760a43fbaf142b01b919343562e051caee。Core raw b992e2dedbe0ecb26f0d8a8360da6a01fb8377d358bb2e494610702a3184524e；canonical bcdcca85c3d02a05d55119cbd368f8fa64299eaeda3cf46ef90e2339e2279d39。

context明确`context_is_execution_authority=false`、`resource_reservation_held=false`。旧有限proof和artifact身份不授权新Runtime执行。全局ledger继续私有，公开只含本context证据。

### Provider8实际：具体实现与合成控制分开

固定35源tree7f89ba18868823880b93212753cb3ba079bcba95确有torch module、generation lock、完整head、raw F32和恢复实现。实际run53134825064/job164539214384只验证4 synthetic body+1 InterfaceDouble的八组，0真实Pythia/0HIA ELF。不能把它写成组合模型实证。

## 2. 已核的源码落点

| 文件 | 固定blob | 具体边界 |
|---|---|---|
| pythia_field_contract.py | e12ef4b0295e7b804c34984684324496199683b3 | generation=1/五资产/88与1136/retained budget |
| pythia_field_loader.py | 58d1d065551cc6f5cd0bbc4e543c3ce603d3015b | 软件、76state、untied full head、旧7776 B bool body |
| pythia_field_engine.py | 1ab963e3a98c3b32c482e28b2d4b6aed79492748 | bool route、单candidate_head、完整备份和恢复 |
| pythia_field.py | cb2ab0d8be4152d5f4eebe1ba80505b032caf62c | lock持有至evidence/raw/receipt；一次body |
| codec_v2_gate.py | 1b6c793712e52a477d7d789bd3141764e8055788 | 32+520N/generation两半/biased u32 |
| Hepta hia_agent_runner.py | df3f4f241c4859fd74e6f31e718890cb2ce502b7 | L97–277子进程；L288–323密封加载；L393–444调用/读回 |
| hia_agent_buffers.py | 8c1074a9437d4343f0d00c36b8dc3c24c68ce2a0 | bytes_hex，不是地址或能力；独立buffer所有权 |
| hia_native_byte_abi.py | frozen basis 6602 B/SHA65393efd… | readbuf展开、u64返回、高低状态分离 |

Provider四源、codec gate、runner及两个ABI basis全文已读。Native176 router全文及driver/constructor相关接口已读；新读取不冒称重新全文审全部Native176闭包。runner来自Hepta固定commit2c9b23acfc4d25293797acc22221b1cf0e3e443c。这个Git单文件身份与实际安装指纹是不同对象，不能据单文件SHA宣称完整安装闭包相同。完整身份和阅读范围见SOURCE_IDENTITIES_V1.json。

## 3. 固定geometry的精确转换

原6528 B有12条544 B记录：前512 B是128个F32 anchor词，中间24 B是历史系数，末8 B是平方半径。新源码只读中心和半径；原件先完整核SHA。历史系数不用于新b7b9…权重计算。

每个F32先转为精确2^-149整数U，再对绝对值U/2^133作divmod与half-even，最后施符号，等于RNE_integer(65536h)。域为finite且|h|≤256；±0→0，q∈[-2^24,2^24]。写入q+2^24∈[0,2^25]，u32LE可容。半径原样保留，拒绝超2^55，不缩半径。

| offset | 新body字段 |
|---:|---|
| 0..7 | PFTGIV2 + NUL |
| 8..11 | version=2 |
| 12..15 | N=12 |
| 16..23 | 新profile声明的完整u64 generation |
| 24..27 | dimension=128 |
| 28..31 | reserved=0 |
| 32+520i | 128个biased u32LE中心 |
| 32+520i+512 | 原u64LE平方半径 |

总长6272 B。Native176无owner-generation的router不能提供“恢复的generation”；必须在新namespace新profile中明确声明。源码只接受canonical decimal u64，完整值不经过JS Number。当前未执行packer，因此新body SHA仍null，不可先准入模型。

对任意两球，D=||q_i−q_j||²，A=D−R_i−R_j。闭球严格分离的精确整数门是A>0且A²>4R_iR_j；66对全部通过后，首命中才可替代全扫描/重叠拒绝。若存在公共点，triangle inequality给sqrt(D)≤sqrt(R_i)+sqrt(R_j)，与该门矛盾。

有效域内两端量化相同，bias在相减中消去，差平方和≤2^57，故在Core语义一致的条件下miss/索引相同。这是源级条件证明，不把24有限case写成所有机器输入的形式证明。新源码也尚未运行这些66对检查。

## 4. 精确ABI和真实调用所有权

已保存build签名为
`q16_cell_index_bounded_v2(readbuf, readbuf, u32, u32)->u32`，
profile为`hepta.hia.agent.borrowed-byte-snapshots.v1`，单buffer上限33312 B。

x86_64 SysV六参数依次是query_ptr、query_len、body_ptr、body_len、generation_lo、generation_hi。查询512 B，body6272 B，两份snapshot总6784 B。返回必须用u64：高32位ABI status，低32位Core u32。c_uint32会丢掉ABI错误。现存runner L309–312/L419–434已经按此处理。

本包make_call输出真实run_native_batch所需signatures/cases/kwargs；建议正常owner调用其原API，warmup=0、repetitions=1、memory=256MiB、timeout=min(本请求/总任务/native子预算剩余)。每个query不得重置总预算。原API创建自有临时backing，单Popen、parent-death SIGKILL、AS/CPU/wall、超时终态确认、sealed memfd原字节回读、实际加载mapping/symbol身份、post-exit只读buffer核对。

该API尚不是当前Runtime包中已核可导入的入口；Hepta模块及被选择helper的完整部署闭包、正常admission仍未关闭。如果改为模型child内常驻ELF，必须另审同样的密封符号和生命周期，不能直接借用私有context manager冒充已获准resident接口。

| 返回 | 必须处理 |
|---|---|
| 0 | 父三行 |
| 1..12 | new_candidate[index−1] |
| 0x80000000 | 长度已固定512，域拒绝映射父；后续非finite logits仍会拒绝 |
| 0x80000001 | 无效body，拒绝 |
| 0x80000002 | allocation failure，拒绝 |
| 0x80000003 | generation mismatch，拒绝 |
| 其它、非零ABI status、非终态 | 拒绝或UNKNOWN，不执行第二次 |

调用前要持久化pending。若异常无法确认是否启动child，保留UNKNOWN并poison当前generation，不能根据“未拿到返回值”重发。runner返回后还须在原owner截止点内才允许写入head；已知晚终态也按失败保留，不能刷新deadline。完整returned result先留存，后做后验验证；accept_result也先挂完整原result引用再检查。它只返回route，不把full-head或parent恢复标成完成。

## 5. Provider的最小版本化修改

原bool V1保持原件。新增indexed12版本，不能就地解释旧generation/profile的记录。

1. **contract/profile**：绑定parent checkpoint/config/tokenizer、全76 parent身份、ordered12、packedbody6272、b7b9…18432候选、ELF/Core/proofs、完整source和软件。独立generation/binding-id；packed SHA缺失时拒绝。旧retained budget generation=1不能迁移为新profile成功。
2. **loader**：保留严格软件、CPU/F32、untied50304×128、76state。读独立patch bundle，核原字节/finite/12×3×128；只加载，不重跑rank-one、RNE、旧factor decoder。
3. **engine初始化**：candidate.shape改为(12,3,128)，只保留12份小patch和一份全76父备份。建立父+12候选完整head身份，不能只比三行摘要省掉其余50301行。
4. **head_pre**：同一次body真实最后hidden→query(raw512)→按索引选patch→index_copy原三行→原完整Linear继续。0选parent，r>0选candidate[r−1]；query不接收标签/gold/期待route。保留完整native observation、generation、body/ELF/query身份。
5. **selected state**：bool门改为严格0..12；candidate_head单值改为13状态选择。其它75字段必须与parent相同。generation/ABI错误不压成parent miss。
6. **request_context/Session**：已有nonblocking lock保持到hook cleanup、full raw、evidence与receipt完成。inspect/query/close不得并发更换generation；pending UNKNOWN/no replay和poison保留；finally逐一恢复全部76，失败不写success。
7. **raw接口**：last-logits仍为201216 B，hidden512 B，保存原生返回和source/input前后身份。route、full-head、parent restored三个状态分别记录。Python ArtifactStore与Rust F32持久sidecar自动互通、生产CAS和resident tensor owner，本包没有实现。

## 6. 成本及下一步边界

本轮无新成本测量。未来单次packing固定1536词量化、66×128=8448距离坐标、1536中心写入和6272 B输出；不重算权重。

88次query的外部原bytes共596992 B，两个buffer的hex共1193984字符，另有JSON/标量。原runner每个batch建一个进程；hook逐次调用时最多88个路由子进程，不是一次常驻加载。必须计ELF/backing文件、IPC/序列化、spawn、hash/readback、FFI和终态清理，不拿单batch native微计时宣称模型加速。

一个完整head是25755648 B。若预计算12份全head身份都扫描整头，至少309067776 B头部hash输入；现有Provider还按请求观测/恢复全部76字段。其88请求成本不等于Native176全程仅7次全状态观察。完整状态/备份/复制成本都需进入新预算。

已有10s/256MiB是有限HIA资格的native门，300s是原context门，不是新模型授权。本包wire只接受已由owner计算的remaining≤10000ms。总CPU/wall、stdout/raw、后代rusage和日志边界必须在新的正常owner准入里声明；不能凭88×10s额外扩预算，也不承诺Provider合成控制owner的65+5s足够真模型及88次spawn。

可执行的下一源码步骤是：取得一次新的packedbody身份与完整Hepta依赖闭包，形成indexed12 loader/engine/profile和持久pending边界，然后才冻结新正常运行合同。使用已存88hidden验证索引与直接Provider full-head运行是不同范围，均须单独准入，不重放旧24/176来冒充接线。若选择常驻router以降低spawn成本，那是另一个真实owner实现，不在本包暗中加入。

本包交付具体数据源码和逐接口修改清单。完整Runtime部署、实际HIA-to-model调用、真实owned进程组合、跨环境和多运营商证据均保持未完成。
