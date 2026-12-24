# E96 science owner v1：独立只读源码审阅

## 结论与边界

本轮全文读取 science_owner_review_v1 的全部 14 件（6 个 Python 模块与 8 个协议、请求、绑定和清单），共 86668 B；初读与末次完整回读的 text、bytes、SHA256 全部相等。父 SOURCE_MANIFEST.json 为 1666 B / 25e4e29cd5363bce0738a7e38a855fd7facbc046aeac080d50682f418e8c3979。审阅没有改动任何候选或旧原件，也没有 import/AST/资格/模型/AD/rank/LP/HIA/Native/Git 执行。

当前存在一项确定的执行前阻断 F1。其余本报告列出的入口、保存集合、费用与收尾路径未发现第二项确定 blocker。这不是实际科学成功或数值误差界；下一修订仍须 Root 审阅、发表、真实授权并执行。

## F1：Torch 虚拟模块被当成磁盘文件

e96_science_gate.py 的 modules() 第 158–168 行遍历 sys.modules；第 164 行对每个非空 __file__ 执行 Path(value).resolve(strict=True)。child 第 73 行先 import e96_driver/Torch，第 80 行执行该门，第 92 行才调用 driver.execute。因此这不是科学完成后的附加检查，而是调用前门。

当前固定 Torch __init__.py 第 2758–2762 行从 torch._ops 和 torch._classes 取得对象，并将二者登记为 sys.modules 的 torch.ops / torch.classes。实际完整 _classes.py（1786 B / 0db3dc302e28fd085065ea2883ce33fa4af406b9fd1439f2a431f053e9a764b9）定义 _Classes(types.ModuleType)，其类属性 __file__ 是相对 sentinel "_classes.py"，__name__ 为 "torch.classes"。实际 _ops.py 的 _Ops 同样使用 "_ops.py" / "torch.ops"。本次只读源码，未导入 Torch。

固定请求 cwd 是 /home/qian-qi/.cache。上述门会将 sentinel 解析为 cwd 下的路径；即使恰有同名普通文件，该路径也不属于已声明来源。因此当前实现无法以真实 virtual module 的 owner 来源通过这一检查。不能将该源码事实说成一次新的实际失败。

最小修订限这两项：核 exact 模块 key、exact owner class/type、__name__、类 sentinel，以及 sys.modules / vars(torch) / vars(owner) 三方 object identity；torch 主入口、torch._ops 与 torch._classes 的真实绝对路径、固定字节与既有来源门继续核验。其余 relative / 缺失 / 未归属 __file__ 仍拒绝。不得以一般忽略相对路径、扩大来源根或仅匹配模块名称修复。三件 Torch 实际身份与读取范围在 SOURCE_BINDINGS.json 单列；__init__ 和 _ops 仅定向读取相关定义与注册块，另用 file_info 核完整 SHA，未冒称二者全文重审。

## 其余已核执行路径

1. bootstrap 在模型导入前核固定 byte-reader、gate、own manifest 与 SOURCE_CLOSURE；4 个既有 bundle 的完整成员集合及 7 个旧原件都由原 reader 读回。旧 ownership.py 7343 B / a242cbb4618a7db9f4fbad0cfe928137ec27b2637024e3e87c1710e8bd7bb372 已在本轮全文重读并匹配。正常 connector publication 使用 observed_commit / full content+blob / actual update 字段，没有再伪造 Git CLI exit。
2. 资格先决只读固定实际 60 例的三原件和 Root 已核 H 投影，不重执行资格。科学 child 使用同一解释器 -I -S -B，仅显式增加固定 source / site 路径；单线程、grad enabled、非 inference_mode、RN-even 门在 driver 前。父无 NumPy/Torch/model 导入。
3. runtime v1 明确为原 14 byte pins + 703 stdlib/RNG、真实恢复 H 投影及 libc10 nlink=1；其余门未放宽。父两次 runtime 声明合 1052481450 B，在 2 GiB 显式读 cap 内；child 256 MiB Book 不重复做 runtime 全扫。此范围不等于所有动态依赖，也不等于另一条 USPS 的完整 stat profile；这项范围差异本身不列 blocker。Root 可在后继选择绑定已保存恢复 RESULT/H_PUBLIC 的完整字节，旧 nlink=3 历史仍保留。
4. 原 driver/core 字节保持：3 seed 各 512 行、1536 图、23040 Dense、992919552 forward MAC、4608 reverse API；原上游 4608 单列，backward MAC 为 null。父逐键严格核实际工作计数、正整数时长、完整 arithmetic counts、三模型/flags/observer 恢复，不能以保存声明代替独立 AD。
5. 旧 64 维梯度、moments、四组 320 叶、15 forward 的原逐行比较仍由冻结 Replay 执行。新 hidden 实际取自 image_refiner.2 第 7 号调用输入；W 由同 STEP600 的 21-role model identity 绑定。父重新核保存结果中的 W、模型身份、signed minus-MAC 切片和 exact record 规范，没有自行重算梯度、cross matrix、rank 或 LP。
6. saved checker 的字段与原 producer 对应：33 输入/66 次/52592354 B，9 gzip 数据额度 168 MiB + 单独 EOF probe，13 NPZ。dyadic 输出经原 Arithmetic.dyadic 化简，父 canonical/GCD 门与该格式一致；cross 项非负。每 seed 的 4809 个 exact record 共 14427，低于 20000 上限；最高 16384 bit，普通整数 GCD 不声称是 Fraction/科学操作。
7. process 复用真实 Popen PID / namespace / group-session 身份的原 Owner，未回收 leader 后至多一次 group signal，真实 wait 和 adopted ECHILD。两原流在 cap 下连续落盘，失败最多额外保留一个已返回 overflow 字节；关闭、flush/fsync 和清理错误进入首错/secondary 字段。没有按猜测 PID 操作或把未完整输出当 EOF。
8. 成功集合是 18 科学件 + CHILD_RESULT/CHILD_MANIFEST + 5 父前置原件 + OWNER_RESULT/MANIFEST = 27。最终文件门位于两份父 metadata 写入之后，整个新 root ≤192 MiB、≤64 files、≤16 dirs；child 与 parent 都在 inventory/fsync/stdout flush 后再核截止。实际 child exit0、两 EOF、ECHILD 和 Root 实读 H0/三终态/双 EOF 缺一不可，早写的 passed 不覆盖后来的非零。
9. 科学 writer 184 MiB、child metadata 2 MiB、parent metadata 3 MiB、两流各 1 MiB、event 256 KiB 的上界之和 191.25 MiB，仍受最终 192 MiB 门。父 2 GiB / 5000 reads、child 256 MiB / 1000 reads 是显式读取账，不是内存声明或所有 Python import IO 计数。
10. 失败时原 driver result / partial arrays / trace / raw streams / Owner events 保留；无法返回的工作为 unknown。child 的 exact_new_forward_MAC=992919552 是完整计划常量；失败报告必须以 observed_work / driver 原记录为实际成本，不能把该常量当已发生费用。父保存检查明确不再解码输出 NPZ/gzip，不将其文件哈希当独立数值复演。

## 后继闭合要求

只需对作者的最小新修订核 F1、必要源 pin/根路径和恢复证据绑定差分，保持原 driver、科学输入、费用与期限不动。本报告保留 v1 的 SOURCE ONLY 问题历史，不把尚未运行的 v1 写成 H 失败。实际科学是否通过以及完整 H 成本均待 Root 唯一正常派发后据原件判断。
