# 原生执行与输入身份：第五轮证据快照

本快照继承已发布报告提交 `e27493a5b284c5629950720939388dfea9d2171e`。它保存本轮实际原始输出、失败和独立读回，不重新执行训练、模型、Cargo 或测试；没有合并、部署、发奖或修改资格门。本轮工作仍在继续，**全部 blocker 未闭合，不能据此声称已连续完成 20 小时或形成 foundation model**。

## 1. Chain 的原入口得到什么结论

固定提交为 `7f582fad85d708526a0eb406c35de3378f39e8be`，完整源树 `c8efb89d81be2ddd04ad6d6f586ebc33e5b00d9f`。此前保留的源目录丢失后，按相同树恢复 42,560 个文件、4,034,972,273 bytes；恢复不是新的模型实验或原生资格。恢复 receipt、原执行请求、所有终态和完整日志见 `chain/`。

原完整 Python 入口实际结果为：源完整性 **43/43**，四个选定模块 **96/96**，PQ 当前读回测试 **18/18**。18 项入口使用原非 verbose 输出，不能补造逐项名称。七个阶段包括 preflight 与前后源身份，累计 wall 177.783742 s，cgroup CPU 75.291316 s；前后源身份文件相同。这里没有运行 Chain 的全部 Rust/加密/全链门。

PQ reader 的真实结论仍为 **HOLD**：冻结数量 2,613，当前 2,647；65 个替换、34 个新增；`source_revision_bound=false`，不能继承旧资格，没有可宣称的失败概率界。reader 正常结束和它的测试通过，都不把这个 HOLD 变成密码学证明成立。

本目录完整保留 64 个原始证据成员，其中 manifest 精确索引另外 63 个成员。第一版归档缺少 7 个 RUNNING 文件造成的首次读回失败也保留；随后按实际远端原件补齐，逐成员 SHA 复核，没有重新跑门来覆盖这段历史。完整归档 SHA256 为 `5881a3e7a7f37659d842e57070c468a83e5f211a599b3da116cac0919d78f081`。

## 2. Worker 所需二进制：Cargo 完成与控制器失败必须分别记录

本轮固定衍生源含 10,270 个输入，身份摘要 `64d1d7223b947b91a1ef27593aa379d599bb93ba6f154cb87f4204d63073801c`。这是明确的衍生组合，不能称作任一上游提交的完整原树。

前三次相同原 build 命令均在 600 s 内未完成，并各自留下终态、日志和成本；累计命令 wall 1,800.413861 s。每次 1 CPU、4 GiB，没有 OOM。它们没有测试执行，也没有测试 PASS。原输入身份、已编译进度与完整代价用于判断是否值得继续；超时不被抹除。

第四次经独立审查将单次上限设为 1,200 s、仍为 1 CPU/4 GiB；实际 Cargo exit 0，日志含 `Finished dev profile ... 4m 59s`。随后控制器因把生成 ELF 的正常 Cargo 双硬链接误套到源文件的单链接读法而 assertion 失败。**原 job 仍为 failed/exit 1，原最终 receipt 缺失；精确命令 wall 和 cgroup 成本未知**。job 从创建到终态发布的 347.936 s 不是补造的命令耗时。

另一次只读检查耗时 2.553550777 s，逐字节验证 ELF、固定大小和 SHA、两个链接都位于本次 target、链接关系及 inode/版本前后稳定，结果通过：

| 产物 | bytes | SHA256 |
| --- | ---: | --- |
| codex | 563,911,592 | `66982bda9fbe8eab06df42d4a557a1ffc3ce6ba675ecc586851e997e8bafea36` |
| codex-code-mode-host | 120,702,384 | `afef4e09d9b70656fee37dcbe2155d3a0e6bf8053f43c9617d02498e0af78829` |

这是新的独立 artifact 证据，不是改写原控制器失败，也不等于 worker 测试通过。原 systemd unit 已不可寻，默认状态字段不归属于原命令，不能据其重建成本。源码的单链接要求仍保持；生成 ELF 使用单独、精确绑定的检查。

## 3. 原 worker 包测试本次未执行到测试阶段

原入口为 `just test -p codex-hepta-infer-worker-host --offline --test-threads 2 --status-level skip`。它没有测试过滤；`--status-level skip` 只控制报告显示，不是跳过测试的选项。冻结控制器要求所有原包测试和实际新增名称，不能借用其他源上的历史通过数。

job `1a241983432-e37d-a1cb` 的命令实测 600.128423271 s，exit 143，内层超时；执行只到编译阶段，**0 项测试进入**。命令区间 cgroup CPU 为 598.844468 s，peak 3,252,027,392 bytes，无 OOM。direct-child rusage 只覆盖 wrapper，不冒称完整 CPU。独占进程清理后的 `remaining_or_unknown=[]`。

新版控制器在后置检查前已 fsync `COMMAND_TERMINAL.json`，因此成本不会因后置异常丢失。后置源快照通过路径集合检查，但内容/模式身份比较触发断言；原控制器 failed/exit 1、无最终 qualification receipt。

独立只读后态检查实际确认：全部 10,270 路径均在，仅 `codex-rs/Cargo.lock` 的 bytes 改变，两个 ELF 的内容、链接与版本仍等于输入。完整 lock 前后均 421,173 bytes，SHA 分别为 `899f6cefeb8097787adbeff29c06dab2b6f1bf94c917fecfd4f3b723930461aa` 与 `e3a0e98332ecd6b264de31162a470732c02e6315ca915070b373f171aa7a9218`。精确旧原件恢复命中原冻结 SHA，没有拿当前 HEAD 的另一份 lock 代替。实际 463-byte diff 仅为 app-server 中两个依赖的位置排序；sole 与 root 各自完整解析两份 TOML，确认 1,529 个 package 的依赖多重集及所有其他字段一致。`worker/terminal-readback/` 保存诊断、原 runner、完整命令日志与独立复核。

原 runner 仅在调用参数提供时转发 `--locked`；本次只有 `--offline`。实际排序变化与 Cargo 重写 lock 相容，但没有 syscall 跟踪证明写入者，因此不作进程归因。新的后态输入摘要为 `38943447190c67b057b69d88e162271cbf1c31f2b44fba7aff3873f2a327c3f0`。依赖语义相同不会把旧 600 秒超时、0 测试或旧源身份变成通过；下一次资格必须显式冻结并验证准确新输入，不能恢复文件后伪称原次前后相等。

## 4. 仍未闭合的执行门

整个 workspace 的 offline graph 曾因缺少 `accessory 2.1.1` 失败。后来获得该 crate 的正确输入，不等于全图已经重跑通过；选定 8 包的 194-root graph 通过也不是完整 workspace 通过。原 Bazel 元数据门仍为超时；所有自有进程已清理，但真实阻塞原因未确定，不能手工改 lock 后称门通过。

HIA 原操作 `x230/1a23fc0978a-e37d-81db` 仍为 UNKNOWN。沿原 args 与相同 key 的观察没有产生新 operation；私有 job 元数据不可得。原 args、响应和新读回保留在 `hia/`，不换 key 制造另一实验，也不将未知归类为编译成功或性能失败。

## 5. 证据边界

本快照的整理与 Git 对象验证不执行原生训练。每份原记录保持自己的源、命令、时间、退出状态和 SHA；历史时刻的字段不被更新成后来状态。源清单覆盖与全文语义审计是不同范围。汇总报告的原 formatter/blob gate 只验证此报告提交，不能赋予其中 `.source.txt` 数据任何 Rust 编译或运行资格。
