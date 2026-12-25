# R2：已声明 Popen 与其一次性 posix_spawn 后端对应

R1 固定发布为 `2ffb76cd1bd5ef288d8ba2bab92f055013a85513`；原 12 源、原冻结文件、完整云端失败原件都保留。本候选仅修改 `import_policy.py` 与 `RUNTIME_GATE_ZH.md`，不改变模型、请求、四原 shard、资源上限、算子或原依赖初始化许可。

## 已观测的 R1 因果链

唯一 provider job `411a4a29-ebfa-4959-870d-3800fb23ea73` 为 failed / 科学 exit 1，已停止进程组。安装子进程实际 wait 0；科学子进程实际 wait 1；两者均由既定 Owner 回收并最终 ECHILD。原 `Torch → cuda.pathfinder → ctypes.util` 请求 `/sbin/ldconfig -p` 的 Popen 已按白名单被接受；随后 CPython 3.13.18 在其 `_posix_spawn` 后端发出 `os.posix_spawn` 审计事件，旧策略拒绝。这是最早明确失败。失败发生在依赖初始化，实际模型前向 0、READY 前神经调用 0、权重 GET 0、文本结果 0，不是模型质量或 GPU 内存实验。其后日志中出现的永久锁存/清理失败标志保留，不能替换最早错误。

正式释放 H job `1a2a0964f44-d253-e2f5` succeeded / exit 0，官方回执 phase=released；不把 CLI 控制进程 exit 0 写成科学成功。原 metadata UNKNOWN job 不变，未重交。

## 最小修改

仅在原 Popen 的全部阶段、命令、环境、二进制身份、次数与日志检查成功后，保存绑定到当前 Thread 对象的一次令牌。只有同一线程的下一审计事件恰为 `os.posix_spawn`，且绝对 executable、argv、显式 env 完全一致，才准许作为同一次 Popen 的后端。每次审计先弹出令牌，因此错误、重复或中间事件不能再用。阶段转换也清除令牌；相对 ffmpeg、未声明 Popen、spawnp 不获得新许可。Thread 对象代替可被复用的整数线程号。匹配事件单列，原 process_attempt 只记一次，8 次 ldconfig / 1 次 ffmpeg 上限不变。

审计日志异常仍锁存为失败；日志失败前不授令牌。本修改不是全面放行 spawn，也不是 OS 或原生系统调用沙箱。R2 的实际 CPython 3.13 依赖初始化仍需新冻结版本的真实运行，不能从有限事件方法回归推出。

## 有限回归的实际范围

固定 checker SHA `538c7c213eda5324e5b9f5d64d9eae744b7ffe1f165bfb16d74668c14efc9c90`，以隔离 CPython 3.12、禁止 pyc 写入和独立空 pycache 执行一次。原工具 chunk `448fda` actual exit 0；真实子进程 wait 0、0.214369923999584 秒；15 例全部通过，12 源前后相同。完整请求、stdout、stderr、实际 wait、原工具返回、结果均在 `event_regression_v1/`。

15 例覆盖：正确即时后端；不同绝对路径、参数、环境、相对路径；无先行 Popen；重复 spawn；另一 Thread；中间审计事件；阶段转换；spawnp；未许可 Popen 无法授予；错误尝试消费许可；原 8 次上限；日志失败不授予。这里直接调用事件处理方法，不安装审计 hook、不启动这些声明的子进程、不 import Torch、不调用模型或 GPU；测试宿主使用一个 Python Thread 仅核线程身份边界。实际 spawn 0 不包括运行 checker 自身的外层进程。

## 保留原件

ROG 原完整包：`/home/qian-qi/.cache/ndu-omni-fulltext-282018167c22-v1/artifacts_v1/ndu_full_evidence.tar.xz`，1,871,292 B，SHA `62a4c4c1477add3df9608fc517c7fc43a606e4c597c654d906dfc85e54cb8413`。其 97 个普通成员、2 个完整 manifest、4 套 source/input 身份及安装 target 首末已由另一个只读保存字节检查核验；该检查通过不等于科学通过。

R2 仍为待发布候选，未分配 GPU、未运行模型、未更改 R1 输出。新 cloud 运行需根代理完成新源发布、实际 Git 回读和相应授权。
