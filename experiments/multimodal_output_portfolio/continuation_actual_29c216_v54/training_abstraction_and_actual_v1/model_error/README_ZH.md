# 模型与 encoder 误差接口：allocation2 实际结果

本次在 `tomas` 的全新、任务专属 Colab CPU runtime 上完成冻结 `83c61327…` 的同一源码及四份私有输入。数学子进程、全结果独立保存读取器均成功；20 件产物及两份平台日志已完整回读，专属 kernel/runtime 已由正式 collect 释放。没有重放首次失败的请求，也没有运行概率约束 G+ 的后继实验。

## 已完成的实际链

| 阶段 | 实际身份或结果 |
| --- | --- |
| Manifest stage | `1a2c314727e-49c7-18eb5`，exit 0；1327 B / `8d5c8c30c454c6cee70a7a1cbf88bc8875ab054fe3605b125922e70478d5168b` |
| Plan | `1a2c319dc56-49c7-18f66`，exit 0；完整实际 intent 已核对 |
| Execute | `1a2c31ab3a1-49c7-18f9a`，exit 0；唯一科学 submit attempt |
| Colab job | `451ec25d-7590-4d2e-95d0-e01285b81cc7` |
| Inspect | `1a2c31d386d-49c7-18fe9`，exit 0；REMOTE_TERMINAL / succeeded |
| Collect | `1a2c31df7ac-49c7-19015`，exit 0；COLLECTED，无缺件 |
| 资源释放 | endpoint `m-s-usw1c0-2ufyi3rqdp6bb`，kernel `bcb938d3-2f3a-487d-836a-ccaeed49ce78`，两者 owned、phase released、release_submit_attempts = 1 |

`actual_artifacts/` 保留 20 个完整产物（546196 B）及 `COLAB_stdout.log`、`COLAB_stderr.log`。小件通过两个完整 UTF-8 读取请求取得；438752 B 的 `ME_DETAILS.json` 通过固定 version 的 7 个 64 KiB 上限片取得，逐片哈希、连续偏移及最终 EOF 均已验证。所有 H 请求返回完整原件另存；`decoded/` 中的 native 文本及 stdout 不重新格式化。

## 科学结果及范围

| 对照 | 同一参考模型上的精确收益差（十进制仅展示） | 严格改善下界（展示） | 决策 |
| --- | ---: | ---: | --- |
| 零模型误差，改正错误动作 | +0.030303030303030304 | +0.030303030303030304 | ACCEPT |
| 用有偏奖励代理选择动作 | −0.030303030303030304 | −0.2080808080808081 | HOLD |
| 改变计数 law，但参考部署无收益 | 0 | −1.7703030303030303 | HOLD |
| 两个隐藏状态编码碰撞 | −1/2 | −3/4 | HOLD |

完整有理数保存在 `ME_RESULT.json`、`ME_DETAILS.json` 和 `ACTUAL_COMPLETE_ADMISSION.json` 中。每个比较内部的参考模型、固定偏好与费用保持一致；状态混叠对照具有自己明确的参考模型，不与前三个对照冒认为同一状态或同一模型。

这是五个有限模型的精确线性 shadow：概率来自精确归一化计数，参数取旧 binary64 词代表的实数，lambda = beta = 0。实际构造六个有限查表 actor，完成 32 条只见声明 observation/mask 的真实查表推理；没有执行神经训练，没有证明真实 encoder 信息充分，也没有证明自然世界 law。原 IEEE 求解器没有重放；旧 paid-cubic J、普通 codec 和多模态质量准入不变。

## 独立读取与本地保存关系复核

冻结的 Colab `run_saved.py` 在不同 PID 下运行，不导入 producer 数学或误差界实现。实际读取器完整验证 299 个已保存线性系统、926 个标量方程、11 个完整策略集合、32 条推理、六个参考误差评估、完整选项/残差/B/P 递推和四个 acceptance/HOLD。

`review_complete_actual.py` 是额外的本地只读复核，未导入项目函数或调用线性求解器、模型、codec。它实际执行并通过 15238 个保存关系检查：完整原件、normal/intent、source/input 前后、专属资源释放、299 个 `Av=b`、11 组策略全集、部署策略自己的 lower、32 条推理，以及四个同参考收益关系。公式到矩阵及 TV/B/P 的独立重算范围由冻结 Colab 保存读取器承担，未把本地 byte hash 冒称全数值语义证明。父 root 的后续独立准入仍保留为 null。

计时：carrier 0.7285338120000233 s，数学进程 0.1437759369999867 s，保存读取器 0.13304595200003178 s。平台初始进程 CPU 550/560 s、AS 16 GiB；carrier 与两个子进程分别降低到已审预算，一 CPU affinity、nice 15、FSIZE 4 MiB、NOFILE 48，未声称 cgroup 聚合资源限额。

## 历史与失败保全

首次 allocation 因 bootstrap bind 失败而正式 `CLEANED_NOT_EXECUTED`，科学 dispatch = 0，已释放；allocation2 是新 owning task 和新分配，科学输入字节未变。历史原件仍在父目录。

本地外层 metadata 检查第一次因访问成功返回中不存在的可选 `last_error` 键而退出；没有生成准入文件，也没有运行科学。该失败保存在 `LOCAL_METADATA_REVIEW_FAILURE_01.json`；随后按实际 ABI 要求该键缺席或 null，并保持所有终态、observation.error_code、source/input/ownership 门不变，完整检查通过。冻结 83c 数学、读取器、carrier 和原始产物均未修改。
