# 自然图像两动作 Colab 载体独立源码审阅

## 结论

**ADMIT_CONDITIONAL_SOURCE_ONLY。最终 559a5e 源码范围内没有未关闭的确定 must-fix。** 本结论不代替真实 Colab 环境、owned runtime、模型输出、外部生命周期或释放准入。未执行任何项目函数、模型、Torch 导入、saved 数学、H 或 Git。

唯一源目录：/workspace/library-files/hepta_private_ci_29c216_restored/repo_audit/natural_image_refinement_colab_v1/source_package。

| 对象 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 7488 | 559a5e20b44ba0603fb3780d69084c76773116159f815970ced20ee0d46f0ab4 |
| SOURCE_ORIGINALS.zip | 403501 | af9b9dd402b264607edf24f5396ab80078ed9eb0f57ffe8f354e81883e02218e |
| INSTALL_SOURCE.py | 5907 | 1c08bbc3e83cd805731111ede1f4852606a17042ce8a85292c450ac61182bfa6 |
| NORMAL_INSTALL.json | 544838 | e84e935375fe94441486d113851eae0a563bcabbe36cc5a466b2d2a5489c9eae |
| 完整安装 stdin | 538314 | 5d522a8b67441a8afb1bb2f9f30696c7916c08afea909b9a4f58c6741737cdc0 |

已全文读 10 个新／适配 active、两个继承 contract/I/O、4 个冻结模型依赖、外部安装器、完整父差分、资源／恢复文稿、7 份 normal 与 ROOT_PLAN。完整 44 payload／45 ZIP 成员逐字匹配本地、MF、CRC、EOCD 与 EOF；19 AST 包含 3 份惰性父源码前像，不以 AST 计数替代语义审阅。FINAL_METADATA_VERIFICATION.json 是本次真实完成的 166 项字节关系，20106 B／b128127937aa52dfba6ba0d1f86feebda5ac4a3c688de5f18ca70e85367d3415。

## 唯一必须修复项及关闭

IC-L01：旧稿在入口、owner、两角色共享入口、准备器、collector 和外部 installer 返回前取消 ITIMER_REAL；随后 Python／Torch 退出阶段不再受原 absolute/close 钟保护。外层 180＋5 秒和平台 600 秒仍在，但不能冒称角色原 150 秒覆盖完整退出。

作者只删除五个新 active 及 installer 的末尾 disarm。五处完整精确差分和 installer 全文已经复核；原 hard handler、较早截止、信号屏蔽及所有资源数值保持。问题在最终 559a5e 关闭。完整修前读本保存于 snapshot01，原作者亦保存 IC_L01_SHUTDOWN.patch 和前像。没有改变科学源码或质量门。

资源表另补两个 child lifecycle 各 256 KiB，完整保守量为 37.125 MiB；仍小于 40 MiB 自身门及 96 MiB 官方门。最终父 saved 差分已机械更新为实际 _archive/current_originals 正文。这两项未增科学或执行前置。

## 真实动作、状态和信息

固定 8 张完整 28×28 输入由两动作共同持有。前 14 行／后 14 行区分计算进度，不是免费获取未来新观测。HOLD 从真实前缀的两层 boundary/ready 状态展平 128 维后调用原 decoder；CONTINUE clone 同一两层状态，编码余下 14 行，再解码。前缀状态在续算后原字检查未变。

原 HCSN 的逐层 chunk ABI 和 sequential renewal_scan 接收完整逐层初态，normalize 逐 token，层间使用当前块实际 hidden，支持这个分块路径。独立 whole28 控制从同一 checkpoint 另建实例并完整 forward；不复用续算输出。部分状态 decoder 是新研究动作，不能把原整图训练资格外推成其训练、泛化或最优策略资格。

模型主链从 repo 定位到 QUALITY_APPROX 写入的完整 AST 与恢复父 nir_model 相同；四个模型依赖完整 SHA 相同。新改动是来源、环境和保存桥接。没有训练、backward 或参数更新。

## 费用和质量

| 路径 | 每图 dense MAC |
|---|---:|
| 14 行共同编码 | 127232 |
| 单次 decoder | 58368 |
| HOLD 单路径 | 185600 |
| CONTINUE 单路径 | 312832 |
| 两分支共同观测 | 371200 |
| 独立 whole28 | 312832 |
| MLP | 65969 |

8 图共 6000008 MAC、6 phases、36 次 Linear 调用。共同前缀只算一次，两个 decoder 都计费。MAC 不含 nonlinear、state 操作、加载、保存和测量开销；另保每 phase wall/CPU、PROCESS RSS/资源。不是 NDU paid-J 全费用证明。

