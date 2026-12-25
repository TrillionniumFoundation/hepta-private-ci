# V84：完整 3,072 项原生编辑与逆工件实际完成

本次使用实际通过 V83 描述符资格的隔离二进制，按已冻结协议完成一次原生生命周期。原 controller `1a29c88256d-d253-8746` 权威 `succeeded / exit 0`，stdout 214 B、stderr 0，完整且耐久。原生服务正常退出，未发送强制信号。

## 实际效果

唯一成员为现有 `model.scorer.1.A`，形状 `[4,768]`，本次覆盖完整 3,072 个 F32 元素。实际调用为 1 inspect、1 patch、2 status、1 restore。参数发布保持单一工件，不拆分绕过累计上限。12,151 个字节发生变化；其余五个 tensor、safetensors 头和原输入完整保留。

| 对象 | 完整 SHA-256 |
|---|---|
| 原 rank4 基线，16,364 B | `4b519b1bd8c4939810ddf75eab341f0b9c61fcd990d5723762143db22599b306` |
| 实际候选工件，16,364 B | `d13f61703f6af88312a105deddfde56c802376fa4ff02e3f7b2366a8704ae8ae` |
| 实际逆工件，16,364 B | `4b519b1bd8c4939810ddf75eab341f0b9c61fcd990d5723762143db22599b306` |
| 原始 RESULT.json，3,687 B | `034a02f99989afedcf26d125e7cd281f0e7edebe20844b9ccdd6cbb734cf8b79` |

冻结客户端逐字核对了实际候选和逆工件，同时核对完整原生 manifest、intent、outcome 和正式 status 的原请求绑定。证据取回后又独立核对完整文件、manifest / owner 原件摘要，以及正向候选等于冻结 V80 候选、逆工件等于原 rank4 基线。

这关闭的是隔离工件的完整 3,072 项编辑/恢复功能。此范围没有 live incumbent 指针，因此未发生生产模型切换或在线回滚。逆工件是新的不可变工件，实际候选也完整保留。

## 科学状态保持分离

存储因子差平方采用正式原生精确 F32 整数检查；客户端另按冻结协议计算 3,072 项存储差平方作为对照。客户端 CPU 为 638,422,158 ns，wall 为 5,509,293,077 ns；此计时不包括此前构建、远程控制与证据下载成本。

本次没有重新求解候选、没有模型前向、梯度训练或 HIA evaluate；没有重新计算有效 BA 父中心预算。V80 外部预算/响应结果只作为已有来源，未提升成原生科学 owner。结果继续是 `quality_qualified=false`、`production_eligible=false`，拒绝理由为缺少原生科学 owner 资格与生产采用范围。

## 完整原件与历史

只读导出 controller `1a29c89f286-d253-877e` 权威 exit 0；导出未运行 native / HIA、未写原 scope。75 件原件共 5,277,034 B，已完整取回并逐文件 size / SHA 校验；ZIP 16 个版本绑定分页、完整 CRC 均通过。包为 1,028,309 B / `ae610024229352235d09d88085853e454c3dfcb22c5beab5eea421ad94f3671a`。

导出 stdout 的 `source_bytes=4,929,043` 只计原 scope；完整 5,277,034 B 另包含 8 件编译源原件。两个数字作用域不同，均按原值保留。

原 V80 审计名称失败和 V82 descriptor 失败没有改写或重放；V77 / V81 / V83 资格分别保留。旧配置及七份构建/失败历史在运行前后核对一致。完整证据位于 `actual_retention/retained/`，私有 ZIP 保持本地，不因 Library 容量不足而重复上传。下一步 HIA owner / 实际测量字接合在独立源码范围准备，不能用本次 Rust 工件功能成功代替 HIA 规划或端到端 NDU 收益。
