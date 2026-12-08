# 域绑定后的普通记忆服务：真实冷恢复与成本边界

## 本阶段结论

源码 da25fb6（3文件485行）完成完整 checkpoint 恢复、两种普通记忆策略 artifact、递归源身份/运行时身份、域绑定 sidecar、真实查询、部分失败与实际成本记录。6项服务边界测试通过后，8个独立 OS 进程完成32次实际 count-memory forecast；同一探针在两个冷进程中得到相同完整 artifact、状态、诊断与策略分布。随后 just fmt 成功，没有对该阶段重复跑测试。

本阶段是原本地 service 源码丢失后的新实现，不能冒充 c973b8f4/1373d7d3 的原字节或原归档。旧 checkpoint 的53d完整SHA和四个核心记忆源文件保留不变；没有重新生成其训练标签。

所有 qualified_risk 仍为 null、域状态 UNBOUND、native_qualification=false、effect_authority=false、NO_ADOPTION。没有新确认样本、候选程序执行、模型前向或新拟合。这是服务/机制闭合，不是完整A阶段采用、更不是B/D/E系统收益。

## 真实查询结果

4种已经暴露的公开探针，各运行2个独立进程：

| 探针 | identity诊断 | alpha诊断 | 可用于正式采用的风险 |
| --- | --- | --- | --- |
| 原开发探针 | 未知，selected_risk=null，弃权 | 同左 | 两者null |
| 原TRAIN good/bad | 原DEV风险0.084140941，旧规则提出候选 | 同左 | 两者null |
| 原TRAIN bad/bad | 原DEV风险0.854956113，风险弃权 | 同左 | 两者null |
| 同一TRAIN程序仅绑定名重命名 | 未知，selected_risk=null | 原DEV风险0.084140941，旧规则提出候选 | 两者null |

这里的“提出候选”仅指旧select的研究诊断决定；它不越过域资格或原生准入。变换后的匹配没有产生额外执行标签。60条原始程序训练记录为唯一旧信用集合，两个表征各自重放它们恢复状态。

本次完整 identity Policy文件SHA：
5eba47f97ed253c489d9753c1467f11ea81107fcb516138ea274289183fc5d11。
alpha：
09384914036dc0e2e8cad9f600ecf924ca4947ab5905b7c99c87c20833a3a537。

这些是完整文件（含换行）的SHA，不是单独的参数hash；绑定112个递归Python源文件、Python3.12.16/NumPy2.3.5、Unicode15.0、实际解释器/NumPy二进制、标准math内建标记和线程环境。换运行时或源文件后须有新的artifact，不允许沿用这两个身份。

## 无环绑定链

完整checkpoint、完整mode memory snapshot、完整calibration mapping（包含其data/source_groups/既有sha字段）、递归源清单、运行时、精确公开请求schema和选择/回退规则，先形成 estimator descriptor。descriptor摘要进入原始域binding，再形成assessment。最后才构造DOMAIN文件和完整Policy文件。descriptor不引用最终artifact、binding、assessment、PLAN、请求ID、PID、路径或时间。

旧calibration自身sha排除了其自字段；本阶段的calibration_mapping_canonical_sha256包含整个mapping。DOMAIN/Policy文件SHA又包含实际序列化换行，三种身份不能互换。

服务仍接受既有hepta.software-inference-request.v1，仅含request_id和两个候选的candidate_id/公开view。它拒绝额外hidden labels；内部task_id=canonical(view)摘要，不接受调用者填入任务标签。原source-key learner四文件未改。

## 失败、调用次数和成本

每个候选forecast先写ATTEMPT，再真正调用恢复后的memory.forecast，随后保存RETURNED或FAILED及实际时间。一个请求为identity两个forecast和alpha两个forecast，共4个。mode顺序固定为identity→alpha。

若第4次查询失败：记录4次attempt、3次实际返回、complete_policy_queries=null；已完成identity仅保留为诊断partial_policies，evaluation_policies为空。若4次都返回，但查询中校准映射被修改且重算其旧自hash，结束时完整封存核对仍拒绝；4次返回成本保留，evaluation_policies仍为空。

每次请求在开始和结束都重核源、运行时、完整校准映射和记忆状态。构造阶段从RESTORE_ATTEMPT起覆盖运行时/源检查、恢复、部分artifact发布、PLAN失败。末端OBSERVATION写失败向host抛出，并提示读取原ATTEMPT/EVAL原件；不把已消耗查询伪装成0。

成本字段的精确口径：

- inference_cost从REQUEST和ATTEMPT落盘之后开始，止于末端OBSERVATION序列化/写入之前。前端验证与两次fsync不在该区间。
- restore_cost止于PLAN序列化/写入之前。
- complete_policy_queries数值4表示整包完成时的候选memory forecast数量；对应2个策略输出，不是4个策略决策。
- PROCESS记录的wall_ns覆盖子进程完整启动、导入、恢复、查询、所有写盘和退出。外层boundary总wall为4,679,023,959 ns，包含8个进程；它止于最终RESULT写入之前。
- 总进程耗时与内部查询耗时不可相加作为无重叠总成本。源码复制/探针准备发生在外层boundary计时前，另由保存的源码和PLAN留档，不宣称该4.679秒包含这些准备。

首轮测试因cherry-pick重新应用稀疏工作树、移除了已恢复的53d文件而失败：5方法、6 FileNotFoundError子用例，报告0.157s，0查询。修正当前工作树的稀疏范围后5方法通过，1.559s；新增查询中漂移拒绝与完整运行时身份后，最终6方法通过，2.425s。失败原工具记录和后续原输出都保留；没有改科学阈值或换确认样本。

## 独立复核与限制

audit.py不导入服务/learner/descriptor实现，独立读原JSON和原字节，连接112文件源清单、8个PID、8份完整PLAN、16份Policy/DOMAIN、32份ATTEMPT/RESULT、原stdout、公开请求、策略概率及完整checkpoint。所有链接通过，所有资格仍UNBOUND。完整原件归档与逐成员清单同目录保存。

仍待完成：把这种nullable memory policy接入真正的Artifact/CurrentCut/Policy owner；为新训练/校准来源从采集时记录输入域；用独立的新任务窗口验证风险与净收益。不能把缺失的旧域声明用本地签名、当前值或新摘要补成历史事实。原978确认任务仍UNKNOWN且未在本地重跑。
