# 原始数值规律的非资本 8-root 资格：首次执行及完整原件

本目录记录一次真实、完整、非资本的 8-root 资格。固定候选为原 960 更新研究在 FIT 阶段已经选定的 `cv_fixed_risk-seed202612091801`；没有根据 CONFIRM 或这次资格结果重选模型。

科学进程 `1a25ba30f27-e37d-23c73` 首次执行成功，exit code 为 0，没有超时。它通过了三种输入 mask 的完整原路径对照，以及一个新鲜 OS 输入下的八棵实际树、完整条件目标 Q 和 QQ 算术资格。**alpha 支出、主统计门输入、资本更新、autograd 和 optimizer 更新均为 0。** 该结果是后续主门的执行资格，不是候选通过统计验收。

## 冻结身份和真实执行

| 项目 | 原身份 |
| --- | --- |
| 远端主机 | AI395，CPU float64，线程 1 |
| Python / Torch / NumPy / Pillow | 3.14.4 / 2.13.0+rocm10.0.0 / 2.5.2 / 12.3.0 |
| 原生任务 | `1a25ba30f27-e37d-23c73` |
| 唯一启动 key | `ndu-joint-gate-qualification-f5db-ai395-v1-first-scientific-launch` |
| 原请求摘要 | `fafa687017c38d5807117397bf21d9c76955a1131d99c09dd6de70ec074afc4f` |
| 原源码 manifest | `ba7e59c25c30ade25bafd3131d1ab418474544b09467ab2d08c302a65d96107c` |
| 原 RESULTS | `a01130867bbfb840eccdf3db3009aa629bf072731d3a43a539505ea7bfea182e` |
| 原 ALL_FILES | `58cec022061e9c96ed1d47d70bac33eaf4654bce54d80de50a7543425038047f` |
| 唯一科学 claim | `e23c95e72897ba2a1c1907ecde1c992c4944c363b90a623d7c2716d26164a5e0` |
| 固定候选模型 | `c4b12b98227a5d59804e392fec378bfef3102b794a189bf4b099b24855b56e32` |

完整原 argv、环境键和资源在 `LAUNCH_REQUEST.json`。原资源合同为 2 CPU、12 GiB、nice 10、1,800 秒。冻结入口在原输出排他创建、源和原研究的身份核对、最新资源核对之后，以独占创建和 fsync 写入 claim；模型恢复和科学 OS issue 在 claim 之后。首次资源门实际观测可用内存 26,201,788,416 B、可用磁盘 191,389,077,504 B。

原 source archive 包含 43 个文件，其中 42 个文件受独立 SOURCE_MANIFEST 约束；包括原 16 个 gate 文件、12 个数学依赖和本次资格接线。外部原训练研究、完整私有 checkpoints 与公共输入继续由冻结 BACKEND_INPUTS 和原 manifest 绑定，留存于 HeptaRuntime。这里不声称不带这些输入就可重放私人模型实验。

## 首次科学执行得到什么

原路径对照覆盖 mask 1、8、15，每种比较 19 个完整 packet。6 个对照根产生 48 个媒体文件；这部分不进入统计资本。

一个独立非资本输入执行 4 个 incumbent 根和 4 个 candidate 根。目标读取发生在全部 8 个 delivery、24 个 shared 调用完成之后。完整 Q 支撑为 4，原算术包含 PP 的 6 对、PQ 的 16 对、QQ 的 16 对，总计 38 次 kernel interval 调用。原件恢复后的 RR 和 QQ 区间算术逐项一致。

| 操作 | 全资格总数 | 其中实际 8-root block |
| --- | ---: | ---: |
| encode | 8 | 2 |
| shared | 60 | 24 |
| stop / decoder / emission / delivery，各自 | 20 | 8 |
| target readback | 1 | 1 |
| autograd / optimizer step，各自 | 0 | 0 |
| 实际媒体文件 | 80 | 32 |

全资格 wall time 为 5.336258891969919 秒，进程 CPU time 为 3.471983652 秒。实际 callback 原 ACTUAL_BLOCK 单独记录 wall time 0.3396338620223105 秒、CPU time 0.3150144890000002 秒。整个 `actual-eight-root-block` 原件为 332 个文件、9,480,404 B；完整资格输出为 778 个文件、23,112,265 B。这些是这次实现的实际观测，不是 RR 任意新输入的最坏成本上界，也不表示“持续研究 20 小时”已经完成。

## 负控制与独立读回

原资格保留 8 项预期拒绝：缺少 core seed、额外 emission seed、shape hash 变化、freshness 标签错误、issue 绑定错误、generation source 绑定错误、callback 替换 shape，以及提前读取目标。另有 3 项 manifest 负控：将 list 当 map、将 map 当 list、改变数学源绑定。11 项均记录 ValueError；它们没有新神经 forward、OS issue 或 alpha 支出。

