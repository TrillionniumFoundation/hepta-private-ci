# GPU V2 独立源码审查：HOLD

## 结论与精确来源

本审查只绑定 `runtime_hia_colab_encoder_execution_v1/source_v2` 的 40 个冻结成员，SOURCE_MANIFEST 为 `9523c767d9f458395a95c593a81cc69bd346f501339bc3d55ff52b7cffdfd832`。完整来源包为 533386 B / `6c75a583b34f37be21aec9b879381bb014fd77f0bb4d9748a90fa61d8bef4f4a`；正式 HANDOFF_V2 为 7125 B / `bab1066e4906626f16e3ac67efda6d83455fc3074a8d8974b32cf051c20dfc50`。旧 source/005bf52d 仅是历史参照。

结论为 **HOLD**：存在一处与已保存真实环境直接冲突的解释器身份门，作者已确认并准备另版修订。另有记录器耐久性用语与实际目录同步范围不一致，以及外层 wall 预算尾部不足的边界。122 项独立身份/结构检查全部通过，不代表上述语义问题通过。当前没有导入候选、运行 pure10、安装 release、启动云作业、获取模型、执行前向、读取目标或改 Git。

## B01：实际入口别名与解析后二进制身份混淆

`protocol/gpu_protocol_extra.py:161` 用 `sys.executable` 启动 preparation；`protocol/gpu_prepare.py:186` 将当时 `sys.executable` 原字写入返回。后置 `gpu_protocol_extra.py:141` 却只接受字符串 `/usr/bin/python3.13`。

现成 GPU_ENVIRONMENT.original.json（1814 B / `7d0cc407a0c1aa3c349ef02574d4e550951fd6379f193749492ce38002237555`）记录真实入口 `/usr/bin/python3`，解析后才是 `/usr/bin/python3.13`，6536120 B / `dc9c6efba6e3583b8a2570140928b5278d8d39858dfcfe3792ca39daba7e045f`。沿这条已观察入口运行，preparation 即使已下载并验完全部 15 项资产，仍会在后置字符串门失败。

最小修复应在任何新 asset GET 前分别保存并核验：真实 `sys.executable`、解析路径、解析文件 bytes/SHA 与冻结环境锁。后置门应消费这组真实身份，不能改写原返回的入口别名，也不能把未知环境预填成成功。作者已经确认此问题；本收据不预先批准尚未冻结的新修订。

## C02：文件 fsync/readback 与命名空间崩溃耐久性应区分

`science/gpu_io.py:65–82` 对新文件 create-only 写入、file fsync、完整读回；`gpu_returns.py:87` 随后置 `durable=True`，close 也走相同 write。该路径没有对新 `values/records` 目录项及其父目录作 fsync。因而已完成进程中的逐字读回成立，但不能据此宣称突然掉电后的目录项及 ACK 仍一定存续。新格式也没有继承旧 group recorder 的实际 pure10 资格；本片 pure10 尚未执行。

这是明确的合同范围差异，不是“正常完成必败”的断言。若 durable 仅指当前文件 fd 已同步且读回，应在合同明示；若要保留完整崩溃耐久 ACK 语义，应在新修订补足目录同步与失败不 ACK 的边界。已有完整归档独立读回成功仍是另一个可验证事实，不应混同。

## C03：normal 尾部可能先于 wrapper 收尾到期

当前 NORMAL_EXECUTE 模板总 wall 为 1800 s；owned_gpu_cli 的 submit 上限 90 s、run 上限 1740 s，再加本地解析、终止宽限与保存工作，可以超过 1800 s。此时外层可在 wrapper 保全尾部前停止，而云端状态仍需按同一 job 恢复。这个上界计算不说明实际一定超时，也不授权自行扩大预算、换 key、重发科学或把 UNKNOWN 记作失败/成功。建议发布时明确这是一个剩余的收尾风险，由 root 决定是否在新版本调整总预算算式。

## 已核的接线与边界

