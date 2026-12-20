# 固定 actor 候选实验的 desktop 执行与原件回收合同

本目录只封装已经冻结的科学实验，科学 Git 为
`5e56beb48a89cdb562252139adc502dea5ba3f43`。没有修改九份科学源、
1,920 个名义候选槽、677d 起点、95899 原始 32 项 floor 或选择顺序。
本合同自身与 `desktop_ops.py` 必须先经 ROOT 审阅、推送并核同 Git 字节，
然后才允许一次准备和一次科学 dispatch。当前文件不代表已经运行。

## 原件身份与现存环境

`LOCAL_FREEZE_VERIFICATION.json` 记录本地九份科学文件与固定 Git blob 的逐字节核同，
以及 212 份输入原件的大小和 SHA256；总输入为 29,678,175 字节。
`DESKTOP_PLAN.json` 把这些身份映射到现存 desktop 原件，只有 `train/floors.json`
需要从已固定的 `quality_measures.json` 取 `fixed_floors` 字段并按既定 canonical JSON 编码。
`SOURCE_TRANSFER.json` 仅传输九份已冻科学文本，212 份已有输入不重复上传。

固定 Python 路径：

`/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python`

独立资格原件在 `../runtime_observations/desktop_torch_readiness/`。
job `1a290e88efc-774e-a571` 已成功验证 Python 3.12.3、Torch 2.14.1+cpu、
NumPy 2.4.6 与 Python SHA256
`665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a`。
该探测没有做模型 forward 或训练。实际实验仍须在运行时再次核对 Python 身份、
Torch 版本、2 GiB cgroup、单 CPU 配额，以及 intra/inter-op 都为 1 的实际回读。

本实验复用固定 CPU 数值实现，不安装依赖，不向其他宿主转移科学运行。
Portfolio 先占用 desktop；只有 runtime_recovery 明确释放后才开始本实验的准备与科学进程。

## 唯一操作身份

| 项目 | 固定值 |
| --- | --- |
| host | `desktop` |
| 新任务目录 | `/home/qian-qi/HeptaRuntimeTasks/ndu-3179-actor-budget-boundary-20261219-v1` |
| 封装源 | `/home/qian-qi/HeptaRuntimeTasks/ndu-3179-actor-budget-boundary-desktop-20261219-v1.py` |
| 计划文件 | `/home/qian-qi/HeptaRuntimeTasks/ndu-3179-actor-budget-boundary-desktop-plan-20261219-v1.json` |
| prepare key | `ndu-3179-actor-budget-boundary-desktop-prepare-20261219-v1` |
| science key | `ndu-3179-actor-budget-boundary-desktop-science-20261219-v1` |

封装源与计划文件只通过正常 `h_binary_write`、`expected_version="absent"` 创建。
若调用失联，先读对应路径、版本和字节身份以确定结果，不覆盖未知文件。
所有远程进程只通过正常 `h_process_start`，采用计划中的唯一稳定 key。
未知启动结果须沿同一 key 或已返回 job_id 查询，不生成新 key、任务目录或第二次科学运行。
不通过 shell、后台守护进程或其他权限入口重新发起。

操作进程参数为固定解释器的 `-I -B` 加封装路径，以及 mode、
`--source-sha256 <已冻结封装的实际SHA256>`、`--operation-git <ROOT推送的40位commit>`。
后者是声明身份；真正 Git 绑定由启动前逐件 `git show` 字节核同完成，不把字符串参数冒充验证。
六个原生线程环境变量全部为 `1`，即 OMP、OPENBLAS、MKL、NUMEXPR、BLIS 与 VECLIB 对应变量。
两模式的外层均要求 MemoryMax 2,147,483,648 字节、CPUQuota 100%、nice 15。

## 准备阶段

prepare 外层超时 120 秒；stdin 必须为完整 `SOURCE_TRANSFER.json` 原始文本。
程序严格核对 transfer、plan 与自身 SHA256，再在不存在的新任务目录中复制九份源和 212 份输入。
输入原件按固定路径读取，拒绝符号链接、非普通文件、多硬链接、尺寸超限、读取期间身份变化或字节不符。
所有目标文件为 create-only 独立副本，不是指向旧输入的硬链接。
每份源与输入必须重新核对；所有原生输入也要再次回读。

