# Prior reference R2 原始保存件：独立验收 R1

独立保存件读者 R1 实际通过：外层 exit 0，完整 INTENT、RESULT、CLOSED、135 字节标准输出和空标准错误已保管，没有 FAILURE。完整标准输出记录 68,339 项检查；RESULT 发布前记录 68,331 项，两者属于不同记录时点。原 reader R0 的真实失败继续独立保留。

原参考计算没有重新执行。新 HIA assemble / verify / compile、VM、native、worker 和 owner 调用均为 0。本验收不签发后继 78 次 native 计划的许可。

## 完整原件与源码范围

读者绑定原成功参考执行的完整工件和独立控制回执，核对原 15 个 workflow 步骤、外 ZIP 406 个成员、内参考 ZIP 167 个成员。唯一安全路径、完整 CRC、长度和 SHA256 全部通过。两层解压总量为 24,383,537 字节，小于原冻结 64 MiB 门；内 ZIP 为 166 个 payload 加闭合清单。

48 份冻结文件、250 份固定官方 compiler package 文件、两份源码守卫、两份 compiler 守卫均按原字节核验。250 文件集合是官方 Python package 投影，并不构成完整 B3 工具链资格。环境清单保存 3,126 个 stdlib 身份，原包没有复制全部 stdlib 字节，读者没有补造。前后加载模块分别为 154 / 158，映射文件均为 39，按冻结的允许类别与身份核验。

## 51 条完整记录和保存整数证书

原 51 条 source、intent、return、expected 记录的全部缓冲字节逐项对应，分为 13 成功、38 拒绝。实际参考 word 算子入口为 46；另 5 条在长度边界拒绝。因此 word 算子内拒绝数为 33。

返回码的准确分组为成功 13、结构拒绝 24、数值拒绝 7、兼容拒绝 7。全部拒绝的 output / workspace 保持原字节。原 native seed / t1 / t64 夹具与一项明确的结构性重排夹具分开记账，不把后者称为新的实际 native 历史。

读者对 13 份保存的独立证书共 26 项 scalar，用有界整数交叉乘积验证原 raw-lift 分数、返回 binary64 metadata 与记录相对误差的等式，并确认严格小于 2^-48。共 28,314 个保存 mass words 做完整结构、正规数与范围检查。

读者没有重算 mass 值、归一化树、ratio 或 raw-lift 积分。原逐 mass 独立参考比较仍归于原固定 oracle 的实际执行；读取该记录不能另算一次独立数值生成。

后继库存仍为 51 standard + 13 repeat + 12 ABI + 2 adjacency = 78，只是计划，尚未发生 native 调用。

## 原控制和真实费用观察

10 条原控制命令的请求、标准流及终态全部核对。原 timeout leader 的 pidfd 确已退出；reference 进程与 leader 分别记录；InvocationID、持有的 cgroup 目录身份、实际 empty / removed-held 状态、严格成功终态与 stop 回执相符。读者没有重新探测或重启原服务。

原 reference 进程发布前墙钟 6.063186772999998 秒，CPU 5.881764494 秒，进程 peak RSS 70376 KiB；原 service 墙钟 6.370429422000004 秒。systemd MemoryPeak 原字符串为 6930432，CPUUsageNSec 原字符串为 6005865000。这些独立观察保持原义，不把 MemoryPeak 变成经验证的全后代 RSS，也不宣称 aggregate CPU 上限已证明。

R1 读者发布前墙钟 0.8956344909965992 秒，CPU 0.88878465 秒，peak RSS 72940 KiB。实际 CPU soft / hard 为 30 / 35 秒、AS 为 512 MiB，内墙钟 60 秒、外层 70 秒加 5 秒终止宽限。SIGALRM / SIGXCPU 实际已解除阻塞，SIGXCPU 为默认处理。whole exit 0 和无 FAILURE 单独成立。

## 保留的失败与修复

原 R0 reader 唯一执行 exit 1，因 strict base64 解码拒绝原 capsule 的 LF 折行。其源码、请求、六输入绑定、INTENT、错误与外层回执全保留，没有 RESULT / CLOSED。

R1 只改 fixtures() 的传输解码：严格核声明编码与字符串类型，只移 LF，保留 strict decode 并逐字核规范重新编码。四份完整 fixture 的长度、SHA256 与 Git blob 均匹配。其余 36 个函数和顶层代码保持，原科学源码、expected cases、数值门和预算均不变。

本结论限于原参考执行的保存完整性、原控制闭合、全记录一致性及保存 scalar 证书的整数核验。后继 native / B3、生产 owner 迁移安装、业务采用和效果授权继续分别资格。
