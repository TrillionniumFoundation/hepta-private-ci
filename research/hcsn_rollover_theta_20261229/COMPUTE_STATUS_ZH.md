# 本轮计算与交付状态

日期：2026-12-29；执行回执使用 UTC 时间，用户时区为 America/New_York。此文件逐项区分本轮执行、原有上游结果、数值门及 GitHub 队列状态。

## 1. 本轮实际计算

本地 CPU 完成 HX→renewal、theta memory、HX readout、固定选择、相反极性、解析正权重编译、随机 renewal lift 、正权重 Q48 编译及分段计数指数风险。它们各自的源码、数据和检查数在独立目录中；不把不同版本的全套检查数相加成一个最终配置的通过总数。

ROG CPU 另完成部分冻结原语和 Torch 长 duration 适配验证。初次尝试误用 Python 3.14 加载 Python 3.12 的 Torch 包，原导入失败保留；随后使用现存 Python 3.12.3 / NumPy 2.3.5 / Torch 2.9.1+cpu，实际 49/49 项通过，见 [torch_qualification](torch_qualification/)。未安装或替换该环境的包。

按用户优先级先评估 HeptaRuntime Colab/Kaggle。早期 planning 曾返回账户忙；后续 Colab CPU 已实际完成新请求。Kaggle 三个账户的 readiness 返回 HTTP_ERROR。没有删除账户锁或接管他人 runtime，本轮不声明 GPU、NPU 或新 HIA 内核的实际运行。

## 2. 首轮 Colab 与跨环境修复

固定源码提交 `32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5` 的 20 个输入文件逐份取回并与本地字节核对。qiqian 的 CPU 请求完成 plan/allocate/bind/execute/collect，环境为 Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3。科学进程约 2.235 秒；不是 GPU 训练或长时实验。

相反极性 360 组和 theta R5 42 项通过。解析 R1 在生成结果前被输入身份检查拒绝：跨 NumPy 版本重算的数组存在末位差异，原实现要求它们与冻结输入逐位相等。该请求整体状态为 failed 后 COLLECTED，资源已释放；原失败并未被改写为成功。完整执行、源包、公开结果及 raw/public 不同 SHA 见 [cloud_three_qualification](cloud_three_qualification/)。

随后 `707912548aa705b49e1f7451bd194346991e4b6e` 发布 R2：以 SHA256 绑定的 JSON 中原 151 个 F64 数值作为输入身份，公式重建另作数值一致性检查。实际输入仍须逐值精确相同；正权重与实际候选的两个锚点 1e-12 门不变。R1 代码、结果、图和选择数据均保留。R2 本地 41/41 通过，所得权重与原本地 R1 数值结果逐位一致。新 Colab 请求只复核 R2，不重跑已通过的 opposed 与 theta 模块。

R2 新请求已实际成功并于 08:46:53 UTC 确认 COLLECTED，释放 confirmed/released。真实资格为 41/41，环境仍为 Python 3.13.18 / NumPy 2.4.6 / SciPy 1.16.3；运行器主体 0.755507 秒，资格主体 0.054805 秒。16 个输入文件未改变，最终 151 个权重与本地 R2 逐位一致，实际锚点最大漂移 4.440892098500626e-16。9 个重算 rates 和 10 个旧权重有 1 ULP 差异；两版本 logspace 的 104 个日期也不同，因此保存预测的 2 ULP 差不能冒称同输入算子误差。两次启动 RPC 超时已按原幂等身份只读恢复证据，没有重复启动科学任务。完整原结果、回执与错误观察见 [cloud_analytic_portable](cloud_analytic_portable/)。

## 3. GitHub Actions 实际状态

| 运行 | 源版本与范围 | 最后读取的状态 |
|---|---|---|
| [52471737049](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52471737049) | 首轮四模块，Torch 2.7.1+cpu / NumPy 2.2.6 / SciPy 1.15.3 | completed/failure；原四项 Torch、HX 和 readout 通过，theta 39/42，三个舍入负控制失败 |
| [52479358365](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52479358365) | `193fac52`：theta R5 跨后端负控制 | completed/success，job 及上传步骤成功 |
| [52480307703](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52480307703) | `32528c1`：扩为六模块，含解析 R1 | completed/success，job 及上传步骤成功 |
| [52483398639](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52483398639) | `7079125`：解析 R2，runner 要求 41 项 | completed/success，原 artifact 已下载、digest 与 18 个执行输入身份全部核对 |
| [52490923799](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52490923799) | `67d1d8a`：扩为八模块，加入 count-risk 1550 与 Q48 195，显式固定 mpmath 1.3.0 | 早期 2026-12-29 09:27:32 UTC 为 queued；后续已读取 completed/success，八模块全部通过，原 artifact 与 26 个输入身份均已回读 |

