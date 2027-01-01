# scalar20 本地 owner 独立源码审查

## 结论

通过源码与 metadata 准备资格审查。审核对象为 private-ci 树 4845453d8c5a78ad6c6ba7c3d29ca1c06958810f，SOURCE_FREEZE 的 SHA-256 为 c7573be16757f11365fbce94eba7831ba33ecad918faad418e8f2828bbd40e02。正式 JSON 使用 hepta.scalar-affine-ndu.fixed20-owner-source-review.v1，owner_source_eligible=true，scientific_execution_admitted=false。

本次没有执行 20 个病例、规划器、根式比较或 F32 解码，没有导入目标、构造 fixture、调用 H、SDK、VM 或 native。Root 仍需取得真实 metadata 外部 exit 0、同解释器与关键运行库身份、独立 10 秒外层绑定，以及新的 create-only admission，才能执行一次。

## 原件与新增控制层

26 件 Git 原字、155958 B 已逐长度与 SHA 核对；其中 23 件冻结输入共 139578 B 亦在本地只读核验。upstream 中的 13 件与先前已审的 scalar20 源码、手写 oracle、证明和审查完全一致。没有以这次控制层修订变更数学或病例。

相对已审 anchor18 owner，两个控制文件共比较 34 个函数的精确文本跨度，25 个原字相同，9 个变化已逐段读审。变化限于 scalar 的 schema/身份、原包核对、共享函数对象、20 例分类计数及入口结果口径。完整统一 diff 已读；文本跨度比较不是 Python AST，也没有执行源函数。

原始三个定义模块依次按精确冻结字节加载；每次 compile/exec 消费的就是刚完成 SHA 核验的原字。模块名、__file__、sys.modules、scalar 与 affine 共享的 nonnegative_f32_value 对象及 MAX_F32_WORD 均在前后核对。明确记录的三次定义 compile/exec 不包括解释器启动和标准库导入，也不是 HIA 编译。

唯一 fixture 入口仍是原 execute_fixed_cases(scalar, emit)，其内部固定构造一次；owner 不额外调用 fixed_cases，也不从目标输出重新生成预期。

## 调用与内部工作口径

固定 20 例分为：17 次 maximize_scalar_f32 尝试，14 次返回及 3 次预期 ValueError；另有 3 次 radical_difference_sign 返回。总计 17 返回、3 拒绝。固定 ID、原 arguments、expected、actual_result 或 actual_error 全量落盘。

成功规划返回中的内部计数另列：二分至多 124 次、导数符号比较至多 143 次、F32 解码至多 173 次、目标差比较恰为 8 次。这些不增加直接 API 次数。逐例内部关系仍由原 fixture 核验；导数符号是精确代数，不能称训练梯度。

拒绝路径内部步骤、根式递归和 Fraction/GCD 工作量没有完整仪表。301-bit 输入上限与 32768-bit 源表达式分量上界只针对这个固定集，是解析界，观测峰值仍为空；它们不是一般 4096-bit 域成本保证或 u512 原生资格。

回调内 fixture 的 persisted 快照是在自增前保存，owner 的 durable_rows 则在写入和 fsync 后递增。因此失败时持久化行数只能作为已完成前缀，不能用缺少下一行来推断下一次 API 尚未开始。

## 生命周期与输出

metadata 和实际组件均要求新 CPython 进程、-I -B、optimize=0、固定单核。继承的 SIGALRM/SIGXCPU 处理直接 os._exit，不存在顶层捕获超时后继续无界收尾。CPU soft/hard 为 5/6 秒，AS 为 256 MiB，内部触发 8 秒，独立外层必须从进程创建覆盖至退出且为 10 秒。owner 不创建另一 worker、服务或 lease。

成功末门的 CPU<5 秒是同进程计量前缀；它与首 monotonic 后的 wall 前缀起点不同，不得相加。真正终止仍需 OS CPU 硬限和实际外层。metadata 的运行时 key 清单不是整个 OS/解释器闭包。

INTENT 在定义加载前落盘。每行不超过 64 KiB，RECORDS 不超过 1 MiB；其他每件 64 KiB，最终目录 2 MiB。正常五件文件，捕获失败最多追加第六件。TERMINAL、manifest、目录 fsync 和最终 inventory/CPU/wall 门均保留；即便较早文件写了 completed，末门或外部 exit 失败仍不能报成功。

协议要求无条件收集 metadata、actual_once 原始目录、stdout/stderr 和外部观察，包括没有 FAILURE 或 ZIP 的信号退出。没有自动重试。哈希前后核验不等于对敌对并发替换的原子防护，审计钩子亦不冒充 OS sandbox。

## 范围

通过这份源码审查不代表 scalar20 已运行，也不继承 anchor18 的真实成功。未来固定病例通过仍不能认证完整收益法则、实际保护词区间或全网络最优性；真实 checkpoint、费用、Reset、consumer 与 HIA ABI 均不在本次输入。源返回的相关 authenticated 字段继续为 false，权重写入、模型、训练梯度和 RNG 调用为零。

完整英文结构化结论、26 件原字身份和 34 个函数比较随本包保存。没有修改原冻结源、旧失败或 Git ref。
