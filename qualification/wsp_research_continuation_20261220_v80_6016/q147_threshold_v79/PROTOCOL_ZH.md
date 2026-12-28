# Q147 V79：已有 O gap 与十列响应的严格系数阈值

状态：仅源码与请求准备，未执行。科学 key 为 `wsp601614-q147-saved-semantic-thresholds-workspace-20261220-v79`。这不是 V78 重投，不新增 metadata，不读取新世界或模型。工作区剩余容量较低，本次只使用已存在的 6 个小文件，不下载任何父归档。

## 计算目的与单位

V78 的五个特征在每个支持 group 内恒定，得到十个保存的 μ_j，其中 8 个非零。保存的原正 λ 满足 Aᵀλ=0、sum λ=1，原 O 层 g_O=λᵀb>0。因此任何可行的新增系数向量 z 必须满足 μᵀz>g_O；这是必要条件，即便旧 q 有界也成立。这里不重算 λ、A、b、μ 或 g，只读取它们已经完成计算的精确标量结果。

本次逐一输出八个非零列的严格幅度阈值 g_O/|μ_j| 及其所需符号。该阈值是必要下界；若承接原 rank98 并允许旧 q 完全无界，则它也是该单列可行幅度的下确界。等号因原 12 个 strict 行不可取。本轮不补造原 IPM refiner 的源码归档连接，也不重新验证 rank。

联合输出明确采用 H=I，坐标顺序为 V78 冻结的五特征各 Q1/Q2 共十项。由 Cauchy–Schwarz，有 ||z||₂² > g_O²/(Σ μ_j²)。它是原特征单位下新增读出系数的必要范数下界；其紧性仍需要继承 rank98、旧 q 无界与可自由选择这些新增系数。两个零响应坐标也留在十维轴中，不做结果驱动的替换。

H=I 是本诊断明示的坐标几何，不等于现有 checkpoint 的实际有效权重范数、层预算、全局预算或实现成本。特别是 remaining_latency_charge 与归一化时间类特征的单位不同。没有槽位映射、网络扩展、native gate、真实权重预算比较、候选 q/z、checkpoint 生成或 NDU/风险收益结论。

## 固定来源

6 个输入分别是 V78 完成 RESULT、EVIDENCE_INDEX、已索引的 BOUND_INPUT_IDENTITIES、该对象所绑定的实际 rebased manifest、manifest 所绑定的原 INDEPENDENT_FARKAS_RESULT，以及已索引的 FEATURE_RESPONSE_SUMMARY。完整字节/SHA 和绝对路径存入 `INPUTS_AND_SOURCE_FROZEN.json`。程序先核对全部原字节和这条结果链，再解码标量；V78 的世界字节、模型权重、缓存分数和其他父归档都不读取。

原 proof 采用 O 层 g，而不是 guarded E 或 numeric D 的 gap。十列固定顺序、exact L=mean=U、原支持 99/129、五特征名称及 Q1/Q2 均须匹配。对两个零值不做除法。

## 精确计算与预算

仅解码 11 个保存有理标量：g_O 与十个 μ。每个输入规范分子、分母最多 8,192 bits。计算 11 次乘法（十个 μ² 与一个 g²）、10 次累加、9 次除法（八个单列阈值与一个联合平方下界），合计 30 次有名二元有理运算。此外明确记录 8 次绝对值构造与 1 次零初值；符号、字段及字节检查另计语义范围，不冒称只执行了 30 条机器指令。硬有名运算上限 64，规范值上限 65,536 bits，preoperation 上限 131,072 bits。

纯 Python stdlib；合作 CPU 1 秒、合作 wall 4 秒；进程 CPU 2/3 秒、alarm 5 秒、AS 128 MiB、单文件 FSIZE 1 MiB、NOFILE 64、CORE 0、nice 至少 15、单核。最多 32 条、每条至多 4 KiB 的持久阶段事件；每个结果/控制对象至多 1 MiB。事前读取和源码自身验证也在合作预算内。没有跨作业 aggregate cgroup 资源声明。

输出使用新建、独占 `actual/`。INTENT、EVENTS、THRESHOLD_RESULT、TERMINAL 原样保存；异常保存 FAILURE_PREFIX，硬终止可能只剩此前已 fsync 的事件。不会自动重试；任何失败都保留原 key 与实际前缀。

## 派发前条件

源级仅作 AST/输入身份冻结，不导入或调用 worker。根节点审核完整源码、协议、6 输入 SHA、具体单次命令及限额后，才可运行。当前任何 `actual/` 不存在；本版代码的写入不代表科学已执行。旧 V78 及其他版本的所有结果不变。
