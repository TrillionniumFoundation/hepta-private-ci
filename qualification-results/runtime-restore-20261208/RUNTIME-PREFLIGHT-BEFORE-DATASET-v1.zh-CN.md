# 将实际运行映像准备放在新 Dataset 授权之前

状态：源码 PRETEST；本阶段未启动 Rust 测试、Qwen、程序、训练或任何旧操作重试。以下失败测量来自原第三次正常链，修复没有改变那个运行的源码、签名、截止时间或输出。

## 已确认的实际故障

原源码 `6cb367e`；已知 launcher `1a2564254fe-e37d-1ccce`，原 gate 返回 100。此前没有返回 job 身份的调用仍保留 UNKNOWN；后来的已知 job 不被称为找回原 job。

原 TRAIN 运行 PID 2995643，完整 `/proc/self/exe` 映像 899,910,728 字节，inode 51752149、device 2050。全文件 SHA 为 `6b653eac21b58c55b5eb80c6264b53413a5bb6c66607f930c1b01fc07e22adec`。

| 原测量 | 实际值 |
| --- | ---: |
| 运行映像完整 SHA 捕获 | 58,629,153,226 ns |
| 进入数值前的训练尝试 offset | 59,360,033,820 ns |
| 该 offset 中其余工作 | 730,880,594 ns |
| 新 Evaluator issued（原 Unix-ms） | 1796743583355 |
| 新 Evaluator expires（原 Unix-ms） | 1796743643355 |
| 数值开始时真实 protected time（原 Unix-ms） | 1796743643056 |
| 数值开始时 Evaluator 剩余窗口 | 299 ms |
| 实际数值耗时，含失败前检查 | 315,214,525 ns |
| 已完成参数更新 / 下降检查 | 3 / 3 |
| 原计划步骤 | 4 |
| 拒绝阶段 | step 4 的 before_step_current_check |
| 拒绝原因 | numerical 与 Dataset postcheck 均为 ValidityWindow |

原 ModelUpdate 的 issued/expires 分别为 1796743642912/1796743702912；它的后检查通过，Memory 来源后检查也通过。原模型未返回，Artifact 未发布；实际已付的 3 次参数更新、3,075 次参数标量更新及所有记录的算术成本仍然保留，不能写成零训练。

完整原件保存在根线 `qualification-results/native-third-normal-chain-20261208-v1/execution/gradient/`：

| 文件 | 字节数 | SHA-256 |
| --- | ---: | --- |
| TRAINING-RUNTIME.json | 994 | 5b3840e04cd02e12da164cd018efedd6c5b2147e3b41f1ff263ad0128850699e |
| NATIVE-DATASET-FREEZE.json | 3233 | ecfcc1a90b13932422544b12ca5dc68d51e2b103514f5d94c520365811282785 |
| MODEL-LEASE.json | 634 | 1608f20a2970c4eb52f08f9a9685f50bc7627e77736f1206f75bda558af847c4 |
| ORIGINAL-RETURN.json | 1968 | 87bd986e8a056c86b449f04d2041400cdde99a8f4c20b7f03b50a21a3388abf7 |

## 最小修复及其权限含义

旧顺序是新 Dataset 签名 → 实际来源准备 → 完整执行映像 SHA → Replay 准入 → ModelUpdate → 梯度。完整映像读取不依赖 Dataset，也没有学习副作用，却占据其新签名的使用窗口。

新正常入口先解码显式任务、authored root 和原来源引用，验证数值计划，再完整读取当前进程的执行映像。Linux 仍直接打开 `/proc/self/exe`。新的不可外构造 `PreparedFreshGoalErrorRuntimeV1` 保留原 FD、真实 PID、inode/device/size/mtime/ctime 与完整捕获字节；不存在接受调用方摘要或跨进程缓存的构造器。

完成这项准备之后才打开实际 Memory、创建当前角色句柄、生成新 snapshot payload 并签名。签名前与进入训练函数时均轻量核验同一 PID、保留 FD 的 metadata，以及 Linux 内核当前执行映像的 inode/device。原 FD 持有到训练尝试结束。完整哈希仍只执行一次，新的准备不是源许可、Dataset、ModelUse 或 ModelUpdate。

旧 PROGRAM 的 Observer 与 relation 使用已有 `verify_recorded_observer_v1`：原 signed bytes 在原 issued 时验签，随后真实当前 trust/root/role/credential/scheduled revocation 仍检查。真实原 ACK、当前 Dataset active projection 和 Memory 引用也继续核验。Generator 是原已 ACK Decision 的事实身份，不被重新调用来授权训练。原 namespace、Memory 与角色 credential 总窗口不会延长；新 Evaluator 的普通 60 秒窗口、Replay、ModelUpdate 和 5,000,000 微秒数值预算都保持原合同。

新尝试的 `actual_total_elapsed_nanos` 和数值 offset 从同进程 runtime 准备开始计时，因此完整哈希成本仍计入训练尝试；normal command 的总时长继续涵盖更早的根和来源输入读取。返回记录另列完整 runtime preparation 耗时、训练函数耗时，normal receipt 保存 runtime 准备完成后的真实 protected Unix-ms，便于同新 freeze issued 时间核对。不从该前置顺序推导系统收益。

## 验证范围

新增两个小型真实 FD 机制测试：路径被替换后依旧哈希保留 FD 的原字节；同 inode 的实际内容变化使轻量检查拒绝。这些临时文件不冒称执行映像或 Dataset。测试尚未运行。

真正验收由新的独立、预先固定正常链完成；要求记录新 runtime 完整成本和准备完成时点、新原签名窗口、实际全部梯度和后检查，并继续向 Artifact 发布与下一任务消费推进。原第三次失败不能重新签名、续窗口或在同原任务下重新训练。
