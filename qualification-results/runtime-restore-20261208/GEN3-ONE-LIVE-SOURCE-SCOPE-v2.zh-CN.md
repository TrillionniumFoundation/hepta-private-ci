# 同一真实 live scope 消费旧、新来源

状态：源码 PRETEST；尚未发生新的数值、授权写入或发布。

`IssuedContinuedReadoutSourcesV2::with_live` 将 inherited/new 的实际 `SharedExperienceUseV1` 一次交给原 Host/SQLite Replay consumer。它严格覆盖新 native Dataset 全部原 Memory revision 与完整 citations commitment，不拆成彼此脱节的两个来源作用域。

普通前后检查继续读实际 Memory/CurrentCut、旧 source-session 当前普通签名、D1 原当前来源、D2 本次普通 Evaluator 窗口、原 Observer 当前性、实际 Artifact CURRENT 与全部祖先 withdrawal。回调的实际结果先保存，再记录 Dataset/parent 与 Memory 后检查；失败不吞掉已发生的结果。

数值子作用域先取得同址 Artifact owner 的不可变短借用并完成原完整 current 检查，再持有实际 learning writer 到数值回调返回。D1、D2 各用 actual backend+witness/source projection 的 borrowed current cut。D2 的 recorded 解析只避免在锁内重算其不可变原件；每个真正数值入点仍必须复验本次普通 D2 Evaluator token，不能借 recorded 形式绕过它的当前 TTL。

每个末端 source entry 从原 Memory live entry 获取真实 protected time，并检查实际 Registry/Cut/Replay deadline、两个 borrowed Dataset cuts、D2 普通 proof、旧/new source-session 普通 proof、原 Observer、全部父 Artifact 时间。它不重新进入 Memory/learning 锁，也不在末端进行大哈希。真正的 ModelUse/ModelUpdate consumer 必须在其最内层调用这个不可外构造 entry；本阶段本身不产生这两项权限。

同址 owner 的最后 CURRENT/withdrawal 检查放在 learning writer 释放以后，避免锁重入，并独立保留原结果与 parent postcheck。这里没有声称独立 authority 在整个数值过程中不可撤销。

模型 Registry 只能来自已验证同一实际 namespace/Memory 的 opaque `ResearchReadoutMemoryV1`，不是调用方字符串或另建 Registry；后续两项模型权限从该真实 registry 独立发行。
