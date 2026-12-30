# 三个固定样本的私有前向输入准备

本包记录一次已完成的有界私有导出，状态为 PASS_PRIVATE_EXPORT_ONLY。它为后续独立 CPU 完整前向提供原始输入及权重身份，不是一次模型实验，也没有产生新的质量候选。

## 实际完成

| 项目 | 结果 |
|---|---:|
| 固定 measurement index | 0、15、31 |
| 原始样本数 | 3 |
| 压缩包字节数 | 601613 |
| 未压缩成员总字节数 | 2093369 |
| 文件数（含私有 manifest） | 152 |
| 原 job 固定的 runtime Python 源文件数 | 114 |
| Torch 导入 / tokenizer 执行 / model 或 encoder 前向 | 全部 0 |
| 新候选 / 新观测 / 生产写入 | 全部 0 |
| self cgroup 内存上限 | 536870912 字节（512 MiB） |
| self cgroup 内存峰值 | 65253376 字节 |
| 进程 RSS 峰值 | 60530688 字节 |
| memory.max / OOM / OOM kill 事件 | 全部 0 |

导出源、协议和公开回执的 SHA 分别为 c917173b3de8a939e4b2169a861be4880c970028907c5e5ce9815d4fc1f8126a、6d415924eb5cbdd3a024500ea9f3046ad3f05c58e6a40f20d9b46b7105c35c25、694f080de152083e56ce3ab897115d10e9f31fb96559c2e21195baeafbabd382。

持久进程 1a2c520b53d-49c7-1ce34 实际 exit 0，stdout 完整持久化且未截断，stderr 为 0 字节。执行身份、请求摘要和原始终态字段保存在 EXECUTION.public.json。协议预声明一个 CPU、nice 15、60 秒；导出结果直接记录并检查的是上述实际 self cgroup 内存限制与峰值，不能把未记录的 CPU 计量编造成实测。

## 私有内容与身份保留

私有压缩包 SHA 为 34c39d8f2938fb30c18a611e7a9746362f523323c666c70c1de04871425d494b。其内 PRIVATE_MANIFEST.json 为 27819 字节，SHA 为 2d2abe3a14d8017cff577782dec0be668b3b8caa669bea103c26a001e87e2c63。归档独立文件信息再次确认完整 SHA、601613 字节及 0600 权限。

包内包含三个原训练行及重建 RAW 状态、question、label、row/price input 身份，指定三行的原 h1、父/child h3 和 logits、marker mask，以及 parent、child 和四个既定 full-parent 实验候选。四候选固定为保护开/关的直接解与 normalized-SGD 平方损失 seed 0；没有结果后改选 seed。候选逐个验证原完整 SHA，并要求相对 child 只改原 A3 字节区段。parent 无 ACT adapter 的事实保留。

原训练集文件经固定 SHA 读取，以执行原纯函数选取三行；完整训练集没有复制进包。样本 JSON 保留原字典插入顺序，同时保存原 serialize_state 函数生成的精确文本与 UTF-8 摘要。规范 JSON 身份摘要不能替代影响 token 序列的原文本顺序。

包内还有原 job 固定的 runtime Python 源、确切 common.py、必要的小型 base manifest/config 以及旧绑定回执。源码文件被复制不等于执行；本导出仅调用原行/状态相关纯函数及抽取的 serialize_state。没有构造 tokenizer、导入 Torch、调用模型或 trainer。644 MB base、34 MB tokenizer.json、完整数据集、其他原始样本、服务配置、凭据和 ledger 均不在导出内容中。

公开 EXPORT.public.json 列出私有成员名称、长度和摘要，没有原始样本、权重或隐藏表示内容。私有归档保存在隔离任务目录，不进入 Git；公开包不包含该归档或私有 manifest 的原始内容。导出脚本本身没有执行网络传输；另一个单独授权的 H 私有传输及完整前向应由对应交付包举证。

## 科学边界

这三个样本来自既有 32 条历史 TRAIN 和选择暴露面板，不是新行情或独立 holdout。导出成功只证明固定小输入可以按身份整理给后续前向，不能证明 encoder、ACT、保护条件、分类泛化或 NDU 收益通过。后续程序必须独立核对归档身份、原始代码及模型字节，并保留实际执行结果；本导出不扩大任何生产准入。

## 公开文件

- export_private_forward_payload.py：已执行源。
- PROTOCOL.declared.public.json：执行前冻结的输入与资源约束。
- EXPORT.public.json：实际原始公开导出结果，字节保持不变。
- EXECUTION.public.json：去除远端私有路径的持久终态及独立文件摘要回执。
- FILE_MANIFEST.public.json：本公开包各文件字节数和 SHA；不把自身递归纳入。