独立读回程序重新读取了原 RESULT、ALL_FILES、43 个冻结源和所有 777 个原 manifest 成员，核对完整文件集合、字节数和 SHA；核对原负控记录、298 行操作日志及目标时序，并用 Fraction 重新相加 proper student 与 QQ 的精确区间。这里明确区分“重新核对已保留的负控记录”与“再次执行负控”：后者未做，也没有重跑科学入口。

### .pt 数值包与存储边界

第一次独立 reader 用扩展名拦截 .pt，在完成前面的哈希与操作核对后拒绝。该 reader、原失败日志和退出记录保留在 `READBACK_AUDIT.tar.xz`；没有覆盖失败，也没有修改科学原件。

后续检查使用 `torch.load(map_location="cpu", weights_only=True)` 完整读取 194 个 .pt，绑定六种精确 schema：

| 数值 packet | 文件数 |
| --- | ---: |
| ENCODED_STATE | 14 |
| BEFORE_STATE | 60 |
| CORE | 60 |
| RAW_DECODER | 20 |
| RAW_EMISSION | 20 |
| STOPPED_STATE | 20 |

这些原件是预登记输入、前后状态、创新与 RNG、decoder 和 emission 数值；不是 state_dict 或 Adam checkpoint。审查还覆盖 Tensor view 的底层 storage，避免只看逻辑 shape：

- 全部 4,630 个 Tensor 的 storage_nbytes 均等于 numel × element_size，storage_offset 全部为 0。
- 逻辑字节和底层存储字节均合计 20,663,008 B，没有扩大的 storage 或未声明尾部。
- 原 `save_tensors` 递归执行 `detach().cpu().clone()` 后保存。
- 完整 storage 字节 SHA 与长度分别与固定候选的 67 个模型 Tensor、165 个 Adam Tensor、原祖先的 67 个 Tensor及其 67 个 float64 转换结果比较，匹配数为 0。没有输出私有权重数值。
- 本地独立 verifier 不导入 Torch，再直接读取 .pt ZIP 内全部 4,630 份实际 storage，核对逐 storage 的字节数和 SHA，与声明完全一致。

完整逐字段 schema 和逐 Tensor storage 表、检查源和原 native 日志均在 audit archive；摘要另置于 `audit-small`。

## 完整原件和可复核入口

| 文件 | 内容 |
| --- | --- |
| `FROZEN_SOURCE.tar.xz` | 43 个冻结资格源文件，68,404 B |
| `RAW_OUTPUT.tar.xz` | 787 个成员：全部 778 个原科学输出、原 claim、root review、launch receipt、原生执行日志与请求 |
| `READBACK_AUDIT.tar.xz` | 24 个成员：独立 reader、首次失败、schema 与 storage 完整检查及其原生记录 |
| `ARCHIVE_MANIFEST.json` | 两个完整归档的每个成员大小与 SHA |
| `original-small` | 便于审阅的原始小文件副本；完整原件以 raw archive 为准 |
| `PORTABLE_ARCHIVE_READBACK.json` | 本地独立全归档与物理存储核对结果 |
| `INITIAL_READBACK_FAILURE.json` | 首次扩展名保护失败的原因和原日志 |
| `FAMILY_SCOPE_OBSERVATION.json` | 有范围限定的只读 family 观察；不构成全盘或跨主机未支出 alpha 的证明 |

完整 raw archive 为 2,003,848 B，SHA `605f56e6dcc1869ebeb72e1ac6ba2e727d92b9e7e7cbd6c03f3e9a2d1c1ec82f`；完整 audit archive 为 52,908 B，SHA `0ea9cfd32cdbe1dc2ebe943ebcb0a7ce7f95508a80b5f80209d2a25ae3a44587`。没有删选科学成员或重写原 .pt。

在本目录运行下面命令即可使用标准 Python 重新核对整包、全部成员、完整原 ALL_FILES、源码和所有序列化 storage，不执行模型：

```bash
python3 verify_archives.py
```

AI395 的原根目录为 `/home/qq/HeptaRuntimeTasks/ndu-joint-gate-qualification-f5db-ai395-v1`。原大文件和完整私有输入仍留存于其原位置。

## 传输恢复和结论边界

最早 root review 暂存的 native job `1a25b9b1e8a-e37d-23bde` 没有远端任务目录，review 文件也没有落地。恢复时目标 claim/output 均不存在；授权时刻之后的 32 份实际远端 request 记录没有该科学入口。原 review 随后以 create-only 写入，字节 SHA 与原本地记录相同；唯一 scientific launch key 的首个真实执行返回 reused=false。未用另一科学别名重放 unknown 任务。

本次资格保持原 v5 的 gradient-enabled 数值执行规律，不能与独立的新 common-primal profile 混称同一已训练模型。它关闭了原模型的完整路径、八根 callback、完整 QQ 和原件读回接线问题；不证明数值 forward 在全部可能输入上全定义、不证明 OS 独立性、不证明全局神经最优、无偏梯度、KKT 或自然数据泛化。主统计门需要独立冻结、持久 alpha family 绑定和最终启动审阅；本资格没有启动主门、接受或部署候选。
