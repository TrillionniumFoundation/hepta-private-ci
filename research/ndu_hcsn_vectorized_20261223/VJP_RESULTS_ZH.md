# 批量 Hepta phase VJP：第二次完整资格与独立数组核验

## 结论与本次增量

冻结的批量 VJP 在 Colab 上完成一次独立标识的第二次资格运行，生产者与
root 对完整原始数组的首次独立审阅均通过。反向接口将实际 forward trace 的
两层终端、margin 和 channel cotangent 传回初态、外部输入及合法 body 参数。
完整归档、全部失败检查记录与独立核验原文已经发布。

这关闭了本固定 profile 的批量反向数值接口与证据保全子项。它为
adapter→Hepta phase→生成头的真实 Torch 接入提供前置依据；Torch 资格、
自然媒体训练及完整训练性能仍分别验收。本次没有执行性能 benchmark。

## 精确来源与执行身份

| 项目 | 固定身份 |
| --- | --- |
| 16 文件科学闭包 | `77edeaf235a9b55945ba211c856de9d51f74cc8cb16c05f6e19c5f9ae98e109e` |
| 科学源码提交 | `4c5e6a019a6f7e28876f9e12126da1a70f34e5ed` |
| 资格协议 | `a74972e0556986e6eade8e7977b5791b8df554296049fecddd257247282d2900` |
| 已发布云端入口提交 | `35e905834ac0fe01bcfb7f5190f0c66b7b87d00b` |
| 实际入口 | 93,059 字节，`9eb2f578f393ff58169d4e2248bfce6e5bbe86bdeadf5ac45ee22ee352699262` |
| 请求 | `hcsn-vjp-revalidation2-54bd-9eb2f578-v1` |
| 完整证据提交 | `1e9ec120ddf047d5be10d765e5be87a7940b1b36` |
| 外层原 ZIP | 25,365,778 字节，`9b0ea5e49271ecfbcb87af707a4e17db9a6b0fa5a5a033a502f25dcc7dce18fe` |
| 内层科学原 ZIP | 25,308,006 字节，`58672b12628f39d28676b28ec5c80a344688651572a5da904b29d1a00a8d97e2` |
| 独立核验原 JSON | 401,122 字节，`176eeb5a892130a5627bf5fa2c76774df68fff2a0ef005cfefce344726d7205c` |

第一次本地运行曾观察到生产者 PASS，但原 ZIP 在共享执行环境替换时丢失，
root 未完成该次独立数组核验。保留的
[首次丢失见证](evidence/first_run_lost/FIRST_RUN_TOOL_WITNESS.json)
明确是工具消息的重建记录。第二次不是第一次原件的恢复，也没有用第二次结果改写
第一次的证据状态。两次科学文件、原始输入、checkpoint、目标与阈值相同；第二次
使用单独请求，科学提交次数为一。

## 覆盖与结果

| 检查组 | 完整覆盖 |
| --- | --- |
| 实际 kernel | 12 个原 checkpoint × K=0/1/4/8，共 48 组 |
| 合成边界 kernel | 4 个合法 body × K=0/1/4/64，共 16 组 |
| 完整 encoder/body/head 桥接 | 48 组 |
| 结构一致性 | 12 个模型、84 次数组比较 |
| 非法配置与不变性语义 | 保留 252 项原执行拒绝记录 |
| 有限差分 | 204 个预定方向、816 个独立目标值重算 |
| 无损原数组 | 1,901 个逻辑 case、7,569 个去重对象、47,663,000 字节重构结果 |

逻辑 case 与去重对象是存储／资格覆盖数量，不是独立数据样本或训练重复次数。
独立读取器对全部 CAS/XOR 数组恢复 dtype、shape 与原始 word，再核对来源、
12 个 checkpoint、行与时间组合、每行参数梯度求和，以及全部固定比较。

