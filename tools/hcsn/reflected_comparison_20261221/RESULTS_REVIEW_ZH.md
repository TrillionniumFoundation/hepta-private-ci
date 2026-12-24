# 反射 Hepta upper32：原三臂 Colab 结果与独立复核

## 结论

原先冻结的三臂比较已经在一台 Colab CPU 上完整执行一次，并收回完整原始证据。**记录、Direct 代数及 realization 诊断的三份独立保存数据审计均通过，失败项为 0；科学结果没有显示 Direct 的质量或训练速度优势。** 审计通过说明实际输出与声明、公式和记录一致，不意味着全网数学、性能、泛化或大模型研究已经闭合。

Direct 的 24 次小批次编辑均获局部门接受，但最终固定 fit panel 和开发集 CE 都略有上升，开发集少了 2 个正确答案。BP 搜索和 plain BP 的 24 个更新 checkpoint、最终参数及最终预测逐字节相同；此次 BP 搜索的额外查询没有改变其结果。Direct 去掉了 body VJP，但仍支付 target、forced law、回归、八点自由运行搜索和证据保存成本。

## 1. 完整证据与运行身份

原始科学结果已发布于固定提交 [c1cf61fe1457baa3c7ce8245bca689873eb06100](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/c1cf61fe1457baa3c7ce8245bca689873eb06100)：[RAW_RESULTS.zip](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/c1cf61fe1457baa3c7ce8245bca689873eb06100/tools/hcsn/reflected_comparison_20261221/RAW_RESULTS.zip)。

| 项目 | 身份或实测值 |
|---|---|
| 原始 ZIP | 21,510,946 字节；2,076 个成员；解压内容 39,655,110 字节 |
| ZIP SHA-256 | `68004d36837b091dd4c0f6cf22163d8ba66438f7d8488cb4d6b1048f90b0725f` |
| 源冻结提交 | `9ea7e0641c721818e683bd2eaa4535f0f1f848e5` |
| 科学协议 SHA-256 | `b51758c59a0676362db6d4043dd1ca2e923437194ee040e8b47d5579d9410d5a` |
| 原生 binary SHA-256 | `b59c347c1d5afcf71732f693f0e2d063de6a8ea2f673476ad099aec15ced3867` |
| Runtime request | `hcsn-da8d-reflected-comparison-cpu-v1`，提交 1 次，科学重试 0 |
| 实际执行 | Colab CPU，Intel Xeon @ 2.20GHz，单核 affinity `[0]` |
| 资源限制 | 每进程 `RLIMIT_AS=2 GiB`、`RLIMIT_CPU=600 s`、`RLIMIT_FSIZE=32 MiB`；不是 cgroup 总资源声明 |

完整包、成员、输入、protocol、source、owner 和 bootstrap 身份绑定见 [records 审计](saved_audits/records/RESULTS.json)。公共输入按精确提交下载；初始化和 fit/development 文件在运行后再次核对原 SHA。27 个冻结源/支持文件与源提交身份相符，主线并发进展没有静默改变本次 binary 的研究依赖。

科学请求已 `COLLECTED`，停止、回收和 release 均获确认；见 [CLOUD_EXECUTION_RECEIPT.json](CLOUD_EXECUTION_RECEIPT.json)。先前独立 metadata 事件的旧 release 未确认状态也已通过原 ID 的只读官方 inspect 解决为 `RETIRED_REMOTE_ABSENT`，fresh assignments 为 0、remote mutation 为 false；见 [CLOUD_METADATA_LIFECYCLE_FINAL.json](CLOUD_METADATA_LIFECYCLE_FINAL.json)。旧 receipt 保留历史状态，不改写为当时就已成功。没有因此重提科学任务。

## 2. 实际比较的对象

三臂都从相同 reflected-profile 数值初值开始，使用相同 24×32 个训练索引、同一固定 256 行 fit panel，以及相同的 1,495 行已曝光开发集。有效可变坐标是 upper4×8；其余 134 个 raw 参数逐位冻结，包括 90 个 readout 参数。

BP 搜索与 Direct 搜索使用相同八个有序 `tau`、相同增益合法性、相同自由 forward 验收与择优规则。plain BP 使用原 BP 方向的 `tau=1`，没有候选搜索。三臂都在第 24 次更新后固定评价最终 fit/development，没有中途借开发集挑选终点。

