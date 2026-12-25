# 保存结果父端复核修复协议 v1

## 原失败及冻结范围

原科学派发 H 1a2a5218cc2-d253-1671d，稳定键 ndu-root-law-bias-backtrack-science-282018167c22-v1，request digest 880df410e9510616da2bee07c3607038034325ca29802df0d6dc3cc13dafddec 已实际 exit 1。原子过程 exit 0、无 timeout、owner 最终 ECHILD，原父 RESULT 的 passed=false 始终保留。新的复核成功不会把原 H、原父文件或原 74 件冻结源码改为成功。
原 output 260 件、716760290 B；完整外层 manifest 为 33130 B / da37df371d6f3821e5fd918a0e5d848203df1cc09838216a7f06da0f6a386bd1。所有源、输入结果、两层 manifest、原 H 完整 request/start/status/read 的身份门在新入口先验证。
原 child RESULT 的 proof 八键中，new_reward_exp_keys=86016 是唯一未被旧父 PROOF 登记的键。其余七个固定计数均等于六个完整 trial 的既定倍数。这只是 JSON 诊断；完整 phases/totals 的独立重折叠仍须新复核实际执行，不能提前说所有门已通过。

## 为什么该键合法、为什么不能直接放行

固定 source/endpoint_pass.py 的 pair_attempt 每个 pair 新建空 cache；同一 pair 的 baseline 与 candidate 共用该 cache。每个 endpoint 的 endpoint_metrics.endpoint 把全部 320 个保存 binary64 reward 转成 Fraction，并调用 row_metrics.interval_score。该函数遍历全部 reward，首次出现才计算 exp 并 bump(new_reward_exp_keys)，包括零概率叶；没有按 numerators 是否为零过滤。
RootAcceptance.actual_moment 只查询这些已存在的键，不插入、不增加此计数；pair 结束后 cache 不跨输入、trial 或 seed 复用。因此精确计数应为每 pair 两角色全部 640 个 reward 的 Fraction 键并集基数，再按所有实际 pair 求和。
TRACE 的保存 metrics 没有全部 reward 字值，也没有完整 cache 键清单；只凭均值、CE、shape 或固定预算不能恢复这个动态基数。新检查器读取原 ARRAYS_*.npz 中的四个必要 NPY 成员，其他成员保持完整 archive SHA 绑定而不解码。

## 字节解析与精确等价

每 volume 的 input_index.npy、ids.npy 必须为 <i8、C order、shape=(32,)；baseline_reward.npy、candidate_reward.npy 必须为 <f8、C order、shape=(32,320)。只支持 NPY 1.0/2.0，ASCII 字面 header、精确字段集、header≤2048 B、精确 payload/EOF。ZIP 成员不得重复、缺失、路径穿越、加密或使用未支持压缩；只接受 stored/deflate，成员≤256，archive≤128 MiB，声明 payload 有界。解压经 zipfile 的 CRC 检查，保存成员 NPY/payload SHA。
完整 NPZ 先与原 manifest 的 byte count/SHA 相等，再读取并重新比对实际 bytes，结束后再次确认文件身份。ids/index 对齐原 512 个完整输入顺序。不会加载 NumPy 或 Torch、pickle、原模型或教师输入，也不计算 reward、q+ 法、梯度、LP、exp/log。
所有 exponent=0x7ff 的 NaN/Inf 位模式直接拒绝。有限 binary64 到 Fraction.from_float 的映射除 ±0 外一一对应；只把两种零规范为同一键，所有 subnormal 原样保留。按小端 uint64 位模式计数因此精确等于原 Fraction 缓存键的计数。逐 pair 保留 baseline 首见数、candidate 新增数、并集数与规范键 SHA，不能仅写总数 86016。

## 父端变更的边界

source/backtrack_saved_v2.py 是原 111 行检查器的窄修订：原完整清单、控制流/预留、24 个固定候选字值、各 trial 全部 witness/trace、负行、四项接受门、角色复制/恢复、所有 IO 与成本收尾检查均复用原固定源。只把原聚合 gate 交给 work_registry.compare；后者逐字段记录 observed/expected/equal，保留原每项布尔条件，登记且强制独立核对唯一新动态键。
新 proof 字段集合必须严格等于七个原固定键加 new_reward_exp_keys；所有计数须为真正 int。未知键、缺键、任一固定或动态计数差异继续拒绝。phases/totals 的任何差异不能被这项登记掩盖。WORK_COMPARISON.json 在拒绝前保存完整逐字段差异。
原件重核全部结束后再次确认完整原 output、原 74 源、原 publication receipt、新检查器全部源码及原 H receipt 未变。原数据上的所有实际尝试、负行、未决记录和候选仍在原件中；新检查器不选择新步长，不接触 USPS。

## 派发与资源

本交付只提供源码、协议与合成边界资格；没有执行原件重核。根独立审阅后可运行 synthetic qualification，随后发布新源并为它制作实际全内容/blob/normal-ref 回读 receipt。真实保存结果重核由根以一个新稳定键唯一派发，不重放原科学 key。
新入口固定 270 秒工作窗口、300 秒包括收尾的总窗口、H timeout 330 秒、CPUQuota 100%、MemoryMax 1 GiB；新报告总量≤8 MiB、单件≤2 MiB。deadline、字节门或任一检查失败都返回新失败，保留已写证据；不改冻结计划、不自选新键重试。程序不派生子过程。
新 RESULT.passed=true 必须联合本次 H 实际 exit 0、complete/durable/confirmed 与 stdout/stderr 双 EOF 才成立。原科学 H exit 1 仍单列。仅重核已有候选在保留训练域上的证据，不是新端点评价、holdout 资格或生产采用。
费用分别报告：原 collector 的闭合 artifacts wall/CPU、原 collector 收尾前 wall/CPU、原 science 收尾前 wall/CPU、原 driver 收尾前 wall/CPU、各原 trial 费用；新保存结果检查器单列 wall/CPU/RSS。新的纯字节/精确算术费用不能被计入旧科学计算，也不被“0 模型调用”抹去。

## 合成边界资格的范围

source/qualify.py 仅在内存中构造 NPY/ZIP 字节与小型 work registry 记录，读取新源以核身份，写独立资格目录。它不打开任何原科学 output、模型或实际 reward volume。
资格覆盖有限位模式与独立 Fraction 对照、正负零、带符号 subnormal、NaN/Inf 全类、字节长度、版本/shape/dtype/Fortran/header、ZIP 重复/缺失/路径/成员上限、ids/index、pair 缓存重置/跨角色并集，以及动态/固定/未知 proof 字段和其余聚合差异。
这些合成用例不模拟真实 owner、全部 IO、完整保存结果消费或实际 H 收尾；这些仍由唯一原件重核及其真实工具回包验证。全部原 74 源保持不变。