独立 reader 从保存 F32 原字构造 Fraction，计算每图／总体 MSE、按类汇总与相对 HOLD、MLP、ZERO、HALF 的差；负质量结果必须保留。成功门不是“CONTINUE 必须获益”，而是完整关系与预注册 split 容差成立。CONTINUE 对 whole28 的输出及最终 state 都检查 1e-6 界；是否实际成立尚待运行。

## 独立读取和来源

reader 不导入 Torch、模型或 producer；它逐字核原 checkpoint ZIP tensor storage 与三套已加载参数、完整形状／顺序／覆盖、权重 before/after、两层 carry、state→latent、phase before/after 输入输出及逐 Linear 维度。它不重执行神经模型，日志／hook 也不被当作独立执行证明；调用事实依赖受审源、原始 owned-child 生命周期和外层实际准入。

root 四 flags 只允许真实 root 签署。reader 为独立新进程，在 producer reaped exit0、两流完整、同 MF／plan／来源和完整档验证后，按已预批准的机械规则启动。明确不是未来人工 root 观察。READ_COLLECTED 消费完整 29 artifact，不再次运行数学或模型；外部 H/router/owned release 留给 root。

实际三份上传资产已独立全读，两片 private 拼成 4935850 B／4013e365… 原 ZIP，public 为 48668 B／48d7c001…。两档及内层 dataset 共 42 登记成员 CRC/SHA 全核，固定 8 图 pixels、labels、official indices 字节和顺序一致。FIXED_ASSET_BYTE_VERIFICATION.json 保留完整清单；没有 checkpoint 反序列化。

旧 163772 的完整 29 成员源码 ZIP 未恢复；新包不声称恢复了它。父执行正文与四依赖来自完整原读本／资产 ZIP，当前独立闭包由新 MF 固定。历史 ROG 路径不能当作当前 Colab inode。

## 分片、预算和生命周期

官方 CPU600 的 4 MiB FSIZE 从入口生效。五输入总上界 7147206 B<8 MiB；大 private ZIP 只在 BytesIO 内存拼接。producer 直接写 7 片、reader 4 片，每片≤3 MiB，空尾也真实保留；没有第三份完整 ZIP 工作文件。

每个 logical put 写前不可退款占位，片 fsync、body 全回读、journal fsync 后才登记，不能提前声称中央目录完整。raw 总帽 16/8 MiB、128/64 名；ZIP 高水位 20/12 MiB。ASCII 名≤160 B、无 ZIP64/extra/comment 时，格式上界分别 16827926 B、8413974 B，header 重写另受 requested-byte 帽。成功读取核固定片／连续偏移／whole SHA／成员 CRC／journal／index／单盘 EOCD/CD。不可捕获中止只能保证已有前缀，不把 partial 标为 full。

37.125 MiB／29 artifact 低于代码 40 MiB 和官方 96 MiB／32 件。所有原始结果仍保存，不靠截断或有损压缩。

owner 共享 bootstrap 起点，500 work＋60 close／560 absolute；child 各 120＋30／150，外部等待／drain 为 180＋5。close 屏蔽 ALRM/XCPU/TERM/XFSZ 后发布 min(previous,absolute,now+close)，hard handler 不续时；owned Popen 登记也在信号屏蔽段，child exec 前恢复 mask。IC-L01 修后硬钟保持至真正退出；SIGKILL／不可中断内核 I/O 不承诺完整尾部。

CPU hard120 与 AS hard16 GiB 保留给 child；owner soft768 MiB，producer12 GiB、reader768 MiB。单 CPU、nice15，Torch intra/inter1。没有 aggregate cgroup 配额承诺。云 runtime 先保观察再验 Python3.10–3.13／Torch2.1+／NumPy1或2／CPU F32／deterministic；无 pip 或网络修环境。五个框架文件前后观察不等于全部框架闭包，也不等于跨版本数值等价。

## 正式操作与本次核验边界

7 份 normal 均为新 task/root/key。固定 sunfo，官方 private-ml-cpu600-as16g-art96m-v1、timeout600、27 caller artifacts。安装完整 argv 是 -E -s -S -B -u -c 加原 installer；完整 stdin<1 MiB，源 ZIP<512 KiB。ROOT_PLAN 四 flags 和 approved 仍 false，future_actual null；busy/unknown 不得换 key重放。

第一次我方元数据脚本在 installer argv 处误把预期写成仅 [-c,code]，失败原文保留；全文核实际 normal 后修正检查器，不改 source。随后一次 exec-server 断连请求未创建进程；环境恢复后同一纯 metadata 检查完成 166 项，原成功工具回执也保存。均不是模型／候选执行或结果变化。

后续必须按实际官方 plan/execute/collect、原 H 请求与全流、平台输入 after-check 和仅本任务 owned release 做 root 准入。此源码 peer 没有填任何实际 PASS。
