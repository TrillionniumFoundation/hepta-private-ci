# Hazard exact-grid fit：冻结 driver 与外围封套独立静审

## 结论

新增 verify_once.py、execute_once.py 和 PROTOCOL_R0.json 与所给固定 SHA 一致；实际只读核对的六个输入也全部等于协议。未发现阻断这一次限定精确算术资格的问题。下列计划计数、两条证据参考、全格点比较和唯一尝试约束静态一致。

本审阅没有导入 mixture_fit、path_evidence 或 exact_count_history，没有运行 driver、native 或模型。只执行了文件读取与字节/哈希核对；资格成绩仍须以原实际终态和完整归档为准。

## 固定身份

| 文件 | 字节 | SHA-256 |
|---|---:|---|
| verify_once.py | 10269 | a85db8f7f14fd39cbf37dc030e9281eb3fcadc72ad1336830b0325d2f8c1749e |
| execute_once.py | 5118 | fc5972d31b23db0fd7392de51823e60932289ce606e10a87944ec3cad9f243b4 |
| PROTOCOL_R0.json | 5490 | e758ac1282337e00ea03eb66dddea924ced79493a247cba9dddb9b0c5aec2585 |
| exact_count_history.py | 5832 | 1338d5ae3bcecb627e523b0a3ebf9748077f97141bf9a6f94467c4dcdc398cc4 |

其余三份核心源及理论与前一独立静审的字节相同。协议 inputs 精确列六项：理论、exact_count_history、execute_once、mixture_fit、path_evidence、verify_once。读到的目录中 ATTEMPT、ENVELOPE_ATTEMPT、RESULT 和 FULL_ORIGINAL 四个执行产物均不存在；这只是本次只读时点，不预判之后的实际执行。

## 1. 证据与计数

63 条历史为长度 0..5 的所有二元序列：1+2+4+8+16+32。每条核两个分量，共 126 项证据比较。非空历史的路径访问数为 4+16+64+256+1024=1364，另加空历史两个隐符号 seed，共 1366；它不是 1366 个新样本。

count_evidence 对 replay(history,5) 的实际路径计数取系数的一半，再用正项二项式积分的 p、h、hx 构成低分量 2h−4hx 和高分量 4hx。这里 h、hx 已含均匀半区的归一化；与 path_evidence 使用 Lebesgue 展开积分的 4h0−8h1、8h1 一致，未少乘或多乘一个 2。两种参考的积分写法和路径求和路线独立。空历史的两分量均为 1；首步的 replay 只保持 seed 符号，未添加 hazard。

12 个数据集分别在 bits=4,6,8 上穷举。允许格点数为 9、33、129，因此 12×(9+33+129)=2052 个完整似然目标、36 次 fit；两个额外 bits=4 的精确同分例再加 18 个目标、2 次 fit，总计 2070 和 38，符合协议。brute_case 的独立目标按每个重数重复相乘，未复用候选 likelihood 的幂实现；它同时比对 word 与完整最大似然值。

同分夹具的乘积正比于 31+15λ−16λ²，驻点为 15/32，故 Q4 上 7/16 与 8/16 同分。incumbent 为 6、9 时分别选 word 7、8，确实检查了“精确同分先靠近 incumbent”的规则。

Q24 的两组内部驻点分别为 1/2 与 137/235，另有两个边界和一个保持任意 incumbent 的平坦例，共五项。内部组按闭式根定位相邻格点，用独立精确乘积选 word，并核 derivative(root)=0；其余三组核边界/保留结果。额外两个 prefix/full-history 拟合独立记为 doublecount_boundary_fits=2，未混入五项 Q24 计数。

两个曲率量分别核为 −284501/5659641 与 −58/8649，并保存完整 episode 在 λ 坐标的正曲率。两项重复计数拟合核相反端点。10 项拒绝分别覆盖空行、零证据、大于 1 的证据、float、bool 重数、负重数、总重数超界、bool bits、bits 超界和 incumbent 越界。它们是这十个具体拒绝例；不能据此声称所有合法/非法 API 输入已穷尽测试。

## 2. 导入、唯一尝试与资源

受支持入口应是 execute_once.py。它在创建 child 之前读取并核对六个输入，先用 x 模式创建 ENVELOPE_ATTEMPT，再以同一 Python 的 -I -S -B 运行 driver。重复的同目录尝试会在 child 启动前遇到已有 attempt；没有内部重试循环。

verify_once.py 自身在 main 内的 identity 检查之前已导入三个本地模块。因此不能把裸 driver 入口描述成“候选导入前有源保护”；该性质依赖已冻结 execute_once 入口及其隔离目录。协议自身的精确 SHA 还必须由最终已审请求绑定，不能只依靠协议自述 inputs。

child CPU 软/硬 30/35 秒、地址空间 256 MiB、单文件 8 MiB、CORE=0、NOFILE=64 与协议一致；wait=40 秒，超时后 TERM 和 KILL 各最多等 3 秒。冻结 driver 不创建子进程，本封套没有提供一般可逃逸后代隔离的证明。父进程包括归档的 60 秒总预算须由实际 provider/request 执行；代码中的计时记录本身不是总墙钟中止器。

## 3. 原件保管与接受条件

driver 保存全部历史证据、每个小格点的完整目标、Q24 候选、反例、拒绝与前后输入身份。Fraction 保存为十进制分子/分母字符串，避免大整数经 JSON binary64 丢失。RESULT 的 cpu/wall 截点在结果 JSON 序列化之前；不能称为全过程成本。

外围保存原 stdout/stderr 并 fsync，只有 child 0、未超时、六输入前后相同、RESULT 状态 passed 才置 accepted。所有收集项须为单链接普通文件；原 payload 限 64 项/16 MiB，写入前再次核哈希，实际 ZIP 另限 32 MiB。ZIP 全 CRC 和每个已列 payload 的长度/SHA 回读通过后 fsync 归档与目录，才写 ENVELOPE_TERMINAL。后者是归档闭合后的单独原件，不在早已封闭的 ZIP 中。

最终验收应同时读取原 provider/controller 的实际退出状态、ENVELOPE_TERMINAL、EXECUTION、RESULT 和完整 ZIP，并再次核协议及六输入身份；不得只凭 RESULT.status 或 accepted 字段。provider 超时、外围异常或归档不完整均保留为失败/未闭合，不能将完成的部分算术倒写成整体成功。内层 wall、归档前 wall、terminal wall 的截点也须分别保留。

## 4. HIA 与收益边界

这些是有限有理输入的代数夹具。12 个数据集、整数重数及重叠 prefix 不被重新解释为真实独立任务；没有新观察、RNG、HIA/native 调用或 owner adoption。该资格即使实际通过，也只给出本参考算法在固定面板中的结果，不证明任务收益、所有输入的定宽实现、模型字节安装或完整迁移。

下一阶段若研究 HIA 精确选择，必须另给定宽整数/多精度表示、每次加乘除和比较的溢出界、分配与步数、精确同分和未知区间拒绝。不得以本 Python Fraction 成绩替代 packed/native 当前帧或原 owner 的资格。
