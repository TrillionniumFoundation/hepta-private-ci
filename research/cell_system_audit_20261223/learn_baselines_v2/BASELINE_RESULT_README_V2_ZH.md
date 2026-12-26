# 固定 34 项基线人工资格：实际结果 V2

本包保存一次已授权的数值资格及其源码、依赖准入、修订历史和原始执行回执。原作业为 ROG `1a2a4e85cf8-d253-161dc`，唯一 key 为 `cell-fcf2-baselines34-qualification-v2`，权威终态 exit 0、无取消、无超时、stderr 0。没有自动重试。

## 已完成的范围

34/34 固定人工案例全部完成：8 次真实 HIPS Autograd 1.9.1 `autograd.grad` 返回，5 次真实 SciPy 1.16.3 BVLS 返回，9 个预声明求解结果准入案例，以及 12 个输入拒绝案例。8 次梯度工厂调用也分别留 intent/return；合计 42 条调用日志事件。数值包入口、原始返回与逐例原件绑定由 runner 的只读核查再次检查；核查没有新增包算法调用。

每项保存 INPUT、RAW、REFERENCE、RESULT 四份原件。独立 Fraction 路径检查原有理数特征与一次 float64 转换特征的梯度、半梯度更新、Q24 最近偶数投影、BVLS 原始解的约束和投影梯度；Walsh 案例另检查 325 项精确 Gram 元素。四个可解析 BVLS 结构例包含预声明结果锚点。资格输入的合成分数不是 Reader 输出，不能用这些数据宣称已经完成 A1 或真实任务学习。

`admit_solution` 是已验证矩阵/标签/parent 的内部结果准入辅助，不是完整公共输入验证器。正式调用需经过 `fit_box`；本资格明确预验证后测试其拒绝分支。后续科学实验不得绕过这个边界。

## 源码与修订历史

原 8 份基线源码清单 SHA256 为 `8bf6d6b18bddea9bf53b56d9dcb9020209d67e2b47b9549c771071d33b6b58ec`。加入人工 qualifier/oracle/runner 的 15 份 V1 文本冻结清单为 `73030877cec2c4226cddc4c837810084173b8f7ea638bfdb20b12314afe09216`，当时没有数值执行。

V2 清单为 `6460d1c234e426ce6465f543cb26b04f8cda36cb5462a882ee8ae2adfb1b413f`。原 8 份、所有数值实现、Fraction oracle、34 项名单及 qualifier 全部不变。唯一行为修正是在 create-only 创建 CALLS.jsonl 后同步文件和直接父目录；其他变化仅为 V2 路径/GO 身份及明确持久化的有限范围。V1 源码、包、清单及完整差异均保留。

原始执行 GO 为 `d1928e734c28f01a84d6083f0d6042becc8864b7f2dba65a9a9c805bf35ea565`。实际运行后 15 份源码均未变化。所有标为 FROZEN/PROPOSAL 的执行前原件保持原文；实际状态以 qualification-v2 下原结果及独立 HeptaRuntime 终态为准。

## 成本和依赖

从 runner 最初入口到原件清单完成，wall 为 1.730222076 秒，process CPU 为 1.084516912 秒；最终采样累计峰值 RSS 为 85,716,992 字节，观察线程数为 1。该时间包含 import、锁校验、所有人工案例、独立参考和序列化，不能称算法单次速度，也不是 HAR 训练成本。最终结果本身同步和退出由原 HeptaRuntime 时段覆盖，不冒充已经包含在此前内部采样。

外层实际合同为 180 秒 wall、1 GiB cgroup MemoryMax、CPUQuota 100%、nice 15。CPU quota 不是单核 affinity；入口实际 affinity 为 32。数值线程环境六项均固定为 1，Python 3.14.4、-I、-B、optimize=0。进程 CPU 限制 120/125 秒，单文件 8 MiB，CORE=0；没有设置地址空间限制。

Autograd 通过已锁定的官方 wheel 直接导入，未全局安装；NumPy 2.3.5 与 SciPy 1.16.3 来自本机已锁定安装。DEPENDENCIES_BEFORE/AFTER 保存实际模块路径和 93 个映射共享对象的大小/SHA256，原对象均未变化。观察包含 OpenBLAS、LAPACK 和 libgfortran 的实际文件。这个集合是实际运行观察，不能反称首次 import 前已锁定整个 OS/ELF 依赖闭包；后续 HAR GO 必须另行使用并冻结该运行依赖身份。包中保存实际依赖清单和官方 wheel，没有复制整套操作系统/已安装数值库二进制。

## 限制与保留的失败

本资格的 Reader、HIA f0、UCI 记录、任务训练、参数采用均为 0。它是人工算术及准入资格，不是任务效用证据、同预算优势、递归自我改进或七类细胞整体资格。原 A1 两核 B3 编译成功、两次 Reader 构建取消的完整证据属于另一个已封存包；此处没有第三次 Reader 构建。

早期 installed-lock-v1 对系统 NumPy 目录软链接的拒绝保留为失败原件。V2 仅精确允许实际已审的四个目录链接并锁定其内容，没有忽略整个安装目录。首次 15 源 V1 文本冻结没有数值尝试；V2 是本基线的唯一数值资格。

CALLS 的文件及直接父目录同步不构成整个祖先目录树掉电原子快照。本轮没有电源故障实测。验收仅到实际进程原件保全及封包后展开逐成员字节核对；所有过程失败和版本历史保持原样。
