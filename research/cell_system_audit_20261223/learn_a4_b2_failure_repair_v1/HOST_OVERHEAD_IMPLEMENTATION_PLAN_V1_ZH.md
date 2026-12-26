# 宿主账本、扫描与native进程开销：静态实现方案 V1

本稿是实现候选规格，不是已执行优化、基准结果或正式研究GO。不含私有原路径/作业标识/绑定资产，可作为公开派生方案；精确源码输入另存受控索引。原失败、原效用结果及历史未知成本不变。BVLS单键修正独立提交，不与性能改动混成一个成功结论。

## 1. 优先级

优先S1“增量审核不可变成本前缀”与S2“保留完整遍历的单次元数据采样”。两者只改宿主实现，数值核、调用顺序、数据、头参数及预算不变。S3“每个原native phase一个有界工作进程”另片审核；若S1/S2已足够，不必实施S3。当前所有切片均只静态准备。

原时间支持宿主区间占比较大，但没有逐模块CPU归因。新实现的速度、RSS与失败率仍待测。另一条native纵向验证的宿主/内核耗时属于不同实验，不能混进V4分母或当作V4优化已有效。

## 2. 不变条件

- 56单元、两代、112终态后才可释放E；调度、分母和数据可见性不变。
- 每unit 1200秒加shared/56，原CLOCK_MONOTONIC绝对deadline不刷新；初始化、审核和留存仍计费。
- 完整source与实际ELF身份；不以mtime、路径名或“曾成功”缓存代替原字节核对。
- 每条原BEGIN、实际RETURN和COST；先保原件再推进，未知不转零、不重派。
- 冷进入遇缺行/混配仍阻断；完整head/parent/因果调用不变，不接裸数值替代实际结果。
- 512MiB单元、2GiB树、原调用上限均不放宽；物理写字节未知仍未知。
- 增量phase摘要不替代gross/shared最终预算；旧失败不改标、不续跑、不补E。

## 3. S1的实际文件与接口

新增source/incremental_cost.py，原references/cost/ledger_schema.py和cost_ledger.py保持不动，继续作为严格schema与离线参考审核器。

只接现有调用点：session_runtime.py的初始化/查询、invocations.py的预算查询、phase_finalize.py的COST提交、study_driver.py的共享前缀创建。generation_optimizer.py中的原cost membership可改为精确索引查询。新类型不提供Reader/native端口或模型授权。

建议接口：
- VerifiedCostPrefix.from_originals：原空启动或允许的冷入口先完整原件核验及full audit。
- prepare_append(record)：严格验一条新行，生成待提交状态；此时不能准入后续调用。
- commit_after_cost_retained(token, pin)：只在原COST成功留存后提交，绑定唯一旧前缀版本与新行完整内容。
- unit_report(unit)、contains_exact(record)：只读快照/精确包含查询，不能暴露可写内部别名。
- final_compare_with_reference：终态仍执行原full audit，所有对应字段必须精确相等。

内部保存规范化原行字节或递归不可变值，不能持有caller可修改的dict/list引用。否则旧full audit能发现的中途mutation可能被缓存漏掉。仅有“已审核”布尔表不够。

## 4. S1的状态与归纳条件

每append仍调用原validate_phase。至少保存全局phase_id/receipt去重集合、MAX_RECORDS上限、每(unit,clock_id)的last_end、未解解决议集合、每unit/category/clock的精确和及min/max，并保存所有NULL传播标志。

调用区间reserved/lower/upper分别求和；任一exact未知，合计仍未知。Reader预留按generation累计，retained output保持原已知值不下降，RSS保留各basis分类，空单元仍存在于完整56分母。FAILED/CANCELLED与UNKNOWN/RUNNING的区别按原schema；不把失败记录删除以便准入。

强不变量：对于每个已提交有序前缀P，新状态全部查询字段等于cost_ledger.audit(P)对应字段，而非只有总调用数相同。空前缀按原语义；append通过原schema与全部跨行约束，再合并可求和/关联状态，可按前缀长度作归纳。内存前缀身份须绑定原study/source/clock与完整有序记录；不同原前缀、mutation或cold重载不能复用旧缓存。

prepare异常保留session.stopped/inflight/PHASE_BEGIN；COST写失败不提交。COST成功后commit异常也fail-stop，冷入口以原COST/full replay处理，不能用旧内存前缀再准入。不把这个内存事务称为跨文件crash-atomic快照。原check_original_phases、原receipt来源校验继续保留。

原反复全前缀访问累计O(P²)。新append在固定schema、56单元下可摊销O(1)更新/查询，但仍O(P)保存原行/索引，终态及冷进入O(P)。哈希表仅有通常的平均复杂度，不保证恶意输入下硬时限。原MAX_RECORDS=20000及绝对deadline继续约束实际运行。

## 5. S2：完整扫描的等价低开销实现

仅替换runtime_measure.retained的遍历实现，不跳过任何一次before/after scan，不改变clock采样位置或unit/gross的连续覆盖。可用os.scandir与DirEntry.stat(follow_symlinks=False)，对每个观测条目一次取得mode/nlink/size，再按原目录和普通文件规则分类；避免对同一条目反复pathlib构造与多个独立stat。