1. 新 owned GPU 路由绑定既有 qiqian provision key、endpoint/kernel/client session 与 profile fingerprint；所读新分支不执行重新分配、重启或换账户。旧 15 registry 条目保留，新条目使总数为 16；新 job/control 闭包分别 22/27 个模块。安装器在固定旧配置全 SHA、锁与重检下 create-only 物化新 release，再原子发布 map，并保留原观察路径。旧 profile、凭据、ledger 不被本候选更新。实际安装仍未发生。
2. 单体模型 1488915288 B、15 项合计 1525810627 B，固定原 revision/URL/最终 SHA；新输入文件门为 2 GiB，科学输出仍受 128 MiB 总门与每流 8 MiB 门约束。下载保留 partial 和请求/异常返回，没有 HTTP 错误换入口或自动重试的分支。原完整 URL/HTTP 头可能含临时 CDN query，作为私有原件保留；公开时如需脱敏，应另作绑定原 SHA 的投影，不能把投影称原字原件。
3. preparation/science 分进程，资源合同区分资产下载、实际 GPU 工作及发布尾部。leader RSS 与 torch allocator fraction 是限定观测/配额，不等于 cgroup 全进程 RSS 或整卡硬隔离。固定 wall/CPU 上限不保证完成。
4. 完整环境身份与 10 个 transformers 源须实际观测后才冻结；不能用旧 CPU 39 包锁冒充新 GPU 锁。当前 metadata job `63c872ab-21f3-4adf-9469-4df99c05f9e7` 仍为 UNKNOWN；本审查没有重新观察它，也不把其普通通道错误推成科学结论。
5. 七个固定视频的 TIAV 共 28 次新 encoder forward；每项 processor/input_to_cuda/model_forward/pooling 四阶段，总 112 个具名调用。请求、intent、返回三份各保存，加 28 个 F32 快照及 8 个辅助记录，总 372 条。语言/视觉/音频 tower 数为 28/14/7；每输出 F32LE[2,768]、6144 B。沿用原 attention-mask mean pooling 与 L2 处理语义，不声称 GPU 和 CPU 逐词等值。
6. 输入仅来自经过准入的公开 observed/manifest/checkpoint 身份。原 observed bytes 的 canonical codec.decode 属本地公开输入解码，不是新媒体获取/selector/目标读取。入口与成功消费器均没有读取目标的许可。
7. 新 ReturnStore 保留原 float64 字、4096 bit 整数、tuple/list 区分、字典顺序与 bytes CAS；异常留下 failed/pending，不能宣称完整 ACK。消费者逐图核全值、原 content、372 顺序、112 三件组、28 输出 payload 与原闭包，不以小摘要代替完整返回。
8. 正式 `admit_encoder.py` 绑定 `05c8674a06769667938344e6d59f533898e6661c0255ebc0713b8cf2ccb44649`。V2 唯一源变化是逐图全核后释放大 request/return 展开值，只留小索引；原档案、类型、字与成功门未被缩减。消费者仍需真实完整 normal 两流、source before/after、独立完整 ZIP SHA/CRC/EOF 和 cloud/phase 成功，不能只凭 provider 状态或 admission template 授权。

## 审阅覆盖与未执行范围

READ_LIST.json 给出 40 个成员全 SHA 与语义阅读范围。所有新 preparation/science/consumer/installer/builder 源、五份 overlay patch 及新协议完整读取。`hepta_colab.py` 仅完整读取列出的新入口/调用路径与全部差分，`remote_runner.py` 未重新语义阅读旧 189–455 行；其余继承部分按完整原字身份检查。不能把这次限定 peer 表述为整个旧云控制器所有分支重新通过。

额外全文读取原 release_dispatcher、旧 CPU encode 调用与实际 GPU 环境/owned 绑定。独立脚本仅做 JSON/源身份、AST 字面量与计数核对；27 个 Python 语法树没有被 import。最终仍需修订后的源审阅、原 UNKNOWN 的正式恢复、实际新环境锁、pure10、批准安装、七个公开窗口全成功，以及唯一 GPU 运行/完整读回。以上待做项没有在本报告中预填成功。
