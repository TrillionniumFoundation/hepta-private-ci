# R17 云端执行与证据身份

本轮通过 HeptaRuntime 的现有 `hepta-compute` 路由器，实际在 Kaggle CPU 上
完成精确证书比较和电路耦合验证。下表两项均已完成产物回收；它们不是计划、
占位 notebook 或定时续研任务。2026-12-14 为本轮标识；收据内保留原始 UTC 时间。

| 实验 | 稳定 request ID | 子进程 CPU | 整体 wall | 已完成内容 |
| --- | --- | ---: | ---: | --- |
| Fast | `cell-r17-fast-f14e-20261214-v1` | 303.037403 s | 303.881458 s | 8 次完整语义重放、24 次计时 |
| Circuit | `cell-r17-circuit-f14e-20261214-v1` | 11.505251 s | 11.622898 s | 冻结验证与独立审计的逐字节复核 |

两项均由路由器记录 `COLLECTED`、`compute_succeeded=true`、提供方 `COMPLETE`，
身份核验成功，声明产物无缺失，日志完整。实际路由器版本为
`0.1.6-live-capacity+private-inputs-review-v2+exact-mount-layout-v1+adoption-v1`。
Python 3.13.18，Linux x86_64，4 个可见 CPU。数值实验在一个数值线程下执行。
没有使用 GPU，也没有把 CPU 时间写成 GPU 训练时间。

## 收据与计算结果

- [Fast 路由收据](fast/router-receipt.json)、[执行收据](fast/fast_execution.json)。
- [Circuit 路由收据](circuit/router-receipt.json)、[执行收据](circuit/cloud_execution.json)。
- Circuit 的 [验证结果](circuit/cloud_verified.json) 与 [独立审计](circuit/cloud_audited.json)
  分别逐字节等于此前冻结的结果，没有改写期望来使云端通过。
- Fast 的全部 39 个回收文件保存在 [fast/results](../fast/results/)，其中含完整
  run 顺序、成本分解、拒绝、源码散列和逐次 NPZ。不同路径内容相同时 Git 自然复用
  同一 blob；这里保留的是各次执行所声明的产物路径。

| 对象 | SHA-256 |
| --- | --- |
| Fast 原始离线包 | `afbbdfabb80eabc8662756dc35518e4766ad1a2c495440e55e6e8ec1ea433c87` |
| Fast 提交源码 | `d8b2642cc0c6a135f696728ce665479d15cc6c64294e61058704ebc4aa087202` |
| Fast 路由器封装源码 | `5bd88e8429bfea5f4e217d60480b1ba14c4470d199a6c82b896d846066dc20ad` |
| Fast 回收 ZIP | `18f06560667fe67fa5decb8b4ed0facc0dff25fb6bded29922343d82d8e298e5` |
| Circuit 提交源码 | `4bce8395b3fff7d77ae70203e388cb9816481204b61918fe3ee5e06183b40062` |
| Circuit 路由器封装源码 | `498a470687c3a8e903b48edf4e0c0834c6ca3db446db4f7534bae25aa2fe577e` |

原始程序与路由器加执行清单后的程序是不同字节对象，故分别列出 SHA。
Fast ZIP 已核对整体 SHA、成员集合和全部内部文件 SHA；解包后的内容直接入仓。
历史输入、原先的重放器和期望数组沿用同一仓库的 R13/R15/R16，不再复制一套。

## 重现边界

数值程序可从本仓 checkout 直接按 [Fast 说明](../fast/README.md) 执行。
`build_cloud_fast.py` 接受由 `../fast/make_cloud_bundle.py` 生成的临时离线包，
生成包含全部输入的自包含入口。`build_cloud_validation.py` 从 circuit 冻结清单
及 R14 面板生成独立验证入口。若临时包需要 `inputs/panel.json`，须使用
`qualification/decentralized-cell-learning-r14-20261213/outcome/panel.json` 的原字节；
SHA 必须为 `ea9b1a0a899c99fe90b2fc356685d443634158889e5d6f8d8882d0a76a721102`。

ZIP 的容器时间戳不属于算法，但影响容器 SHA 和嵌入它的提交源码 SHA。
重新打包时应逐项验证冻结清单，记录新容器 SHA，不冒充最初的二进制容器。
`build_cloud_direct.py` 验证固定 `FROZEN_DIRECT.json` 和每一项源码/输入，
允许经过同样逐项验证的重打包。用原始 Direct 包生成的入口仍与最初上传字节相同。
所有提交入口保留失败、超时和部分结果；不会把没有产物的任务当成成功。

本轮另有基于已知 Fast 成本提出的 Direct 候选比较，其结果和提供方回收状态
单独记录。它不属于上表已经完成的两项，也不会与它们合并成额外独立训练样本。

## 这些收据能证明什么

它们证明指定字节在所记录环境执行并产生了这些输出。它们不证明生产采用、
真实用户同意、未观察任务泛化、用户净收益、长期 Cell 增长，或链的共识成本。
固定历史档案的再次执行仍是同一批证据，不能重新领取“新训练有用功”额度。
执行完整、统计可用和生产可采用是三个不同条件。