续研阶段于 2026-12-30 01:55:48 UTC 完成八模块原始输入核对。该原作业科学主体为 12.821651761 秒，Python 3.12.16 / NumPy 2.2.6 / SciPy 1.15.3 / Torch 2.7.1+cpu / mpmath 1.3.0；artifact `18131757996` 为 376,327 字节。原 ZIP、SHA256、26/26 输入回读和范围说明见 [八模块最终审阅](../hcsn_continuation_20261229_r2/ci_previous/REVIEW_ZH.md)。这是原排队任务的终态收集，没有重跑科学网格。

上述成功状态于 2026-12-29 09:09:34 UTC 读取。最新六模块总用时 7.188347973999981 秒，环境为 NumPy 2.2.6 / SciPy 1.15.3 / Torch 2.7.1+cpu；原 Torch 四项、HX、theta R5 42 项、readout、opposed 和解析 R2 41 项均通过。最新原 artifact 为 202,898 字节，SHA256 与 GitHub digest 一致；18 个输入身份核对包含 17 个本地冻结文件与 1 个固定 Git 源文件。完整回执见 [成功 CI 审阅](ci_qualification/SUCCESS_CI_REVIEW_ZH.md)。旧失败 CI 的日志和 artifact 仍保留。R5 修复针对测试夹具，不改生产 memory.py 或准入阈值；此六模块尚未包括后续新 count-risk 算子。

## 4. 已有上游实验的增量审阅

固定 `26686f18` 的小文本训练、有限 NDU–HCSN 桥接、typed-history 363 项回归及 Temporal V2 HIA admission/emit 来自其他工作流已保存的执行。本轮读取和交叉核对，没有重新训练或重跑该 Rust/HIA 工作。其科学与工程范围见 [自然文本与 HIA 增量](LATEST_TEXT_HIA_DELTA_ZH.md) 和 [NDU 桥接增量](LATEST_NDU_BRIDGE_DELTA_ZH.md)。其中 Temporal V2 HIA 的 512 条向量是 prepared，native 执行数为 0。后续固定 `33b3ab` 的条件矩 NDU 以及 `f037cdc0` 的 HIA 整数预算守卫另行审阅：后者实际执行 283 个唯一案例，两侧同一 ELF 共 566 次调用，正常值与预期 abort 均通过；它没有继承为 Temporal borrowed kernel 或 HX 浮点算子的执行资格，见 [HIA budget guard 审阅](LATEST_HIA_BUDGET_GUARD_DELTA_ZH.md)。

固定 `f49b329c` 的三配置自然文本记忆探针也已读取源码与保存结果：时长谱在特定训练内前缀上保持 lag 256 的可观测影响，但同书持出 NLL 恶化；本轮没有重跑，也未据这份缺少提供方身份字段的回执独立确认云账户。详见 [记忆探针增量](LATEST_MEMORY_PROBE_DELTA_ZH.md)。

正权重 Q48 编译与整数聚合在本地实际 195/195 通过，主体约 0.173 秒；它是新表示接口的专项验证，没有重复训练，也没有原生 HIA 执行。

分段计数指数风险的最终本地资格为 1,550/1,550，主体 3.659717134 秒。最初 JSON 标量序列化错误及后续 4 项参考失败均保留；80位独立矩阵诊断确认长段导数差来自原大参数F64参考。V2 对所有网格与序列统一采用小矩阵范数的 expm/Frechet 和微分平方，生产 model、432网格、72个80位子集及全部门限不变。零时刻导数按冻结协议原先要求的数学真零恒等式实现。见 [新风险资格](../../tools/hcsn/renewal_risk_20261229/)。

## 5. 发布与格式记录

代码、推导、固定数据、图与执行证据按阶段直接更新 main，均使用 expected-head 检查、非强制更新，保留并发改动。最新固定快照的实际文件数量、Git blob 读回与提交身份见 [REMOTE_FILE_VERIFICATION.json](REMOTE_FILE_VERIFICATION.json) 和 [GIT_DELIVERY.json](GIT_DELIVERY.json)。

最终格式命令、退出状态、实际检查文件和前后 SHA 见 [FORMAT_FINAL_RECEIPT_20261229.json](FORMAT_FINAL_RECEIPT_20261229.json)。`just fmt` 的路由器选择零 formatter group 时，仅记录该事实；不扩大为全仓格式审查或 Ruff 通过。已充分验证的实验不因排版变更重复运行。

本记录不将理论中的大 T、作业 wall-time 上限、排队或短程序执行称为连续 20 小时研究；完成范围由已交付推导、源码和实际结果确定。
