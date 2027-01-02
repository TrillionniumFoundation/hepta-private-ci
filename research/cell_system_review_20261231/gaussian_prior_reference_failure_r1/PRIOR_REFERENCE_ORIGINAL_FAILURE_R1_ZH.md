# Gaussian prior reference R1：原失败及修复

会话日期为2026-12-31，America/New_York；原GitHub UTC时间2027-01-02保留。

## 原件

原run53287665678、attempt1、head dd52ca88ae20d740c6ea8e1f6b38b16fd9d67fef、job165024718714已失败。环境冻结成功；Materialize失败；保管和上传成功。唯一artifact18462284728：6491053 B，SHA256 df7c41fdcf47f53ecbd6a3a1995ba975855567d86a369e4115f51efaf611eac2。Root已核全部393成员CRC/SHA，未压缩成员总额6373729 B；原API JSON、41410字符job日志与ZIP均保留。

## 原因一：父目录未创建

原785 B stderr显示stage_runtime.py:68的OUT.mkdir在创建stages/reference时遇到FileNotFoundError：工作准备未创建stages父目录。Root全文读了prepare_actions.py、stage_runtime.py和materialize_reference.py。失败先于planned_cases/reference_words/oracle_lift导入及输入生成；参考标准例、word operator、数值oracle、HIA compile、native和owner调用均0。环境probe、原服务启动和控制执行实际发生。

最小修订在准备阶段create-only地创建stages父目录，具体stage仍create-only；不在旧目录原地续跑。

## 原因二：成功终态谓词也阻断了失败清理

原终态为MainPID0、ExecMainPID2417（原PID）、ExecMainCode1、ExecMainStatus1、failed/failed、Result exit-code、空ControlGroup。原MemoryPeak6406144 B、CPUUsageNSec56935000 ns，属于失败服务，不是算法性能。

控制器持有原invocation、pidfd及cgroup目录fd，但identity对空ControlGroup只认成功active/exited/exit0。因此主路径失败后，finally中的stop_original再次被同一谓词拒绝；原SERVICE_CLEANUP_FAILURE_R1.json保留。原主进程已退出不能替代原cgroup闭合，本次没有scope-closed资格。

后继应只在清理路径接受已绑定原服务的失败终态，仍检查Id、Description、InvocationID、原PID/pidfd和持有的原cgroup；成功资格继续要求原成功终态。实际empty/removed核对保持，失败计算不获成功资格。

Root在待执行ACT的同源retained_service.py确认相同缺口，已要求其首次preparation前同步修复，并更新函数复用计数。

## 后续

原R1失败保留；数值Core、51标准例、后续78-call计划、误差与资源口径保持。修订将以独立R2冻结审阅后执行。native接受仍false。19文件结构门独立推进。此次原件读取没有新科学、编译或native执行。
