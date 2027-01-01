# Runtime 只读恢复与原 Colab 请求核对 V1

本轮完成了两台已配置主机的健康与资源快照，以及一个有精确原请求 ID 的正常 Colab inspect。没有新建模型、云端分配或科学任务，没有重试旧认证、staging 或 UNKNOWN。

## 已取得的新证据

两台主机均 authenticated=true、reachable=true、status=healthy。固定10秒挑战的 SSH 命令往返观测分别为20.031041ms和14.120000000000001ms；包含认证及远端启动，不是纯网络RTT。内存快照分别报告 MemAvailable=22674316 kB 与6475148 kB。它们不是资源预留，也不证明 Colab/Kaggle 可分配。

原请求 pft971240-disjoint-rankone-native88-colab-v1 经正常已安装入口 inspect 读取。唯一只读进程 exit0；完整stdout6060B，SHA256 4725fdea3bbf406f388d9b94393e959b0f11f3fd986c1df55776dbcc5bfcf8df，恰与原execute公开pin相同。stderr0，EOF、output_complete、output_durable均true。原请求仍REJECTED，错误COLAB_RUNTIME_NOT_TASK_OWNED，provider_terminal_state=not_dispatched，compute_succeeded=false、resource_released=false。没有对该非任务runtime执行或释放；没有新plan/execute。

旧拒绝的公开原件见固定提交76ab1c46c9f78384dea45fc57408f3daef85afcf下 disjoint_rank_one_native88_normal_rejection_v1/NORMAL_REJECTION_PUBLIC_V1.json（blob f6a5b20375ab4a2dba471d36ef6c6811ddbd3ad1）。这次证明原终态当前仍可完整读回，不是对所有Colab资源的新可用性评估。

## 仍未闭合的原身份

原Kaggle evaluate公开原件（blob231d5c7cd78eb6c78fcfb14af8ef7da44b121843）记载0/3 ready、401、rpc_action=refresh、remote_effect_unknown=true。它没有建立新计划。此次未重新evaluate或refresh；没有原server request_id可供精确状态查询，因此只能保留该历史结论，当前eligibility未建立。

环境A/B的目录创建和单文件写入仍UNKNOWN。原公开状态blobdb71d0a3e1c9fdbeb8545870ff921d6eda300650明确未给job handle/file version；A/B派发、下载、编译和模型均0。限定查阅8页共1600项Library ZIP元数据，未定位原私包；这不是整个Library的穷尽搜索或原件不存在证明。未以猜测ID调用status，也未再次mkdir/write/acquire/verify。当前SSH恢复不能倒推旧操作未生效。

## 源码与当前CI范围

本轮实际入口470B/26bb4169…、bootstrap4618B/da2aa3d6…与compute base144607B/63ec061e…已读取或核完整SHA；bootstrap全文、base相关inspect/evaluate块以及adoption的真实分派入口已读。未声称逐行读完base全部144607B。正常inspect对已终态记录直接返回，不重放科学任务。源码快照在私包保全；公开文件仅提供身份及范围。

当前唯一Actions run53157088861/job164609044033属于提交76ab1c46…，工具时钟2027-01-01 15:51:59UTC的最近观察仍queued、conclusion=null、steps=null。没有rerun/dispatch。排队本身不能写成执行失败、实际CPU或模型已开始；后续仍由该同一run收取原件。

## 留存与成本

新H完整start/status/read、health、hardware、相关只读源码和旧公开投影分别保全。私有账户、主机真实名、SSH目标、路径、endpoint/session不进入本公开报告。原inspect stdout与历史pin相同；H公开终态未提供整进程CPU/RSS，保留null，不用工具墙钟或SSH往返代替。