原共同规则将方向的无穷范数**上限**设为 0.01；它没有强制两种方法提出相等大小的方向。原 BP 方向为 `−0.01*g_eff`，Direct 则由回归位移再取共同上限。因此原实验能比较这两个冻结的完整算法路径，不能单独隔离“方向好坏”与“步幅大小”的贡献。三臂顺序固定、只运行一次，未估计计时波动。

## 3. 质量：CE 和准确率需要同时保留

以下 CE、预测和正确数均从已保存的特征及固定 readout 独立复算；没有重新运行 body。

| 路线 | Fit CE，256 行 | Fit 正确数 | 开发集 CE，1,495 行 | 开发集正确数 |
|---|---:|---:|---:|---:|
| 共同初值 | 0.8309671709835369 | 195 | 0.8831609065662771 | 1135 |
| BP + 八点搜索 | 0.8304012455510146 | 195 | 0.8825013837894863 | 1133 |
| Direct + 八点搜索 | 0.8310530662655956 | 195 | 0.8831634244285529 | 1133 |
| Plain BP | 0.8304012455510146 | 195 | 0.8825013837894863 | 1133 |

相对初值，Direct 的 fit CE 增加 `8.589528205871222e-5`，开发集 CE 增加 `2.517862275785987e-6`。开发集有 2 个正确变错、0 个错误变对。BP 的开发集 CE 减少 `0.0006595227767908218`，但有 4 个正确变错、2 个错误变对，也净少 2 个正确。最终正确率均为 `1133/1495 = 75.78595317725753%`，初值为 `75.91973244147158%`。

这不是三种候选具有完全相同质量：Direct 的 CE 比 BP 高 `0.0006620406390666078`，只是正确总数相同。逐例改错位置也不同。完整 paired 记录保存在 [PAIRED.csv](saved_audits/records/PAIRED.csv)，不只保留总平均。

BP 搜索 24 次都选 `tau=1`。另外核对了它与 plain BP 的初值、24 个更新、最终参数和两份最终预测，共 28 个文件全部逐字节相同；见 [CROSS_ARM_IDENTITY.json](saved_audits/records/CROSS_ARM_IDENTITY.json)。三臂最终均恰有 32 个 raw 参数改变，134 个冻结参数保持。

所有臂都是真实 warm-start 的单 seed 小规模试验。256 行 fit panel 是训练子集，开发集已多次曝光；这里没有独立测试结果，没有从零训练结论，也没有标准 SNN、Transformer 或多模态大模型的同条件对照。

## 4. Query 与更新账本

| 原生工作 | BP 搜索 | Direct 搜索 | Plain BP |
|---|---:|---:|---:|
| 当前批次 retained forward 行 | 768 | 768 | 768 |
| Body VJP 行 | 768 | 0 | 768 |
| 候选尝试/完成 | 192/192 | 192/192 | 0/0 |
| 候选额外 task forward 行 | 6,144 | 6,144 | 0 |
| 局部门通过候选 | 96 | 93 | 不适用 |
| 局部门拒绝候选 | 96 | 99 | 不适用 |
| 采用更新 | 24 | 24 | 24 |
| 最终 fit + development forward 行 | 1,751 | 1,751 | 1,751 |
| 每臂全部 task forward 行 | 8,663 | 8,663 | 2,519 |

Direct 采用 `tau=−1` 14 次、`tau=1` 9 次、`tau=0.125` 1 次。384 个实际评估候选全部保留，195 个被门拒绝候选的计算没有删除。局部更新门通过不保证最终固定 panel 或开发集改善。

共同预检另有 1 个 retained forward、128 个扰动 forward、1 个 VJP；共享初值另有 1,751 个 forward。五个原生阶段合计 21,725 个 task forward、1,738,000 个整网时间步、1,537 个 VJP、122,960 个反向时间步。BP 当前实现计算 full166 与输入 cotangent 后再取 upper32，不是理论上最便宜的 upper32 专用 BP。

Direct 没有 body 导数，但还包含 24 次 head 分解/768 RHS、768 个解析输出误差计算、245,760 个 q/可达性行、245,760 次 forced phase、61,440 次 forced law step、768 条 forced trajectory，以及 96 个回归问题中 384 次 active-set 分解/384 RHS。全部 collocation 行为 245,760。forced law 和解析头部工作分列，不能因没有 body BP 就计作零成本。实际账见 [SAVED_RECORDS_AUDIT.json](SAVED_RECORDS_AUDIT.json)。

