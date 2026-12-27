# 精确 CPU 执行环境恢复与原失败保全

本目录保存主执行器丢失后，ROG 耐久主机上的环境准备证据。**READINESS.json 的 complete=true 仅表示执行环境、模型文件及优化器源码核验通过，不表示实际模型实验或训练基线已经完成。** 本目录的准备与核验作业均未加载模型、执行模型前向或启动科学案例。

## 可用环境

Python 可执行文件为 /home/qian-qi/HeptaRuntimeTasks/pft-aa90530a-runtime-recovery-v1/venv/bin/python；模型目录为同一任务目录下 model/pythia-14m。

| 项目 | 核验结果 |
| --- | --- |
| NumPy | 2.3.5 |
| SciPy | 1.17.0 |
| PyTorch | 2.10.0+cpu |
| Transformers | 4.57.3 |
| threadpoolctl | 3.6.0 |
| torch.optim.LBFGS 源码 SHA256 | dcc45934c2407d4b186db383ba8d329961fb8237c30cb1ec56ffff6d96c24651 |
| 模型 | EleutherAI/pythia-14m，revision cf967c0a9a04383db6f7b1108d86b2962634b4ac |
| 模型文件 | 6 个文件全部匹配原实际实验固定摘要 |
| CUDA | torch.version.cuda 为 null，CUDA 未初始化 |

Python 为 3.12.3、GCC 13.3.0；原执行器为 Python 3.12.16、Clang 23.1.3。数值软件包版本保持一致，但本记录不主张跨主机前向逐字节相同。后续实验仍须报告实际特征差异，保持冻结的输入与验收阈值。

## 完整准备过程

| 作业 | 状态与用途 | 已记录成本 |
| --- | --- | --- |
| 原 setup_cpu_environment.py | 创建隔离 venv、安装四个精确包成功；Torch 官方 wheel 下载超过阶段 360 秒限制，失败 exit 1 | 原脚本总墙钟 548.910 秒，其中数值包安装 187.754 秒、Torch 失败阶段 360.007 秒 |
| setup_continuation_v2.py | 仅继续缺失 Torch；测得官方端点单连接约 67–134 KiB/s 后主动取消，exit -15 | 保留运行时开始/结束状态与原日志，不伪造成功 SETUP_RESULT |
| setup_continuation_v3.py | 官方文件八个互不重叠 Range 下载、逐段 Content-Range 检查、完整官方 SHA256 检查、本地安装和六模型文件核验全部成功 | 墙钟 296.607 秒，其中完整 wheel 下载 244.527 秒、安装 35.727 秒、导入核验 2.102 秒 |
| setup_alternate_last_range.py | 第三次准备尚未结束时启动的备用最后一段下载；完成后未被成功准备采用 | 额外下载 23,617,971 字节，墙钟 52.323 秒；与主下载有并发重叠 |
| verify_readiness.py | 再次独立读取五包版本、六模型摘要和 LBFGS 源码摘要 | 无模型加载与科学案例 |

原 SETUP_RESULT.json 保持 complete=false，位于目录根部；成功结果在 continuation_v3/SETUP_RESULT.json；当前环境核验在 READINESS.json。RUNTIME_RECEIPTS.json 仅保留允许公开的状态字段，不包含运行时认证材料或启动 nonce。

Torch wheel 为 188,943,803 字节，完整 SHA256 为 ee40b8a4b4b2cf0670c6fd4f35a7ef23871af956fecb238fbf5da15a72650b1d，来自官方 PyTorch index。下载与安装的失败、取消、备用工作均计入准备证据；这些时间不能用作模型训练或求解器加速比。

所有写入限于本任务的新 venv 与任务目录；未修改系统环境、其他任务环境或 GPU 作业。模型 checkpoint 复用了原已核验文件的字节，其余配置与 tokenizer 文件来自同一固定官方 revision。