| 比较 | 最大绝对误差 | 最大已用容差比例 |
| --- | ---: | ---: |
| 同一候选 trace 的参考 VJP 与批量 VJP | 7.105427357601002e−15 | 6.97142412049992e−5 |
| 原标量 forward trace 的参考 VJP 与批量 VJP | 7.105427357601002e−15 | 1.862630565014068e−5 |
| 完整桥接梯度 | 8.326672684688674e−17 | 3.8396897940374267e−7 |

两档中心差分的最大 scaled error 为 `1.262532382316213e−10`，
Richardson 的最大 scaled error 为 `4.9485855245031286e−11`，
分别低于预定的 `2e−6` 与 `5e−7`。科学阈值没有因结果修改。
读取器先由保留 latent 与 cotangent 独立核对目标点积，再使用已核原始 F64 scalar
重算差分，避免把跨环境求和末位差除以小步长而产生新的重构误差。

独立核验没有重演物理轨迹、VJP、small-series 分支的物理判定、拒绝／不变性操作
或计时。保存的分支标签一致性与结构数组算术已经检查；实际运行操作的记录与
独立数组计算在原报告中分开列明。

## 环境、计时与保全

实际 Colab 环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0。
两个观察到的 BLAS pool 均为一线程，CPU 报告 Intel Xeon 2.20 GHz、两个逻辑核。
外层入口记录的 runner 墙钟为 `48.645790193` 秒，最终总计时器为
`50.904569616` 秒。这些是资格执行与归档成本，不是同硬件匹配的吞吐比较。
Torch 2.14.1+cpu 在本次仅检查安装元数据和 module spec，没有导入或运行 Torch。

四个声明产物合计 25,371,858 字节，低于 32 MiB 合同。普通 collect 之前已核对
停止终态、status、完整 manifest 与全部原件，并将原 ZIP 及第二份镜像落到拥有的
持久主机。普通 collect 完成后，共三份外层原件逐字节身份一致，运行时释放次数为一。

下载到本工作区时，最初 16 路读取触发 helper 非 JSON 错误；第一份完整错误响应
没有被原解析器保存，这个限制保留在
[传输回执](evidence/cloud_revalidation2/TRANSFER_RECEIPT.json)。随后按相同文件版本
以 8 路补取未留存块，388 个块与最终完整 ZIP 的长度和 SHA 全部通过。
该恢复只重读不可变传输块，没有重跑科学计算。

## 公开原件与复核

[完整证据目录](evidence/cloud_revalidation2/) 含三份精确 ZIP 字节分块、
`ARCHIVE_PARTS.json`、数值摘要、执行／收件／传输记录及独立核验原文的无损容器。
独立核验 JSON 的 ZIP 容器是发布时新建的包装；其中原 JSON 字节未修改，
不能把包装创建时间当作科学核验时间。

从仓库根目录合并外层原件：

```bash
python3 research/ndu_hcsn_vectorized_20261223/reassemble_archive.py \
  --parts-dir research/ndu_hcsn_vectorized_20261223/evidence/cloud_revalidation2 \
  --output /absolute/path/vectorized_vjp_results.zip
```

核对外层 SHA 后取出 `scientific_results.zip`，使用已发布的
`audit_vjp_artifact.py` 与两份固定原始输入 ZIP 即可重做数组审阅。
完整参数见读取器帮助；执行输出应写到新位置，原证据不覆盖。

## 下一步与剩余条件

Torch 科学资格的 22 文件闭包和独立读取器已在结果出现前固定。
接下来验证实际 F32/F64 cast、保存 trace、初值和 24 个 body 梯度，以及 Torch
版本计数、固定 body 反向和非法输入行为。其通过后才接已核对的自然媒体 bank，
用真实序列化输出的 NDU 接受条件验证训练更新。

完整反向或训练性能仍待匹配测量。此前 batch32/128 forward 的提速不能直接
外推到 backward、optimizer、codec、完整输出树或端到端训练。
