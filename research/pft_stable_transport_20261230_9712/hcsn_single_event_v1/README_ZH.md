# 单事件接口接收与执行范围

本目录固定作者 tree d95f0bd125b0fa7c0341d8a763244003a9c90745 的八件源码/说明。Root 已阅读全文及完整最终 peer；数学、形状和记录保留没有剩余静态阻断。peer 报告为 15215 bytes，SHA256 ae1531877fefa0b2dc9e7ebebd3234f19af5ad17ce94f9b5990f392397a9809b，审阅者执行次数为零。

## 已取得的实际结果

一次正常执行 exit 0：十八组、174/174 检查通过，十二完整返回和八拒绝记录均保留。八件源码前后身份一致。完整结果与成本见 [actual_result_v1/README_ZH.md](actual_result_v1/README_ZH.md)。实际模型、原 Phase flow、ODE、事件定位器和旧套件调用均为零。以下准备状态保留其历史语义。

## 实际接口

旁边的 hcsn_actual_reset_interface_audit_v1 保存五类 HCSN 接口审计。该审计线全文读取 24 份文本，其中 14 份 Python，总 249452 bytes；并非全仓依赖闭包。固定 CI 76066dd654595b9daaf4cea419ba67f3859df248 和 papers d627651b9670ccaa291eab4f1e040e99c467f9c4。Root 后续核对 CI main 118762f1ce142d7b20e46d75e4a69f7a3bc25b55 的十五个选定 HCSN 源路径，blob 均不变。

原 Phase 伴随使用正损失梯度 lambda；新核按 lambda=-p 转换已发布的最大化 Hamiltonian 约定。guard/reset 显式时间、两侧 running 成本、junction 成本以及 guard/reset/cost 参数项均保留；矩形 reset 不要求可逆。

核要求 supplied jet 的 gamma 非零与 guard_value=0，且严格处于连续段内部。它没有 root 定位、积分、真实域检查或近似 root 投影。新神经几何为 q=(z0,a0,z1,a1)、g=z0-h、R=(r,a0,z1,a1)，不改变原金融继续域。

原 fp 经明确十四个旧坐标加 h/r 两列映射。新旧同为 4x16；相同 shape 不证明坐标来源，调用方不能重复 remap。连续段、初态、终端贡献和固定观察时钟的原 jump 仍独立保留。

## 固定有限验证

check_literal_controls.py 拟执行十八组：十正、八拒绝，二十次 API 尝试、十二返回、八拒绝。174 个 check 为静态手计，执行前不是通过记录。最终 checker 保存每次完整精确返回、work 和拒绝 trace，stdout 上限 262144 bytes。

SOURCE_FREEZE 与 AUTHORING_STATUS 是准备时历史快照。实际结果另存完整退出状态、原始 stdout/stderr、源前后身份与成本；不改写历史状态。成功仍只验证给定事件 jet 的局部代数。

## 准备时连接状态

本地只读 pwd 在 exec-server 创建进程前失败，错误为 transport disconnected / recovery timed out；用户环境随后明确 offline。HeptaRuntime 只读 host_list 返回 tunnel_client_not_seen。两次均未启动科学计算，也不是自动审批拒绝。

准备时新核执行次数为零。可为这份新核准备正常、短时、固定源码的 GitHub Actions 检查；历史 UNKNOWN 均保留原状。

## 后续接口问题

真实事件位置、首次与孤立性、reset 后继续域、ODE/伴随数值误差、事件拓扑变化、Brownian 首达、模型任务收益和物理多运营商效率仍需各自的证据。