仍检查root父路径无alias、所有子目录非symlink、每个文件是普通单link文件，仍遍历全部子树并累计实际逻辑字节；特殊文件、读取错误、alias和限额违反继续拒绝。目录link数不套普通文件nlink==1。挂载/目录变化的可见性和race前提必须准确写明；两种walk都不是原子文件系统快照。

本片不采用mtime缓存、每隔N次才扫描、只信writer累计字节或过滤大原件。它们会改变原“每次扫描发现外部新增/替换”的边界，需要另立更强owner/不可变存储前提，不能算等价优化。原A2自己的目录gate也不静默替换。

## 6. S3的条件式边界

原每native一进程可改为每个原optimizer phase一个固定上限worker，controller顺序发送16 eligibility与1 update；reverse phase为16。工作仍由原真实kernel执行。输入依赖及每call完整六buffer保持，不能提前并行、缓存数值输出或用批次成功代替原返回。

每call仍原source manifest全成员字节核对、实际库身份前后核对、context/frame/红区验证与原deadline检查。只复用进程导入及已加载、身份仍一致的模块/ELF；每call的来源检查不省略。B2资格元数据可在重新读全字节并核相同SHA后复用不可变解析结果，不能只信旧路径或mtime。

A2 Reader进程不在本片改动范围。进程/IPC/setup/保留成本全部属于原phase/gross；不能把warmup或worker生命周期转到工程账来制造速度提升。

## 7. S3不能伪造旧进程语义

新增显式worker BEGIN/REQUEST/RETURN/CLOSE协议；不能为仍存活worker的每次调用写“child已exit0”的旧PROCESS_RESULT。每次f0前保留原意图和输入，返回先持久保全真实缓冲再验证、确认；phase最终成功必须等真实worker终态、源末验和全额调用数对齐。

只允许一条在途请求。worker崩溃或超时，已保留RETURN形成已知下界；最后在途请求按原reservation保留UNKNOWN，禁止重新派发。CLOSE失败也不能把已发生调用归零或重新启动worker续完本phase。迟到RETURN留原件，但不通过原deadline门。

外层CPU100%、2GiB、原unit deadline不变；worker原AS/FSIZE等硬数值不提高。原child CPU硬限5秒若原样移到整phase，属于更严格的聚合限制，必须在新合同明示并保留其失败；不能暗中改成85秒。若这个更严格限制不够，S3暂不采用，不以调整CPU/时限解决本次V4失败。工作进程不跨unit、seed或generation复用。

为保持原核来源，S3需要新的薄transport与retained checker，不能借旧资格声称已验证。暂不触真实HIA源码/原ELF。先完成S1/S2比急于扩大S3范围更可控。

## 8. 最小有限验证出口（均未执行）

S1：对既有受控COST原件做一次artifact-only差分replay，重构实际有序前缀并在固定准入/代边界及终态比较旧full audit与新精确状态。只读原记录不运行模型，不读取E，不改原COST。另只覆盖实现新增的不变量反例：重复/乱序、未知传播、output下降、caller mutation、COST缺失和commit中断。根审后才能决定精确名册与资源，不重复旧科学资格。

S2：只对受控小目录验证完整条目覆盖与逻辑字节相等、symlink/hardlink/特殊文件/超限拒绝；前后原件不变。不能用“扫描更少”获得PASS。必要静态差分和同目录原扫描结果对齐后才考虑性能观测。

S3：仅在前两片完成且仍需要时，冻结一个固定人工native phase的真实批次，逐原ABI返回、BEGIN/RETURN/worker终态、最后在途UNKNOWN与deadline比较；不重跑旧整个106/52名册，更不先重启正式研究。

新增诊断样本的记录/校验自身仍纳入现有gross；保存原时间域、原CPU和完整失败。不得把phase/进程/f0嵌套时间相加，也不能因为最后记录写出发生在某个sample之后，就把其成本说成已被该sample精确包含。

## 9. BVLS字段修正的独立artifact-only出口

另冻结一个小replay方案：从原失败阶段已有的完整INPUT、INPUT_PROVENANCE、F0_BEGIN/F0_RETURN、OUTPUT、PROCESS回执重建实际native返回材料；用原typed ActualParent/FeatureBatch及实际T1来源绑定调用修正后的returned_features。不能传mock parent/batch或caller自造features来证明接线。

所有原source、B2 parent/qualification、完整head、原context/frame/输出和ordinal必须在准入时精确绑定。重建typed对象只读真实原件；不调用native、Reader或solver，不打开E，也不重新解释旧失败为成功。原failed returned_features的异常已保留，不必为了对照再跑旧失败。

可将八个已失败seed的首行各一次列为有界原件replay；它只验证这一个字段修正在真实已返回行上的连接，不证明256行/solver/后续candidate/完整方法成功。具体源码、最大读取成员/字节、输出目录、权威状态与一次GO由后续静态片冻结，当前不派发。

## 10. 发布与研究解释

先提交代码/合同及静态等价论证，再由root决定有限执行。新版本从新study起点开始，旧V4所有失败成本保留。即使新宿主路径更快，也只有同信息、同限额、同原件完整性下的新实际结果才支持效率结论；本稿不预言学习收益，不打开失败研究的E。
