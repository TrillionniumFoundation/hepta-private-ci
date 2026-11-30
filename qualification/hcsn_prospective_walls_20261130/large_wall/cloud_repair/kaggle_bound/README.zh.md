# 具名 Kaggle 数据输入与原统一调度器

本目录将单一 `hcsn-037661-kaggle-long-wall-3seed-v1` 请求绑定到已验证的公开输入 `rohitgr/wikitext`。保留原训练程序的原始 SHA `ec58b26db07477ca6269000aad82068e77f0bf4c32b75edcd81053605af776cb`，由固定前导程序绑定 Kaggle 版本 1 的外部证据和三个规范化 UTF-8 流散列，再得到正式源 `8638b1bc9e8d0225f818c1ea7bfbed1e7f40898a1c7ff6eca8cbc9ca39053660`。Kaggle 此处接收 owner/slug 字符串；没有服务端数字版本 ACK 时，只报告磁盘三份原文件与指定版本的内容验证。前导源码会在训练框架导入之前定位挂载、重算三份规范化 SHA。其内的原始训练程序还独立检查三个原文件的原始 SHA 和长度。[训练协议](../../scale/PROTOCOL.zh.md) · [三份输入的外部字节身份](../../scale/kaggle-input.json)

`route.py` 完整复用已安装的 `hepta_compute_adoption.Router` 的官方计划、原始来源快照、SQLite 交易、请求锁、账号操作锁、云端先记录后执行、确认单元和归档。它在实验源的快照内写入数据意图，并且只对这个请求的 `batch submit` 将 `--dataset-source rohitgr/wikitext` 加到原有参数。在原生绑定回报及后续状态中，实际私有、禁网、来源哈希、NvidiaTeslaT4、超时和完整数据挂载向量必须同时等于预期；对照原生的 canonical JSON `input_digest`。此前失败的 600 秒 Colab 是独立请求。Kaggle 本次训练包为六臂、三种子，所用公开官方训练批次和端点见训练协议。

正式入口仅允许 ROG、指定的隔离 Python 解释器、固定发行代码及完整发行清单散列。研究扩展单独保存，已安装的启动器、原始路由、其他作业和数据库定义均未修改。原计划及标准 `inspect` / `collect` 可识别同一源和原生身份。提交只由已冻结的此扩展推进；标准执行器对挂载选项没有认识。即使意外使用普通执行入口，将因数据集缺失在训练前失败；同一原生请求身份仍不会自动重投。`hepta_compute_base` 以真实资格评估选择账号，具体副作用持有互斥锁。不同请求在相同账号下可以存在各自的持久历史计划。

离线试验在真实部署源码的单独临时根、正式储存与锁上使用一个模拟供应商，完全避免云请求。完整二进制经过标准 `inspect` 及 `collect` 验 SHA，重复 execute 及首次响应丢失都只产生一次模拟派发，伪造挂载声明被拒绝。另一进程持有相同账号锁时操作被阻止，另一账号独立可用。离线测试不证明云端已分配设备或接收数据。[隔离验证代码](offline.py) · [原始验证结论](offline.json) · [冻结程序](frozen_workload.py)

Kaggle 工具在实际受理后把固定 GPU 容器镜像的 SHA256 和 `docker_image_pinning_type=original` 也纳入原生意图。最初的模拟供应商只返回基本 11 个字段，故提交后本地校验一度拒收。读取同一原生 key 的固定 notebook 版本以及受控安装中 `kaggle_create_only.py` 的镜像策略，重算全部 13 个字段后与原生摘要逐位一致。真实供应商只受理过一次，正式 stock inspect 将原副作用标为已确认。修订后的隔离用例还在 ROG 上对照该固定版本的真实原生意图重放。云队列接收、设备运行以及训练成功须分别查证。[一次受理和原版本](provider-acceptance.json) · [ROG 上的完整摘要与再验证](offline.json)
