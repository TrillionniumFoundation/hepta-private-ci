# 已完成：两个配置宿主的 Q24 原始整数分片

ROG 与 ai395 分别执行了同一固定头/特征的两半整数乘积。ROG 实际接收 ai395 的回执，合并未截断的原始和，加一次 bias，再向零除以 2^24。结果与旧原生 oracle 的 **20 个 case、260 个 action 分数完全一致**；40 个 value/uncertainty 分数全部为零。

本次关闭的是“这组冻结 Q24 仿射读出是否能在两个配置宿主上分片计算并正确汇合”的窄缺口。没有新训练、完整模型前向、Rust 重编译或生产 owner 调用。两个宿主由同一操作者授权；不同 machine-id 摘要证明观察到了不同操作系统身份，不是独立运营者或硬件远程证明。

## 固定输入与真实计算

输入来自 `hepta-private-ci@b8cc0561807c4c3e4e98cadd1871edd2a89d6843` 的五个 `hepta-parity` JSON。真实宽度是 512，分片按 `[0,256)` 与 `[256,512)` 完整覆盖。每个成功 worker 对 300 个 action/辅助输出各计算 256 项，共 **76,800 次整数乘加**。它不做局部截断，不加入 bias，不使用 oracle 数值产生 partial。

| 宿主/阶段 | 原运行身份 | 结果 |
| --- | --- | --- |
| ROG 左片 | `1a272f1bcbf-10ced-1667b` | 成功，20 case 回执已落盘 |
| ai395 右片首次 | `1a272f1c89f-10ced-1667c` | 计算后保存回执发生 EDQUOT，明确失败 |
| ai395 内存目录暂存尝试 | `1a272f2d565-10ced-16699` | 文件暂存发生 EDQUOT，明确失败 |
| ai395 右片标准输出发布 | `1a272f511db-10ced-166d5` | 成功，原计算模块保持不变，单独摘要的 exporter 将回执压缩后输出 |
| ROG 聚合 | `1a272f6e0c5-10ced-166fd` | 成功，260+40 分数一致，5 个拒绝检查通过 |

两次失败均在继续前取得了终态，不曾重放未知执行。逻辑 work request 始终为 `pft-q24-crosshost-20261214-b8cc-r1`，fixture、列划分和计算源未改变。各次物理 phase 的 idempotency key、请求摘要、状态及失败记录保存在 `transport.json`。不把失败后重复计算当作新增独立科学样本。

ai395 的最后一个阶段复用原 `qualify.py` 和已校验的输入，只替换回执发布函数。`export_receipt_stdout.py` 的摘要也写入回执并单独保留；这种回退不是静默改变计算源码。它避免为回执新建数据文件。原始回执 32,546 字节，压缩为 7,341 字节，运行日志的完整 stdout 为 10,342 字节。控制器取回这些字节，再通过 HeptaRuntime 文件接口写到 ROG；写入后的 SHA 与 ai395 输出一致。这是实际跨宿主的控制器转发，不是点对点网络带宽测量。

## 身份与数值约束

回执包含固定 source commit、工作请求、原生 request/cell、generation、encoder digest、原生 head digest、完整 feature/input digest、列索引、权重片、特征片及 bias 的摘要。原生 digest 编码直接取自固定 Rust 源码。

encoder 为旧原生 rehearsal 的 `isolated-head-{index}` 合成身份，generation=1；不能称作这次运行了生产 shared encoder。canonical head/feature 摘要支持数据关联，不是远端计算正确性的密码学证明。

聚合先验证版本、输入、头与列覆盖，再用 Python 任意精度整数汇合。最大完整原始累加量绝对值为 **271,797,270,175,250**，在原生 i128 范围内。每个输出只加一次 bias、只进行一次向零截断。完整未截断总和与最终分数保存在 `aggregate.json`。

## 逻辑拒绝重放

以下是拿实际成功回执在 ROG 聚合端作的损坏输入重放；没有声称在网络上发生了这些故障：

| 改动 | 拒绝原因 |
| --- | --- |
| 错误源码版本，重新计算外层 hash | `SOURCE_VERSION` |
| 重复左片 | `PARTITION_COVERAGE` |
| 缺失一片 | `PARTITION_COUNT` |
| worker 声称已加入 bias，重新计算外层 hash | `SLICE_OR_BIAS_BINDING` |
| 声称无 bias，却在原始和里额外加入 3 个 Q24 单位，重新计算 hash | `FROZEN_NATIVE_ORACLE_MISMATCH` |

最后一项依赖这组 fixture 的已知 oracle；不能由它推出对未知输出也能验证任意恶意 worker。现有 SHA 绑定本身不证明算术诚实。没有测试真实断网、跨运营者拜占庭参与、未发布片丢失或持续训练恢复。

## 实测时间与成本范围

| 项目 | 本次记录 |
| --- | ---: |
| ROG 左片计算及上下文/摘要绑定 | 26.300366 ms |
| ai395 成功右片计算及上下文/摘要绑定 | 19.230098 ms |
| ROG 正常聚合及验证 | 38.825885 ms |
| ROG 聚合、校验及全部逻辑拒绝重放 | 49.368478 ms |
| ai395 完整 stdout 读取 RPC | 3,682 ms |
| 将右片 32,546 字节写到 ROG 的 RPC | 3,074 ms |
| 从首次启动到观察聚合结果的编排 wall time | 352,646 ms |

计算行包含 Python 整数运算、原生上下文构造和摘要计算，不是仅测内核循环。两条 worker 起始任务并发；不能把它们的时间简单相加当作实际关键路径。RPC wall time 包含工具/控制器与连接开销，不是裸网络 RTT。最后一行还含 fixture 下载、两次明确的磁盘配额失败、回退处理、模型推理之外的人工/工具间隔和轮询；不能称为纯网络执行延迟。

这是每宿主一次成功回执的功能资格检查，没有统计性能样本，不主张分片更快。相对于几十毫秒算术，这次工具传输成本显著，尚不能支持细粒度去中心化训练效率主张。

## 证据文件与复核

- `qualify.py`：实际算术、绑定、聚合及逻辑拒绝检查。
- `export_receipt_stdout.py`：ai395 配额失败后的公开输出发布器，计算路径沿用 `qualify.py`。
- `receipt_left.json`、`receipt_right.json`：原样收集的两个成功回执；大整数保持十进制字符串。
- `aggregate.json`：ROG 实际生成的完整聚合结果。
- `transport.json`：实际 job 状态、失败、RPC 和范围限制。
- `source_manifest.json`：输入与相关原生源的固定身份。
- `verify_collected.py`：离线复核已收集字节，不再调用宿主或模型。

离线复核使用现有固定 fixture 目录：

```bash
python3 -B verify_collected.py --fixtures /path/to/qualification/pft-anchored-head-20261210/continuation/hepta-parity
```

如果移入当前 single-input qualification 的相邻目录，亦可传入其同字节 `fixtures` 目录。验证器逐一核对五个完整文件 SHA，拒绝替代输入。完整输入出处是[固定 GitHub 目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/b8cc0561807c4c3e4e98cadd1871edd2a89d6843/qualification/pft-anchored-head-20261210/continuation/hepta-parity)。