## 5. 数值守恒、可达性与自由实现

466 个已保存 task-prediction CSV 含全部 21,725 行，包括 preflight。汇总这些保存的诊断量，最大质量误差为 `3.552713678800501e-15`，最小概率为 0；见 [SAVED_OBSERVATION_SUMMARY.json](saved_audits/records/SAVED_OBSERVATION_SUMMARY.json)。这是对保存诊断的复核，没有重新生成完整概率 state 或独立重算 PDE 守恒。

Direct 代数审计重建了全部 q、beta 约束、目标、完整 Gram/RHS、四个 active sets 和 KKT；96 个回归问题均保留全部实际求解。所有 768 个原 feature target 的固定头 CE 都下降，beta 范围为 `[0.0037215283611434966, 1]`，没有 zero-beta 例。预检 64 项保存 FD 算术的最大 scaled error 为 `1.4829304164325445e-9`，低于原阈值 `5e-6`。此审计没有重新计算网络导数或跑扰动模型；见 [direct/REPORT.json](saved_audits/direct/REPORT.json)。

目标可达并不等于回归参数能在自由动力学中实现它。realization 审计对 192 个候选、6,144 个保存样本使用固定原 target，检查

\[
\Delta L=-D+q^Tz+D_{KL}(p_{target}\Vert p_{free}),\qquad
U=\min\{q^Tz+\operatorname{osc}(z)^2/8,\max_j z_j-z_y\}.
\]

批均 `mean(D-U)>1e-10` 为 CE 门的充分条件，不包含正确数门。本次有 4 个候选的计算充分条件成立，其中 round 10、`tau=1` 仍因完整候选门未通过而未采用；另有 92 个候选未通过这个充分条件，但实际平均 CE 仍下降。**充分界失败不能解释为 CE 必然失败，CE 充分条件成立也不能替代正确数保护。** 所有候选的原 target、cap、beta 和 `t=cap*beta` 保持固定，没有按最终 `tau` 或结果重定义目标。见 [realization/REPORT.json](saved_audits/realization/REPORT.json)。

这些是 binary64 保存数据的一致性和充分条件诊断，没有 interval enclosure。随后独立推导的 [DRIVE_RESIDUAL_PROPAGATION.md](DRIVE_RESIDUAL_PROPAGATION.md) 将 forced drive 残差与有限时域自由实现误差连接起来，但本次并未对所有候选实际计算其完整传播界，更没有据此宣称连续 PDE 极限或全局训练收敛。

## 6. 训练、进程、构建和传输是不同的时钟

| 阶段 | 原生训练与轮次证据 wall s | 子进程 wall s | 子进程 CPU s |
|---|---:|---:|---:|
| 共同 preflight | 不适用 | 0.317185314 | 0.279047 |
| 共同初始评价 | 不适用 | 4.834718554 | 4.684658 |
| BP 搜索 | 17.048734187 | 20.783864406 | 20.536275 |
| Direct 搜索 | 18.219592977 | 22.238084253 | 21.794484 |
| Plain BP | 2.783270812 | 6.536988473 | 6.477031 |

每臂子进程时间包含最终评价和 receipt；训练时间已包含每轮完整证据写盘。两列嵌套，不能相加。在这次测量中，Direct 训练 wall 为匹配搜索 BP 的 `1.068677168×`、plain BP 的 `6.546108592×`。前两臂候选查询数相同，plain BP 少 6,144 行候选查询；Direct 也保存了更多 forced-row 证据，不能由这一次完整记录的墙钟外推无记录实现或其他设备的时间。

五个子进程 wall 合计 `54.710841000` 秒、CPU 合计 `53.771495` 秒。owner 归档前 wall `54.906975459` 秒、own CPU `0.257421728` 秒；归档 wall `3.382934538` 秒；owner 含归档 wall `58.290551245` 秒；bootstrap 加 owner 含归档 `59.022347630` 秒。归档 CPU 未在外部 identity 中单列。上述值都不是研究、编译、路由和回收的总耗时。

