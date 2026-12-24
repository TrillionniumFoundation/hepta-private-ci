# 保存值误差诊断：独立资格与实际入口（尚未执行）
## 1. 固定对象
只消费固定 robust-endpoint runtime v2 的已关闭原件，不重新打开模型、NPZ、梯度或优化器；也不调用 exp、log 或原 CE evaluator。
原冻结 SOURCE_FREEZE 为 21551 B / f9baab2837d3ae193e2c28f5116bc35c54bf7f056c1f2d736114a4843c6776ed；原已发表源 19d2aa765540ce92cd06c66f525884e97acc7973。
INPUTS.json 完整保存已实际读取的原 MANIFEST 的 483 个条目，另固定该 manifest 自身；这里没有读取尚未获得的诊断结果。
原 H 为 1a2a94d607c-d253-1f273 / 4b20f2dc23848bbbff787707324a788ac9e4d617c8f604a5dc12d8f5a4319986。
本候选的资格结果、实际诊断结果均仍为 null。上述已闭合原科学与本候选的未来执行严格分列。
固定 eta=5、epsilon=1/512、512 原训练 ID、96 坐标顺序、r=1/16、k=0..7 和原首过选择；不读取 USPS 或选择新的候选。
## 2. 来源与最小复用
直接复用已固定 exact_cost/bounded_npz/baseline_io/npz_cheap_io；只使用既有 Reads、Outputs、gzip 行读取及 close 保留逻辑，NPZ/NPY 计数帽设为 0。
直接复用原 e96_saved_control.expected_files 验证完整原试验文件名集合；其 candidate_plan 不调用，不导入 Torch/NumPy。
新模块由已全文读取并 SHA 固定的字节 compile/exec 装载；所有实际 Python module 来源仍须在固定源或 158 个固定标准库运行文件内。
BINDINGS 的两份 core/extraction manifest 及其全部声明业务文件、8 个直接依赖、入口 manifest 和实际 AUTH 均首末逐字核对。
这是“被消费的业务源码与模块来源”边界，不声称枚举整个源码目录的所有对象。H 控制侧件不打开、不删除、不当源码；没有 dotfile 通配放行规则。
该边界不允许从源码目录普通 import 未声明文件：解释器 -I -S -B，模块以固定已读字节载入，不把这些目录加入 sys.path。
原 run_ce.py 仅作为已读来源，保留其 bounded startup 和 runtime 观察实现；新源不调用旧 main。
固定 exact_cost 导入时的常量初始化属于已声明运行库导入开销，不冒充本次 Work 的逐行科学算术；实际数据不转成浮点数。
## 3. 两个阶段
资格阶段仅调用 15 个固定手算 oracle，不读原 endpoint 的 RESULT、TRACE、CE_TRACE 或 NPZ。它会读作为源码元数据的完整输入 pins，不把此称为原结果分析。
实际阶段必须先消费 Root 提供的真实资格 H0 公共投影和同 source manifest 的已成功资格 RESULT；不得自动将 source review 或原科学 H0 当成资格。
Root 单独发布/派发每个阶段；入口不 spawn 子进程、不联网、不调用 H，不建立新的长期 owner。
AUTH 精确绑定 stage、最终 source manifest、真实 GitHub connector 发表回执；不填写不存在的 Git 子进程 exit_code。
实际 AUTH 另含 original_H 的 8 键真实公共投影：job_id/request_digest/exit_code/complete/durable/terminal_confirmed/stdout_eof/stderr_eof；所有真实终态和 EOF 必须齐全。
如果原 H 非零或原 parent.passed=false，保存原失败并输出 original_outer_failure_not_analyzed，不启动数学诊断；新的 H0 仅表示该分类正常完成。
原件缺失、格式不符、首末身份变化、费用/位数/时间耗尽及 IO 错误都为新的 unresolved_incomplete；不得伪造 0、成功或完整比较。
## 4. 实际单遍消费
原 MANIFEST 全文读一次且与冻结完整映射逐项相同；每个被消费原文件全文 SHA 验证一次，禁止重复读同一业务文件名。
原 parent、child、driver、child argv、两个 manifest、输入顺序、候选计划和完整 Search 相互 join；父端已核的未读 NPZ/其它成员明确列出，诊断不谎称再次 hash 了它们。
原 TRIAL_RESULT、SUMMARY、DECISION、PROPOSAL 与 inner 结果/候选表逐字段类型相同比较；原 SUMMARY 三项 acceptance 不能代替最终 DECISION 五门。
每个实际试验 16 个物理 TRACE 卷，各完整 32 行；只有原 CE 已评时才读取相应 16 个 CE_TRACE 卷。
物理 TRACE 的 CE 字段一直是 null；必须按 seed/index/identifier 和两端 reward、numerator payload pins join 独立 CE_TRACE，不能从物理空值推断 CE 未评。
每行只做一次 Fold：完整 cheap/delta、已保存 p 与实际 s、MAC 两端归一化及 160 位投影、可用时的原 moment/CE 区间；每卷保存并 fsync 输出与紧凑进度。
本轮原 24 槽全部字节绑定，但只对实际被评试验的槽作新有理数消费；未运行后继槽不补做模型或改变 first-feasible。
## 5. 新诊断的数学范围
p 是保存的 g·s，s 由原 64+32 字值精确相减重构；同时输出意向步 u=rtz、e=s-u。未读取原 g 向量，故 g·e 明确为 null/not_provided。
令 Y=M1/M0-1，则 Delta J-p=[-Y/5-p]+[Y-log(1+Y)]/5。只用已保存的 Delta J 和 moment 区间包围两项，不新增 log。
除数的保存下端须严格正；K=Delta J+Y/5 与 K>=0、a<1 时 K<=a²/[10(1-a)] 相交。它只隔离最终 log 变换，剩余项不能命名成已识别曲率。
同权重污染顶点用 (511 sum M+512 Mj) 的两端比值，完整扫描 512 个；rU<1 给严格根符号与 (1-rU)/5 的零新 log 数值下界。
硬指标统一取负 quality、正 pixel、正 MAC，其 support=(511 sum h+512 max h)/262144；必须 <=0，不修改 epsilon 或容差。
CE 缺失时根结果保留 not_evaluated；已知硬项失败可以判四条件不成立，但不能伪造根值。
paired MAC 使用已保存共同上游权重与 actor2 的精确归一化概率，固定叶 MAC 差 3200；完整检查 count、mask、source words、配对实际 MAC。
各前缀连续归一化差先投影到 160 位共同网格再累加；量化余项由 ±9600 sum(w)/Q 包围。投影宽度单独保留，不把它混成模型误差。
无新的梯度、局部/全局最优结论、动态 NDU 证明、泛化或部署成本优势；只给固定原件支持的恒等式与界。
## 6. 失败与收尾
Work.first_failure 仅覆盖算术预算错误；run_saved_error 独立锁存 ordinary need、IO、checkpoint 等首个异常，后续 cleanup 不覆盖它。
每个 Work 的 attempted/returned/最大检查位数保留；资格的预期拒绝也保存真实首错，后续持久化失败不会换掉不匹配的首错。
gzip/BytesIO 两次 close 都尝试，原主错与 cleanup 分列；partial 成本与 trial cursor 在 RESULT 保存，stdout 另带算术和 IO 总账以覆盖末端写失败。
RESULT/MANIFEST 后完整读回新输出库存，deadline 在库存后和 stdout flush 后再检查；后置失败必须真实非零，已写 complete 字段不能替代最终 H0。
失败时文件/流可能只部分持久化；不把未完成库存或未写 RESULT 说成完整。原件与未完成输出均保留，没有自动重试/删文件。
源码写入发生过一次 qualify 文件 create 超时；只读确认 absent 后，按 Root 明确许可用同路径、同字节 expected_version=absent 原子创建，完整回读相同；没有科学执行。
