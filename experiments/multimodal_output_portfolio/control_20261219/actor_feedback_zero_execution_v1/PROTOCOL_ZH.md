# Zero residual V1：一次 desktop 执行与原件回收

本目录只负责已冻结科学协议的准备、唯一启动、终态保存和独立只读验收；不修改科学源、候选族、阈值或预算。科学目录为 `../actor_feedback_zero_v1/`。最终源码提交、8 件源 SHA、212 项资产 SHA、完整路径、资源和唯一 key 写入 `DESKTOP_PLAN.json`，该文件与源码一起由 ROOT 审阅后发布。

## 正常入口与串行窗口

使用 HeptaRuntime 的正常 `process_start/status/read`，host 为 desktop。原有 Py3.12.3 / Torch2.14.1+cpu 解释器位于 `/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python`。不安装依赖、不改原 venv。

原 212 项资产直接只读复用 `/home/qian-qi/HeptaRuntimeTasks/ndu-3179-actor-budget-boundary-20261219-v1/assets`；新科学与输出位于独立 `ndu-3179-actor-feedback-zero-20261219-v1` 目录。prepare 不运行 Torch 或科学模块，只创建新目录、写入固定源码、逐项检查既有输入。science 再核对全部 8 源、212 输入和实际资源，才发出唯一 child。

必须等 runtime 管理者释放 desktop 的安装/重计算窗口。科学调用唯一 key 为 `ndu-3179-actor-feedback-zero-desktop-science-20261219-v1`，准备调用唯一 key 为 `ndu-3179-actor-feedback-zero-desktop-prepare-20261219-v1`。每次请求先把完整 intent 保存到本地，再调用 API，再保存原 receipt。状态未知时按同 key/原 job 查询，不换 key 重发，也不因为传输错误扩展科学范围。

## 固定外层行为

运营程序沿已执行的 actor budget 操作源作小幅改造：原资产不再复制；源域改为本轮 8 件；child 入口改为 `run_zero.py`；成功门改为完整零初始化资格。运营程序不会导入新模型或 Torch。

prepare 限时 120 秒；science child 限时 910 秒、外层 960 秒，2 GiB cgroup、1 CPU、nice=15、六个原生线程变量均为 1。科学代码内部仍遵守其独立固定的 CPU 840/841 秒和 wall 840/900 秒。child 与运营程序留在同一个正常受管进程组；程序读取实际 cgroup，结束后确认没有新遗留子进程。

新目录和结果使用独占创建；`SCIENCE_DISPATCHED.json` 是尝试标记，不单独证明启动成功。标记存在或输出目录存在后禁止再次 dispatch。实际 child PID、退出码、耗时、stdout/stderr、资源与后置身份核对由运营结果记录。

外层成功门必须同时看到：正常 child exit 0、`ZERO_INIT_QUALIFIED`、16 完整树、1216 payload、148 次策略前向、4 个 backward、原 32 floor 保持、400 字节零 component、0 optimizer / 0 update / 0 candidate，以及完整 manifest。没有策略改进或部署接纳声明。失败状态不重分类。

## 完整原件与独立核验

每件科学输出最多 4 MiB，总量最多 64 MiB，科学普通文件最多 256 件。运营程序把所有已生成文件、日志、运营原件、8 件科学源、过程结果一并放入无压缩 ZIP，再以 XZ 无损封装，归档上限 80 MiB；原输入不重复归档。失败或部分生成同样回收。

回收端先固定远端文件版本、字节数与 SHA，再分段读取；网络错误仅对同版本/offset 继续。只有完整归档与 COLLECTION 清单每一项均按大小/SHA 核同后才解包到新本地目录，禁止覆盖旧原件。操作 receipt、原 stdout/stderr 和完整 XZ 均保留。

`audit_zero.py` 是 stdlib-only 的独立后验只读检查，不导入科学模块、Torch、生成器或 scorer，不重新 forward/backward。它核全部来源和输出原件，按精确 Fraction 独立重算 144 个 Hamilton 分配及路径整数 law、32 个原质量 floor，逐字比较全部 1216 payload；按保存的前向词和梯度词独立检查 4 个局部连续导数，还确认实际消费的 F32 特征在固定训练域产生 40→64 类划分。其 F64 公式比较不是新的微分误差严格界，也不是 Hamilton 目标梯度。

科学文件中的 Git 参数与本目录的 operation Git 参数均是记录声明；ROOT 在上传前对固定提交逐件 `git show` 核同，并保存 binding 原件。不能把声明本身称为自动 Git 验证。完成后由 ROOT 发布完整结果及局限，再讨论另行冻结的有限参数提案。