本地通用 binary 编译单独用 wall `7.503311972` 秒、waited-child CPU `7.320311` 秒；构建与打包结束的 builder wall 为 `8.565785732` 秒，包含该次编译，不能重复加上。编译阶段模型/训练调用为 0，见 [BUILD_RECEIPT.json](BUILD_RECEIPT.json) 和 [PACKAGING_RECEIPT.json](PACKAGING_RECEIPT.json)。Colab 不安装 rustc，而是校验并使用固定 SHA 的 binary。

云端两个公开输入归档下载分别记录 wall `0.305876837` 和 `0.260553416` 秒，已包含在 bootstrap 的 `0.668210071` 秒准备区间。原请求从 plan 到 complete/resources-reconciled 跨 `595.246122` 秒，即纽约时间 2026-12-21 22:58:20 至 23:08:15；其中有分配、绑定、dispatch、观察、回收和 release 的编排间隔，不能将其称为训练或纯传输时间。结果随后经正常 Git 工件传输进入主线：源验证、隔离对象创建和首次传输合计 wall `93.681349977` 秒，本地 fetch/解包未另记 wall。两个固定 blob 已在 main 验证后，删除了本任务专用的临时传输分支；见 [RAW_TRANSFER_RECEIPT.json](RAW_TRANSFER_RECEIPT.json)。

## 7. 三份审计产物与自身成本

| 独立审计 | 一致性检查/失败 | 实际离线计算 | 审计 wall s | 审计 CPU s |
|---|---:|---|---:|---:|
| Records | 21,052 / 0 | 21,596 行 affine-head/CE；候选、更新、checkpoint、全包与计数核验 | 8.261148066 | 8.194934039 |
| Direct 代数 | 36,864 / 0 | 重累加 245,760 行；408 次 NumPy solve、1,152 RHS、96 次特征值计算；1,665 行 head/CE | 6.092243336 | 5.967807182 |
| Realization | 2,624 / 0 | 8,448 行 head/CE、7,680 行 softmax/log-prob、6,144 行误差分解、12,288 次半径计算 | 4.385446289 | 4.325084239 |

三份审计的模型 forward、body VJP/JVP、模型 FD 和训练更新均为 0；Direct 审计的 NumPy 求解是实际新增离线计算，没有伪称“零计算”。Records 内部计时从 imports/参数解析之后开始；另两份从 `import time` 后开始，含后续导入。Records 外层进程等待另记 wall `8.639652410` 秒、CPU `8.569998` 秒。不同起点和可能重叠的审计 wall 不能相加成共同 elapsed。

完整产物按原字复制到 `saved_audits/records/`、`saved_audits/direct/`、`saved_audits/realization/`。原 scratch 文件没有删除；没有第二次复制科学 raw。报告、检查明细、逐例诊断、paired 数据、失败/计数字段、receipt 和源身份都可核验，见 [MANIFEST.json](saved_audits/MANIFEST.json)、[COSTS.json](saved_audits/COSTS.json) 和 [SHA256SUMS](saved_audits/SHA256SUMS)。这些检查数不是独立样本数，更不是全项目所有 blocker 的数量。

## 8. 归一化 follow-up 与仍未闭合的目标

独立目录 [reflected_normalized_bp_20261221](../reflected_normalized_bp_20261221/) 已准备只改变 BP 方向大小的后续源：有限非零梯度使用 `D=−0.01*(g/maxabs(g))`，零梯度为零，保留原八点搜索、固定批次、134 冻结和最终开发集评价。作者记录这个方法学问题在原运行完成后、读取比较指标前提出；它仍属于后续自适应设计，不能写成原来就预注册的第四臂。独立静态复核确认 11 个导入源的 SHA/字节不变，并核过归一化、错误账、接口与数据时序。

**截至本报告，该归一化 follow-up 尚未执行，没有质量、耗时或胜负结果。** 原三臂结果不因新增源码而被替换；新 run 的完整父证据、binary、owner、实际宿主与成本必须另行绑定。仅相同方向半径也不自动保证相同最终选中步长、合法候选数量、质量或速度。

当前已经完成的，是可执行的原生反射网络、小规模内部更新、真实云运行和完整保存数据复核。尚未由这次结果建立的，包括独立泛化、从零训练、同质量训练提速、标准 SNN/Transformer 优势、多模态规模扩展、完整 HIA 训练语义接线，以及连续概率模型与网格/浮点实现的全部极限保证。这些需要各自证据，不能由某一个审计 `passed=true` 代替。
