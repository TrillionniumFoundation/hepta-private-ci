# 固定 34 案例数值资格补充合同：源码修订 V2

本修订保留协议/ABI 的 v1 schema 和原 34 案例；source_version 为 BASELINES_QUALIFICATION_V2。原 source/、15 源清单和 V1 源包原字节保留，修订源位于 source-v2/。

本补充为先前 8 文件静态草稿增加实际可执行的人工资格、独立 Fraction 参考、原件保全和固定 runner。原 8 文件保持原字节，旧稿“尚无 runner”是当时快照，不能改写为已经执行。本补充冻结时仍为 **0 第三方包 import、0 包数值调用、0 Reader、0 HIA f0、0 UCI、0 训练**。须 root 读取完整新源/清单后另写同版执行 GO；A1 GO 不适用于此资格。

## 1. 固定入口与内部接纳门

运行入口及唯一输出目录、工具/资源/环境在 EXECUTION_CONTRACT_V1.json 中。Python -I -B 禁止优化和 bytecode 写入。runner 先核原 8 源身份和新完整目录、计划、依赖锁、原 Python，再核 root GO 与 cgroup MemoryMax/CPUQuota/nice；此后才导入受审资格模块和 NumPy/SciPy/Autograd。新增 CPU/FSIZE/CORE 上限不得抬高现有硬上限。任一前提不符在包 import 之前拒绝，不隐式更换环境。

**admit_solution 是内部数值门，不是完整外部输入 validator。** 其 phi64/targets/parent64 前提为 fit_box 已完成 feature_rows、target_values、theta_values 验证后的一次 binary64 转换；本资格的 gate_handler 也显式先执行同样三项前置验证。只有 x/success/status/nit 是该内部门故意接受并拒绝的原求解器材料。将任意形状矩阵直接传给此 helper 不属于合同。科学外层只能通过 fit_box 的完整输入出口进入，不可绕过它调用 helper 作为参数采用凭据。

输出 NUMERIC_CANDIDATE_ONLY 从来不授予参数采用权限。Reader 的输入分数只检数值域；实际来源认证必须由另一个科学 harness 完成。

## 2. 34 案例的独立性与边界

旧 QUALIFICATION_PLAN.json 的次序、名称和 8+5+9+12 分组保持。没有新增搜索、替换失败案例或可选的 --case 参数：

- 8 次 ReverseMode.step：透明 audit 代理转调依赖 guard 已确认的真实 HIPS autograd.grad。导数工厂和实际导数调用分别持久化 intent/return；没有以手写梯度替换 AD。
- 5 次 fit_box：转调真实 SciPy lsq_linear；原 method=bvls、lsq_solver=exact、tol=1e-10、max_iter=500 不变。保留完整 bounded 原求解器字段；不重试，不增加训练 Reader forward。
- 9 个内部数值门案例：只核正常接纳、solver 状态/非有限数/原 primal/KKT 拒绝，0 solver 调用。
- 12 个输入拒绝：使用拒绝任何 numerical dependency 属性访问的 sentinel；只接受原 InvalidBaselineInput，不把任意异常算成通过。

qualification_fraction.py 仅由资格代码引用。baseline_common.py、reverse_mode.py、box_lsq.py 均不引用该 oracle。参考实现重复写出固定 25 维数学合同，不导入被测 gradient、projector 或 fsum KKT。

AD 同时比较原精确有理数 phi 与一次转换后的 binary64 phi 的精确导数，保留各分量 Fraction 和误差。两种导数与真实返回 g 的绝对差均须 ≤2^-40；实际更新须等于当前 Q24 参数减去真实 g/2 后的 binary64 值，再用独立 sign/magnitude nearest-even 检查唯一 Q24 投影。这里的 1/2 缩放在本固定案例的正常 binary64 域内精确；不外推到下溢域。

BVLS 参考在**返回的原 binary64 x**及一次转换的 phi 上，用 Fraction 独立重算目标、g、G=x-clamp(x-g) 与 primal 违规。标量 fsum 结果与参考须逐分量/范数/目标差 ≤2^-40；本 5 个资格正例还要求 exact primal≤1e-12、exact |G|∞≤1e-8。先检查原 x，再检查最终 Q24 投影；不通过先 clip 掩盖原误差。四个解析端点需匹配明确 Q24 候选；Walsh 例另核 325 个独立 Gram 元素。这里只资格固定案例，不宣称一般 BVLS 严格全局最优或真实量化 Reader 的最优性。

人工 reverse 输入 scores 由字面 Fraction 夹具 RNE(sum phi*theta_q24) 生成，明确不是 Reader 输出。没有实际 Reader 调用，不能借这组数完成 A1 或 HAR 的真实前向资格。

## 3. 原件、计数与失败

每例在调用之前写 INPUT.json 并 fsync，再同步写 CALLS.jsonl 的 intent；返回后先保存实际原返回，再做独立参考。正常完成应有 8 个导数工厂、8 个实际导数和 5 个求解器的成对 intent/return，总 42 条 journal 事件。intents 不冒充确认返回；若退出发生在 intent 与 return 之间，原调用结果不确定，不能自动重试。

每例 RAW.json、REFERENCE.json、RESULT.json 分名保存；首次异常写 CASE_FAILURE/QUALIFICATION_RESULT 并停止后续例。依赖结束核与完整源码结束核任一失败，整体不能 PASS。runner 还独立解析原 journal 的完整固定事件序列和 34 个完整结果目录，避免只相信内存计数。输出全为 create-only；不能用同一路径覆盖失败。

总 wall/CPU 从 runner 的最初 stdlib 前置阶段计入，包含 import、依赖检查、fixture、Fraction、序列化和末尾清单。最后一份结果自身 fsync 和进程退出由 HeptaRuntime 原作业时段补齐；内部计时不声称包括自身尚未发生的开销。各局部统计的范围明确；RSS 是 Linux 进程累计高水位，不能相加当每例成本。实际 BLAS/LAPACK 本地工作虽不是 HIA f0，仍计入完整 CPU/wall。结束 /proc/self/maps 新增依赖对象完整保留，须在后续科学任务前另行冻结。

CallAudit 在 create-only 创建 CALLS.jsonl 后，先 fsync 空日志文件及其所在目录，再允许任何受审的 grad/BVLS 数值入口调用；随后每个 intent/return 仍逐条 fsync。这不声称整个目录树掉电原子：本片没有逐级同步所有新建祖先目录，也没有验证电源故障恢复。验收范围是原进程失败后保留下来的原件与逐成员归档复核，不能外推为任意掉电后的完整文件系统快照。

## 4. 尚未完成的科学前置

A1 两核实际编译成功而 Reader 两次被取消，106 f0/52 Reader 原资格仍未执行。本补充不启动第三次 Reader 构建，不替换 797 原来源，也不消除这些失败。

R1 已实际发布 555b6055d7ff17abf1e503821dd95f9839213511。真实七臂实验仍需要独立审查的模型输入/normalizer/source/head 身份、R1/CURRENT/ordinary Cell 消费、固定 T/V/E 和完整成本/采用链。34 人工案例通过至多说明本固定数值基线的算术和拒绝路径可运行，不是学习效用、无 BP 优势或 RSI 证据。