只有正常外层 exit 0、`PREPARE_RESULT.json.complete=true`、完整 9/212 字节身份一致后，
才能发出 science。准备失败不会补齐后继续，保留失败结果和现场由 ROOT 判断。
prepare 没有导入 Torch、科学 worker、模型、评分器或候选生成代码。
原件预哈希会读到 dev 文件字节，但不会解析成开发集分数或用于候选选择；
科学脚本仍在 durable `selection.json` 之后才解析 dev 数据。

## 唯一科学阶段

science 外层超时 960 秒，唯一子进程超时 910 秒。
科学脚本自身原合同仍为 work wall 840 秒、publication wall 900 秒、CPU 840/841 秒；
外层余量用于逐字节复核、失败记录与收集，不扩大候选或科学计算预算。
封装只运行一个固定科学入口；不重新运行局部候选，不接纳失败时的部分 best。

启动前再次核同全部九源与 212 输入，并 create-only 写入 `SCIENCE_DISPATCHED.json`。
这个标记只证明派发已尝试，不能独自证明子进程确实启动。
已有标记或 `run_01` 都会阻止第二次派发。
子进程保留 runtime 监督的进程组；封装不建立 detached session，超时或异常会终止并回收子进程。
结束时核对本 cgroup 没有新增残留 PID。

成功科学结果必须有原始 `RESULT.json`、完整候选计数 1,920、退出码 0，
以及恰好覆盖所有生成文件的 `ARTIFACT_MANIFEST.json`。
COMMIT 必须同时有 `accepted_new_checkpoint=true` 与完整独立重新生成验收通过；
HOLD 必须保留原固定 677d checkpoint。
选择过程、逐候选日志、64 份 activation probe、train/dev 独立读序和完整模型验收均由
九份冻结科学文件规定。本封装不增加或删除任何科学准入条件。

原始科学失败仍是 FAIL，封装不会把退出成功、部分候选或有效的压缩包转成科学成功。
所有科学后置检查通过后，还需重新核对科学源、输入、封装源与计划字节没有改变。

## 原件收集与接纳条件

科学文件上限仍为 64 MiB、单文件 4 MiB。额外封装只允许最多 256 个科学普通文件，
最多 300 个归档成员，归档上限 80 MiB；超过上限为失败，不删减输出。
`RESULTS.zip.xz` 保存 `run_01` 全部文件、九份科学源、封装与计划副本、
prepare/precheck/dispatch/execution 记录、原始 stdout/stderr。
已有 212 输入以已固定身份引用，不再次嵌入归档。
ZIP 采用 STORE 后 XZ 无损压缩；`COLLECTION.json` 保存压缩包、解包 ZIP 与每个成员的完整身份。

`EXECUTION_RESULT.json` 在压缩前写入，因此它的 complete 不包含随后压缩是否成功。
完整接纳还必须要求外层 exit 0、最后 stdout complete、`COLLECTION.json.complete=true`，
以及回收后的压缩包、ZIP 和每份成员全部身份核同。
若科学失败，仍尝试保存并收集原件；若收集失败，正常原生路径上的已有文件保持原样。
传输或存储中断不授权重跑科学计算。

回收使用正常 `h_file_info` 和 `h_binary_read`，每块最多 64 KiB，所有块绑定首块版本。
本地新输出目录保留 tool receipt、完整原始日志、压缩原件和逐成员校验记录。
有界本地解包后进行只读独立审阅，再交 ROOT 发布。任何失配均不接纳 checkpoint。

## 结论边界

这是固定原件上真实共享 actor 单词权重更新的有限候选实验。
生成器与 foundation encoder 没有训练；COMMIT 也不证明全局最优、完整 binary32 cell 枚举、
总体分布改善、新开发集泛化或 strict uniform B。
如果结果 HOLD，不放宽原 32 floor，也不扩大本轮候选；后续表示结构改动须另立冻结合同。
