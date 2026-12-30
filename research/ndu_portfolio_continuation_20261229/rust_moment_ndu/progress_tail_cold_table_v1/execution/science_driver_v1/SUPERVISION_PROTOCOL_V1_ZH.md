# 冷表 72 固定案例运行包装 V1

只准备运输；科学须根代理审完后按唯一 invocation 执行。已审资格源 68503a4a…、210 项最终集成 e48b3499…、123 测试与三构建门 e3177ce7…、24,030,840 B ELF 2d6068b0…分别绑定。原 V3 两次 nextest 失败与 V4 两处测试输出修订保留，不重跑旧科学。

RUN_CONFIG_V1 给出绝对 argv，系统 Python -B 进入原 qualification_source/qualify_cold.py，邻接导入正常保留。独立 pipeline/helper 自身使用 -I -S；pipeline 验证 root 审阅的 RUNNER_FREEZE 完整 SHA 和全部运输字节。只创建新的 science_gates_v1，实际 qualification_v1 由原科学入口创建，存在即拒绝。

资源固定：H 外层 330 秒、MemoryMax 512 MiB、CPU quota 100%；科学子树 240 秒，单 CPU affinity、继承 AS 512 MiB、BLAS 线程 1。启动科学前 child 限额函数读取真实 cgroup memory.max/cpu.max/cgroup.procs，自身成员且满足 512 MiB/至多一 CPU 方可 exec。原 native 内部 30 秒/一千万 work、invoke 外部 45 秒不改。

RUN_STAGE 直接派生已通过 V4 的 helper，保留相同组终止顺序，并在独立 OS helper 启用/读回 Linux subreaper。科学 Python 创建一个新 session，冻结 invoke 的 native 不创建独立 session，均同 PGID。正常退出与超时均先无条件 SIGKILL 该组、wait leader、检查该组无活进程、回收收养子进程至 ECHILD，再哈希日志和源。不能证明静止则拒绝结果读取/归档，只保留原文件及包装失败。pipeline 的 285 秒只负责监督 helper，H 330 秒是最后整树界限，不增加科学 240 秒。

启动前后完整核 210 源和 19 个旧公开原件，以及 build receipt、原保留 ELF、资格冻结等控制文件。外层只 hash 旧数值字节，旧值解析与独立参考严格由冻结资格在全部 72 native 原件封存之后执行。无 Torch/模型、旧 kernel/旧基线重跑、训练或参数改动。

固定计数 48 有效+24拒绝、85 Fraction+106 Decimal 全策略。成功需要原 QUALIFICATION 的 passed/execution_complete 和全部五项计数，同时监督退出成功、源和原输入稳定。正收益不是成功门。冷表 setup 和全部查询按原 shared work 计价；旧三档 holding 负结果和原 A 负收益完整保留。物理 wall、声明 work 和包装 hash/归档用时分开。

所有 stdout/stderr、72 输入输出与 receipt、partial、references、原失败均留 ROG，ARTIFACT_MANIFEST 在静止之后逐文件列出，保留 ELF/target 不加入公共归档。本包装不产生重复 ZIP。

路由使用本轮 science_route_v1 原件：Colab 正式 private CPU600 单件 4 MiB、总 8 MiB 与本次 ELF 不相容；不拆片改名绕过。Kaggle 实际通用 private cap 为 64 MiB，不能误用 Colab cap；一次正常 evaluate 的三账户均 HTTP_ERROR/ready=false，无 allocation/science。PROFILE_COMPATIBILITY 引用准确原件，随后请求既有隔离 ROG 路线。根审前 science_calls=0。
