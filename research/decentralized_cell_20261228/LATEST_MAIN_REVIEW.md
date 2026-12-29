# 收尾主线增量审查

审查日期：2026-12-28（America/New_York）。本轮 Rust 实现与测试的初始基线为
`6f9c1d5adba582098378573a56cee66a112c15ec`。收尾回读的最新主线为
`fd0b26709f6119c099601dc180fff146183c3639`，提交时间为
2026-12-28 21:35:48 America/New_York。

## 主线合并范围

相对初始基线，最新主线增加 5 个提交，变动 40 个文件：37 个新增、3 个修改，
没有删除。全部位于 `research/hcsn_rollover_review_20261228/` 和
`tools/hcsn/`；与本轮交付路径无重叠，未修改 Rust crate、依赖、工具链或
AGENTS 指令。完整提交与路径对象身份保存在
[inventory/latest_main_delta.json](inventory/latest_main_delta.json)。

将这一主线快照合入本轮研究分支时保留双方内容。没有将本轮研究合入 main。
最终 7 个 Rust 文件与已经运行 17 项定向测试的字节相同；新增上游研究没有被
计入本轮新执行的模型拟合、云任务或测试数量。

## HAR：局部直接更新已出现质量与成本的实际权衡

上游 [HAR_RESULT_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd0b26709f6119c099601dc180fff146183c3639/research/hcsn_rollover_review_20261228/HAR_RESULT_ZH.md)
回收了原 pocket4 任务的全部 21 次拟合：7 个方法、各 3 次 run，suite
总墙钟 811.936443 秒。上游新增独立 NumPy 程序对保存文件做了 458 项一致性检查。
本轮读取源码、报告与结果身份，没有重新执行这些拟合或将这 458 项记作本轮测试。

任务为 UCI HAR 原始惯性信号：9 通道、128 时点、6 类；训练/验证/测试
5,646 / 1,706 / 2,947 窗口，对应 16 / 5 / 9 个互不重叠的 subject。
实际硬件为 pocket4 的 AMD Radeon 890M，Torch 使用 HIP；不是 NVIDIA 或 Colab。

| 方法 | 平均测试准确率 | 完整拟合子进程中位耗时 |
|---|---:|---:|
| HCSN 全模型 BP | 87.6485% | 112.9600 s |
| GRU | 87.7616% | 39.6110 s |
| Transformer | 86.5400% | 36.8572 s |
| LIF surrogate BP | 84.3117% | 54.5885 s |
| HCSN 冻结主体 + ridge | 84.3909% | 6.6309 s |
| HCSN 冻结主体 + AdamW head | 73.5098% | 8.6859 s |
| 输入统计 + ridge | 75.3648% | 2.4697 s |

这些耗时包括启动、数据/特征处理、学习候选、验证和 checkpoint I/O；最终 test
另计。它们是各自质量点的完整拟合成本，不是同质量 time-to-target。

全模型 HCSN 比冻结主体 ridge 高 3.2576 个百分点；其拟合耗时约为 GRU 的
2.85 倍、Transformer 的 3.06 倍。冻结主体 ridge 与 AdamW head 使用不同损失
（平方 one-hot 与交叉熵），不能把差异全部归因于求解算法。确定性 ridge 重复
没有产生独立表示，也不能增加统计样本量。本结果支持继续研究局部解析更新与
表征学习的分工，没有证明整模型训练优势、语言基础模型能力或开放工具行动能力。

## Colab 入口与 HIA 服务边界

上游 [RUNTIME_AND_HIA_ZH.md](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd0b26709f6119c099601dc180fff146183c3639/research/hcsn_rollover_review_20261228/RUNTIME_AND_HIA_ZH.md)
记录：Colab/Kaggle 由 ROG 上安装的 `hepta-compute` 路由，不以独立 SSH
host alias 出现。只检查 host list 不能据此判断云端不可用。该次 readiness
记录有 3 个 Colab 账号 ready；Kaggle 为 HTTP_ERROR / not ready，错误不足以
确定根因。后续冻结 oracle 的单次 Colab CPU 提交成功回收，初次 UNKNOWN 使用
原 request ID 恢复，产物保留后释放任务拥有的 runtime。

本轮新数值实验在本地 Python 运行，真实 Rust 验证在 HeptaRuntime desktop
隔离目录运行。上述 Colab 是本轮审阅的最新上游证据，没有计为本轮新提交云任务。

当前服务发现的 profile 为 `hepta.hia.program.direct-linux-x86_64.v1`，
发布整数、布尔、缓冲区和所有权操作；没有发布 F32/F64 算术、exp/log/erf
或矩阵指令。这是指定服务 profile 的边界，不代表其他 backend 或 HIA 语言
不可能具备这些能力。F64 位型运输与校验也不等于浮点乘加。

该发现将本轮 HIA 后续验收具体化为：先核对实际 backend 能力，再实现同合同
的有界定点统计/编辑核或取得浮点后端；验证候选、舍入、残差和端到端使用，
之后比较完整成本。不能把当前 Rust solver 标记成 HIA native。

## 顺序保护编辑的准入修复

最新 [sequential_preserved_edit README](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/fd0b26709f6119c099601dc180fff146183c3639/tools/hcsn/sequential_preserved_edit_20261227/README.md)
要求接纳本 editor 实际签发的候选、原始不变权重和原信任半径，并独立重算
更新范数；候选 diagnostics 不能覆盖半径。pending proposal 默认上限 32，
接纳成功后清空。其目标仍是既有 moving implicit cell 的已知目标逆解，
不能从这个局部逆解推出任意标签下的隐状态学习。

这与本轮从真实 source CellHead 提取 prior、绑定来源和原预算的方向一致，
但两者作用对象、目标和数值语义不同，分别保留。上游 transaction 在进程内原子，
没有被解释为持久化生产采用；本轮候选桥同样仍需真实 owner 认证、独立评价、
持久化采用和下一次普通使用。

