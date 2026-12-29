# R349 V2：首错和最终化的最小继任

## 结论与范围

V1 的完整源包 b8788f7e96e351af2489a4d86b2b8797387fde8e 保持不动。Root 已说明 V1 仅 staged，plan 调用在派发前取消，尚无 plan、allocation 或科学入口。本稿只修证据与最终化；科学菜单、统计目标、基线、随机流、阈值与原预算不变。

改变的运行文件为 evidence.py、owner.py、archive.py、LAUNCH.py。PROTOCOL.json 把 create-only 工作子目录从 v1 改成 v2，并增加 shared_launcher_primary_object=true 的故障合同字段。private input 是按新源码重新封装的派生文件。其余 11 个运行 Python 模块逐字相同，其中包括全部 5 个父 Python；理论也原字保留。V1 正文、原 source-before、完整补丁和旧静态回执随包保存。

## 1. 实际缺陷和修正

原 Evidence 已持有科学阶段首错，但 launcher 拥有另一份 PRIMARY。若 owner 在 RESULT 之后构造摘要、序列化或写 stdout 时再次失败，外层可能先看见次错。本次增加可选 callback：Evidence 先设自身 first 原对象，再通知 launcher。launcher 在 owner 开始后所有错误使用同一原对象为权威，后续异常另列。

owner 的 archive entries 构造和 summary 的构造、序列化、写入、flush 全部放进相应异常边界。summary 失败时保留次错并抛出已登记的原对象及 traceback。launcher 的最终 fallback summary 同样受保护；若它再失败，仍保留既有 PRIMARY。摘要正常写成时原流程仍返回非零状态，不假报成功。

原 archive 中实际 close 失败后的 cleanup.append 也可能抛错并中断后续关闭。新增独立 note_cleanup，把 row 构造和追加放进保护边界；先记录原 close 错误，再尝试 bookkeeping。tar、gzip、fsync 与 fd close 独立尝试，不对未知 close 重试。Evidence._close 返回明确 closed 布尔，写入方不再靠 cleanup[-1] 推断成功；记录失败另设 incomplete 标志，不能把未知 close 改为完成。

这些是已选错误路径的保留保证。强制终止、OS 杀进程、地址空间真正耗尽或不可用文件系统仍可能妨碍任何后续记录；程序没有保证硬失败时一定写成完整 receipt，也没有为过门增加自动重试或补采样。

## 2. 单次有界标准库回归

先把回归源码和 15 个完整运行源对象冻结到 ea88933fc10fb78307687d88c1a4e469d12515ca，并全文回读相同，然后仅执行一次本地 Python -I -S -B fault runner。帽为 wall 30s、CPU 20/25s、AS 256MiB、结果 1MiB。

10 个 case 全通过：

| 路径 | 个数 | 核对 |
|---|---:|---|
| Evidence close 为首错、或已有首错后 close | 2 | close 与 bookkeeping 双错、原异常对象身份、close=false、一次关闭 |
| archive body 或 tar close 为首错 | 2 | cleanup 记录 MemoryError 后 gzip/fsync/fd close 仍独立完成尝试 |
| owner 阶段 ValueError/SystemExit/TimeoutError/MemoryError | 5 | 摘要 write 或序列化再次失败，launcher 与 owner 保同一原对象 |
| launcher 两层尾错 | 1 | outer-tail 与 fallback-summary 错误另列，原 PRIMARY 不被替换 |

实际导入的是 protocol、evidence、archive 和 generic launcher 的定义；launcher.main 未被调用。protocol 初始化原 Fraction(1,32) 常量，未调用数值函数。owner.source_snapshot/run 以及 launcher 的 __main__ 节点取自真实源 AST，原函数体不改，以 FakeWork 和 mock_stage 接线。5 次 mock_stage 均立即抛事前异常；真实 Work、sampler、Calibrator、inverse、reference、模型、子进程均为 0，禁止科学模块 import 的门实际保持。测试只读取源并在新临时夹具目录做小文件 IO，不读取真实科学数据。

结果 5474 B，SHA256 639c3d82d2c8db0d95a9e5cc9ffb25a95f09754ab7a1f2e75e35e798c3542f80；内部耗时 0.0660s，原 exec wall 0.4194s。15 个源对象首末 pins 完全一致。完整 intent、预封源码、原 exec 回执和结果均保留。此通过只资格化这些维护路径，不替代 R349 科学入口或 Colab admission。

## 3. 上一轮窄审的其余结论

父 arithmetic.maximum 先 list(values)，故 maximum(menu.values()) 有明确支持。driver 在两 seed 的 critic/全部 float words 冻结并读回后才开启 calibration；baseline 使用训练期选择的同一固定 action，不改成 STOP/max-lower。原 joint-index 字节、统计失败 false/unresolved 和 C9/C10 方向保留。真律 reference 使用同一单调盒内的完整 lower/upper child vectors，不取中点。

源内捕获 BaseException 使正常可捕获的 SystemExit、TimeoutError、MemoryError 进入首错路径；上述回归覆盖其中指定路径。SIGKILL、CPU hard limit 或其他不可恢复终止并不属于可保证最终化的前件，原 550/560 CPU 和 590 alarm 帽未改。

## 4. 下一步入口

Root 按 ROOT_EXECUTION_BINDING.json 更新 private manifest 的 total_bytes/文件 hash，并使用新 LAUNCH.py；manifest 的真实 schema、许可、account、路径和 request-id 仍由 Root 按已安装 canonical contract 绑定。本子任务没有 H、plan、execute、采样、求根、模型或 ordinary ref 操作。R350 独立任务不混入本包。

