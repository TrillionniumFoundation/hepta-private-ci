# E96 科学入口：一个已授权子进程，原 512 行与原工作预算
## 1. 这次只计算什么
本入口只调用已经发表的 `driver_v2/e96_driver.py::execute` 一次，次序为 7103、8207、9301，各 512 行、320 叶。参数值始终为同一原 STEP600；64 维 image_refiner.2.bias 与新增 32 维 image_refiner.0.bias 作为两组求导坐标。旧 64 维逐行字值、三个 moment、四组叶值、15 次 forward 和第 7 号 I hidden 的核对仍由原 driver 原字节执行。
固定 forward MAC 为 992919552；新 reverse API 为 4608，返回 96 个坐标。历史上游 4608 次单列。不得把这 4608 次叫零新增反向；backward MAC 仍未知。三种子完整算术计数仍为 Fraction 1135929、dyadic input 1489920、dyadic operation 67875840、count product/anchor rounding 15360。没有新 LP、Γ/rank/rho 计算、候选形成、端点五门或训练更新。
输出是浮点参考图的新导数和已定义 anchored-cost 延拓的导数，以及一个已保存旧 dual 的新列投影。非零投影不证明扩大空间确有增益；没有一般 NDU、q+ 真梯度、全模态或部署收益通过的声明。
## 2. 固定来源与实际资格
SOURCE_CLOSURE.json 精确列出 57 件既有 core/driver/qualification/qualification-owner 文件，以及 7 件旧原件；运行前后全读核对。原文件不写、不复制修改。实际 imports 的路径另核；复用的 reader/gate 及 ownership.py 都先核字节再加载。
60 例资格已经实际在 H1a2a75524c8-d253-1a45c 完成，Root 核完整结果和 H 终态，发表 a9e12eb9de6a667a3f5a2633236d7d6837b7c056。本入口只读这次固定 RESULT/OWNER_RESULT/MANIFEST，不重跑资格。它核 Root 已观察的 H 投影，不冒称从进程内部再次查询 H 服务。
Root 的实际 connector ref 更新与正常 branch 全文/blob 回读通过，使用 observed_commit、normal_ref_full_content_and_blob_equal、verified_ref_update_succeeded；不伪造 git 进程 exit code。
## 3. 当前 runtime 的显式修订与两个固定虚拟别名
原 14 个 interpreter/package 文件的 bytes/SHA 和 703 个 stdlib/RNG 文件继续固定。libc10.so 原 nlink=3 的缺失与旧失败记录保留；这次要求 Root 先完成恢复，再在 AUTH 中给该单文件的实际恢复 H 及新 nlink=1 身份。其路径、1553824 B 和 SHA9c142dbe5f1c5291e57605586bf22eaa07cd27da720825b1cf02fc2f6eb8047e 固定不变。
只接受 nlink=1；没有 1/3 二选一、目录写权限、下载、安装或自动恢复。原 runtime JSON 仍保留旧原字节，显式修订另列。父进程在新科学前后各流式核完整 runtime；同 SHA 不等于旧链接元数据也没变化。这里没有宣称覆盖所有动态加载的包依赖。
另在父前后两次 runtime 检查中完整读取 `_classes.py`（1786 B）和 `_ops.py`（67363 B）的固定 SHA。child 只对 `torch.classes`、`torch.ops` 两个精确键核各自类型对象、类型 module/name/qualname、模块 name、类及实例 sentinel，以及 sys.modules/torch/真实 owner 中的三方对象身份；真实 owner 路径仍须等于固定 Torch 目录。两别名明确保存为虚拟身份记录，不能冒充真实文件。所有其它模块仍走原严格 resolve/path 门；不泛化豁免 relative `__file__`。
## 4. 真实所有权与期限
Root 唯一派发冻结 REQUESTS 中的稳定 key。父进程新建唯一 ROOT；存在则拒绝，失败不换 key 重放。父进程不导入 NumPy/Torch/model。它复用原 ownership.py 的 fresh ECHILD、Linux/glibc/namespace/SIGCHLD/subreaper 条件；仅从真实 Popen PID 出发观察未回收 leader、核 group/session、最多一次 killpg，再实际 wait 和 adopted ECHILD。
一个科学子进程使用同一固定解释器 -I -S -B，设置 Torch intra/inter-op 为 1，启用真实反向图，核 fegetround。child 的绝对截止为父开始后 1160 s；原 driver 自身 1100/1160 s 相对门保持。子进程最后保存、扫描与 stdout flush 后仍核同一绝对期限。父亲在观察到 terminal 与两管 EOF 时再核命令截止。
cleanup 独立保留实际退出与 ECHILD；父总最后门 1190 s，H 外层 1200 s/2 GiB/CPU100 不变。最后 inventory、fsync 和 stdout flush 后再次核父期限。先写出的 passed 不能覆盖后来的非零退出；最终准入必须有 Root 实读的外层实际 H0、三终态和双 EOF。
## 5. 保存及有界回读
driver 仍执行全部 33 输入首末 66 次完整读取，52592354 B；9 gzip 数据返回总上限 168 MiB，失败路径单独最多 9 个 EOF 探针字节；13 NPZ 的成员/头/展开 64 MiB 门保持原 v2。父只审这些实际账本，不代替 driver 的真实读或假称自己重新解码了输入。
科学 writer 184 MiB 不变。child 的两份 metadata 合计预留 2 MiB；parent metadata 合计预留 3 MiB；stdout/stderr 各 1 MiB，失败可各返回并保留一个超额探针字节；owner events 256 KiB。最终整个新 ROOT（含所有 metadata）192 MiB/64 文件/16 目录；成功集合明确为 27 文件，不使用旧 +10 公式。
child 先保存 18 个科学文件，再 CHILD_RESULT/CHILD_MANIFEST；父完整回读文件并核 child 实际 exit/两 EOF、输入及工作计数、三种子恢复、W 的同 STEP600/21 roles 绑定和原声明范围。父只进行有界整数/规范 record/符号切片检查（最多 20000 个 record，16384 位），没有新增 Fraction、AD、矩阵累积或 LP；不冒充独立重演全部导数。
父不再次解压输出 NPZ/gzip；它完整哈希所有输出，原 driver 的解压/逐行验证及 trace 写入账本另存。child 显式读上限 256 MiB/1000 次，父 2 GiB/5000 次；二者为字节读账，不是内存额度，也不包括 Python import IO。runtime 两完整 pass 共 719 文件/次，源声明为 1052619748 B；相对 v1 仅增加 2 文件/69149 B 每次的实际字节校验，不改变读 cap 或任何科学运算计数。
## 6. 失败、未知及费用
任何失败保留现有结果、部分数组/trace、原始 stdout/stderr 和 owner events；不改旧源、不清旧 target、不继续下一个实验。writer 失败时，CHILD_RESULT 仍尽可能保留 driver 返回的 actual_work/arithmetic；若 worker 未返回/强制中断，未报告成本明确未知，不能填零。完整 H/cgroup 时间/内存/CPU 属外层实际凭据。
程序内部只报告自己的 parent/child CPU 与墙钟、已调用算术、显式返回字节；没有把 import、压缩、整数 GCD 或 Python 内部工作伪装成已逐操作计数。所有费用与是否完成分开。SOURCE ONLY 交付不执行任何新资格/模型/梯度；Root 审阅、发表全读回及实际恢复之后才可能授权唯一科学请求。
