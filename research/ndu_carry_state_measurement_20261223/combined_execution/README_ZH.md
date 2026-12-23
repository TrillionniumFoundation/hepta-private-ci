# 单会话：两项 DAG Torch 连接检查与固定状态配对测量

此目录是 source-only 草稿，尚无 provider plan 或执行。科学源固定于 715affca6265271f683f0763c01bd2f74bfb24ee 与 ccddab8f0876a6feaa0134a98c61086ea69d8843。最终配置须完整绑定实际 source closure、私有声明、owner、长度与 SHA，再经审阅发布和唯一 request GO。

## 独立阶段

DAG 阶段只调用两项新检查及其 summary，不语义读取训练 bundle，不调用旧 6/3/16 项检查。paired 阶段只读固定 train 8..15 的最小无目标 bundle，完整保留 39 个 JSON。两阶段分别保存原 stdout/stderr、异常、return value、terminal。

比较失败保留已 emit 原件；未 emit 的内存状态不声称已保存。数值失败后若源码/输入身份保持，仍运行另一阶段；身份失配则停止并 HOLD。historical root/child 字节不等是有效原始结果，不改样本或重跑。

DAG 的两步 carry reward 是可微线性代理；paired 不调用媒体 head、reward、NDU 或 optimizer，不重跑大型 encoder；仍执行原 8 次小 adapter 与初始 phase。64 次 MLP 与 8 条 carry 轨迹的工作量不同，计时不能直接作为同工作量加速。仅重验实际上传的小包，不冒称云端重哈希原完整 checkpoint/bank。

## 来源、容量与保全

native 输入目录仅有声明文件，无 manifest.json。封装通过 HEPTA_PRIVATE_INPUT_ATTESTATION 核 manifest SHA、owner、files/total 与 before-child 标志，再核输入原字；ROG 保留原声明及运输 ZIP，不声称 child 重读原声明。after-child attestation 留给外部 gate。

全部实际 source/input 在候选 import 前核对并保留原字，两个阶段后及最终分别再次核对。固定模块路径；actual 与 metadata 四包版本/入口 SHA、Python、线程数均记录，不安装依赖。

原 private600 FSIZE 为 4 MiB，因此直接用非 seek ZIP 写固定分卷，不先落大 ZIP。DAG 1卷，paired 7卷，provenance 2卷；未用分卷也创建 0-byte 原件。完整串接原字核 CRC、namespace、每成员 SHA。paired 单记录1MiB、全部记录16MiB、含日志的完整目录24MiB；DAG原目录3MiB，provenance6MiB。raw 上限包含归档 manifest。

13用户输出+2 native自动attestation+2 provider原日志，共17件。CLI只声明13用户文件。外部按完整17件核96MiB总门；ENTRY内部13件总量不能代替它。完整日志不截断，若 FSIZE/空间等阻断写入，保留真实前缀与错误，不声称未写部分完整。

source/input失配、目录/归档失败、缺件、容量超限或native未知均 HOLD。内部status不代替真实exit/stopped/nonalive/after attestation。全部17件且两份 durable 全SHA/CRC/namespace 成立后，才能普通 collect/release。完整数值负结果可收取但不认检查成功；不自动重试科学。

native600s、CPU550:560、AS16GiB、FSIZE4MiB沿既有合同，不是cgroup。576s cooperative在stage/emit检查，硬上限由native承担。计时保留源码导入、阶段、归档和整体；不新增资格框架。
