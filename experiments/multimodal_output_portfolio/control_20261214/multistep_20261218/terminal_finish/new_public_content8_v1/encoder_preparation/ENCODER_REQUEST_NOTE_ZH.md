# 精确编码请求：仅新 8 的真实 CLIP 与 encoder

源绑定 root 已发布完整 commit `7581f7a786372f26543de45f2ebab39d6fad2f9b` 的全部七文件；不更改程序字节。launcher 内的七个 Git blob 常量逐个核查 stdin 所携带的精确源码，之后才写入新的 create-only 目录，再 `exec` 原有 venv 的隔离 Python 执行 `encode_new.py`。不依赖当前分支内容、网络安装、Git checkout 更新或新的模型下载。

目录固定为 `/home/qian-qi/HeptaRuntimeTasks/ndu-new8-encode-7581f7a7-81f0-v1`。新任务仅有一次 batch8 CLIP 和一次 batch8 encoder，没有 decoder、policy 拟合、评分或 generation。原模型/源/依赖与图像来源在导入和调用前按已冻结协议校验，实际 root forward pre/post hook 分别计进入与完成。原噪声/epsilon 复用旧 receipt 绑定的字节；不新抽样。

资源请求为 outer360s、source300s、aggregate MemoryMax4GiB、CPU100%、nice15。launcher 只读当前 cgroup 的 `memory.max` / `cpu.max` 和进程 nice 并要求实际匹配，不改变 quota、账户或机器设置。记录实际限额、隔离选项、全部 source SHA、原 stdin SHA；运行全 stdout/stderr 与 exit 由 H durable process 保留。任何失败或 unknown 均仅调和原 job，不重发科学请求。

正常 Colab route 的实际 readiness 与原大权重输入合同缺口已在前序固定证据中记录；这份请求使用已验证的原 CPU fallback，不以 CUDA 替代 CPU 对照。授权只需 root 对精确 source/request 的审阅；不另向用户索要已给出的研究授权。

对已发布 DESIGN 第3阶段措辞的澄清：这里的 collector snapshot 与核实的 prefix 计费不是线上共享 owner。采集器不会调用 shared-owner begin/commit；snapshot_revision 的 0/1/2 不代表 owner 的 0/2/4，不恢复可花预算。

稍后 generation 精确请求必须绑定最终旧8训练结果文件的 SHA，并由 root/本 agent 核对该 freeze 确实包含实际 head0/head1 系数字节 SHA；只绑定训练规则或源码 manifest 不满足要求。新8 blind decisions 也必须先固定完整回执，再另行冻结评分请求。此 encoder 请求完全不启动以上后续阶段。
