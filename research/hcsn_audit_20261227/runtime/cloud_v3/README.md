# Temporal target edit：独立 Colab v3 资格

本轮只运行冻结的 temporal 30 项资格，没有重跑 v2 的三组实验，也未加入之后开发的 scaled cascade。

## 结果与身份

| 项目 | 已核验结果 |
|---|---|
| 科学源码提交 | `0629f1bed38265c4c9adeb2f5a62d3af7efe4b1e` |
| 请求 | `hcsn-audit-20261227-temporal-v3-882a59df` |
| 提供方/Profile | Colab CPU；`public-ml-600s-work1g-art32m-v1` |
| 单源文件 | 66,098 字节；SHA256 `e1fa14a8a22dbb12fe414d6104b3ad377e9d4969db2849195794b45f8bc68dd8` |
| 完整依赖 | 9 个 Python 文件与 THEORY.md；10 个成员的 Git blob 均与源码提交一致 |
| 科学检查 | 30/30 通过 |
| 身份与范围检查 | 21/21 通过：9 个实际模块、10 个子回执成员、成员完整性与冻结检查数 |
| 实际资格自计时 | 1.939632032 秒，不含配置、观察与收集 |
| Python / NumPy / SciPy / mpmath | 3.13.18 / 2.4.6 / 1.16.3 / 1.3.0 |
| 结果报告 | `colab/qualification.json`；27,663 字节；SHA256 `26ad7203e21d49f4ba9d693547bcbf9b495565f5ac34353090ecc993993d1eb3` |
| 完整归档 | `colab/qualification_artifacts.zip`；10,429 字节；SHA256 `3e81900aea4e41a4e7a358f0b79bb4fb177fadd3f0f657bdba4099eed7369cda` |
| 最终状态 | COLLECTED；所有预期产物已保留；本次自有 runtime 已 released |

先执行本地 smoke，再提交独立云请求。`INPUT_MANIFEST.json`、`COMMIT_SOURCE_BINDINGS.json` 和 `SOURCE_MANIFEST.json` 绑定全部依赖；`qualification_source.py` 内嵌其完整原字节。`local_smoke/` 保留首次完整结果与日志。云端取回后，`verify_collected.py` 检查整文件 SHA256、ZIP CRC/成员 manifest、源包内容、模块身份、30 项检查以及资源归还；结果为 `colab/VERIFICATION.json`。没有用重新计算的结果代替云端原件。

## 新增的数值证据

这是一颗 moving-implicit cell、固定 head、最长六步时域的条件资格。目标是给定数值输出，不来自隐藏的 teacher 权重。可行设计使用六维 one-hot 时间输入，部分检查再以真实状态的光滑函数调整特征；仿射控制有 14 个参数，保留了两项 bias 参数。

| 情形 | 编辑前损失 | 实际自由运行后损失 | 准入 |
|---|---:|---:|---|
| 完整轨迹目标 | 0.021898408815 | 0.000591249165 | 接受 |
| 仅终端目标 | 0.005781976103 | 0.000156111276 | 接受 |
| 联合回溯 | 0.188708835719 | 0.144480202350 | 四次尝试、scale=0.125 后接受 |
| 实际状态相关特征 | 0.021898408815 | 0.000591249165 | 接受 |

上述接受案例中，计划状态与真实自由运行的最大误差约为 `4.4e-12` 到 `6.7e-12`，保留任务的实际重放漂移为零。不可兼容的共享特征目标被明确拒绝。

状态相关特征检查还保留一个反例：沿过时特征、用 teacher forcing 观察会得到约 `0.000591249165` 的损失，但实际自由运行损失为 `0.024012106454`，高于原损失 `0.021898408815`；真实任务 gate 因此以 `task_loss_did_not_improve` 拒绝该候选。结果不能仅凭固定/过时特征上的局部拟合来宣称成功。

云端计数为 272 次实际 cell step、272 次完成步、3,208 次隐式根方程求值、0 次 cell VJP。本地为 3,211 次根方程求值，其他计数相同；这不是速度优势或同机性能比较。账本明确未完整计量 inverse geometry、SVD/最小二乘、特征计算、失败目标尝试及 I/O。

## 运行与适用范围

`LIFECYCLE_PUBLIC.json` 显示：2026-12-27 09:08:44 UTC 完成计划，09:12:26 UTC 完成产物保留与资源归还。中间墙钟时间包含配置、观察等待与收集，不等于科学代码的自计时。runtime、kernel、科学执行与释放均各提交一次；未重发不明任务。

公开生命周期只替换私有路径及 runtime endpoint；原 digest 字段仍保留原 HeptaRuntime 对象的意义，不标识脱敏文件。实际源包和数值结果没有脱敏改写。网络为 provider_default，任务无额外网络、数据集或预训练模型输入。

该结果支持有限时域、可达性/秩/保留约束满足时的因果目标实现与真实自由运行准入。它不证明无限时域、深网络信用分配、表示学习、全模态预训练、泛化或训练时间优势。
