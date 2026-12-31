# ROG r3 冻结四种子尝试：缓存身份门拒绝

## 实际结果

本次唯一请求 b949-quadratic-independent-rog-science-20261230-r3 已实际执行并以 H exit_code=2 结束。原运行不是超时，H 明确给出输出完整、持久、终态已发布；outer guard 实际耗时 **17.132886015 秒**，accepted=false。这不是四种子比较通过，也不是四个种子分别失败。

原 18 项有限数值、输入和资源控制实际全部通过（原 stderr 内 Ran 18 tests in 0.490s / OK）。科学 worker 进入种子 **2941** 的前置校验，完成 **100 次**训练隐藏层前向，然后在未修改的 original train cache cache_sha256 身份门被拒绝。种子 2942、2943、2944 尚未进入科学 preflight；自然文本 quadratic **拟合尝试为 0**，runs=[]，四种子比较未完成。

| 原门 | 实际观察 |
|---|---|
| 原输入文件 | 28/28 大小与 SHA256 匹配 |
| 原包与七份 guard 源码 | 启动前原 SHA 全部匹配 |
| 独立环境 | 16672 条、850057682 个普通文件字节与原 manifest 匹配 |
| 线程 / 实际资源 | BLAS 2、Torch 2、interop 1；affinity [0,1]；H CPU 200000 100000、Memory 17179869184 B |
| 原 checkpoint state | 实际 train-forward 前后均为 c76ac6a55f54fae3793122f5b318ec8b5ac0f6eb8c0fa659916782a697e499b2，无梯度 |
| 原窗口流 | 800 行、51200 target exposures、原语料偏移和 a93989c64e4f9ba6e122a6748496852f858936aabf433521a2ea78fb66af1024 匹配 |
| 新生成 train cache | float32、6963200 B；原摘要不相等，因此停止 |
| 原期望 cache SHA256 | a2fdae3e1a334b5af99f29ce9da6c70e953a50f12adde34dcf5b423f5795b5cd |
| 实际 cache SHA256 | 5d97e29d1a974e0e9ac5284cd5b91c46070e25a6832f03e49dc897e52347faa3 |
| 拟合 / 比较 | 0 次自然文本 quadratic fit；0 个完成比较 run |

错误原文在 originals/output/quadratic_RESULTS.json 与 quadratic_PREFLIGHT.json。SUPERVISOR 的 science_started=true 只说明 worker 已启动；实际 100 次 forward 和 0 次 fit 以 worker 的具体资源/阶段记录为准。quadratic_worker.stderr.txt 只含 NumPy 配置展示建议安装 PyYAML 的 warning，它不是本次首错，也没有因此安装依赖。

## 终态与原件

科学 H job 为 1a2ca8a8680-13a23-1933，request digest 为 4e7b02978b169ef3a23ad69f73193d39a58a3f6c14e5db38eb8d6fa19e78a710。runtime/science/ 保留原精确参数、launch、status、read 回执，以及按原 hex 恢复并核对的 stdout/stderr。原 600 秒 outer 与 570 秒 shared internal deadline 均保持；本次在限额内主动失败。未重用 launch，未自动重试。

实际 session leader PID 3733488 / start_ticks 18654269 / boot 69c5abfe-76b9-49a0-8802-2aa64b936aa4。原退出后检查没有 group 成员或 survivor，没有 cleanup error。该结果仅说明本次已观察进程会话清理，不扩展成通用对抗性沙箱保证。

接收矩阵仍为原 29 个输出名：13 个存在，16 个四种子的 status/moments/readout/validation 文件不存在。guard 七名中五名存在；INPUT_ATTESTATION_AFTER.json 和 ROG_GUARD_LATE_FAILURE.json 确实不存在。因为科学 child 非零分支没有运行完整 after 检查，**不声明源、输入、安装环境在 child 之后已复验**。后置 attest 缺失不能被改写成成功；整体验收已由 H exit2 与 FINAL false 拒绝。

SCIENTIFIC_ATTEMPT_ORIGINALS.zip 为 **23797 B**，SHA256 **aeb11fe68af0a1436fc7526b9d0ccf79af0a85e1b74e7b490a36951f2f21deba**。19 个 ZIP 成员包括 18 个实际原文件（71513 B）及一份原收集 manifest。CRC、36 名逐项 present/absent、全部存在文件的大小与 SHA、四份先前独立直接读取、最终 stdout 与原 FINAL 内容均已核对；具体在 EXECUTION_VERIFICATION.json 与 EXECUTION_INDEX.json。

收集是独立 terminal-only 作业 1a2ca8e23de-13a23-19b5，只读原终态文件并 create-only 写证据 ZIP；其 exit0 不代表科学成功。collect_terminal_originals.py 和 runtime/archive/ 保留这一操作原文与终态。普通 GitHub 返回的 base64 使用换行包装；本地初次 verifier 对包装换行严格解码失败，随后仅剥离该传输空白再核原 Git blob/SHA。没有改任何原文件，也没有重跑科学、18 个控制或模型 forward。

## 来源与边界

- 科学冻结源码：67bb141d8ba2049f3b9130535650645fb44ac616。
- r3 七份 guard 源：c07bc55658c9a5e7bdc044b6704db884390d5e59。
- reader 与两项实际 session 资格：a58bcde4982fdfffa2b957c059778c7f12d31487。
- 最终准入：4b83c9c81621a8975cd2b109bfc18ed53711ccd4；APPROVED_RUN 原 7559 B、SHA256 463825667d8912d12828716ce13314a715b48063813fc80ae11e9a90359461ba。
- r2 排序误拒绝仍在先前独立证据提交 63ba827f7bd51d509576cba471b060b26d2607cb；本次没有覆盖该失败。

缓存摘要不相等不提供逐元素误差大小，不能据此断定是浮点算术、顺序或序列化中的哪一种原因。原源码/缓存生成顺序、模型 mode、环境与实际留存数组的只读诊断将另行记录；不得从 SHA 推断误差或通过修改容差/参考缓存把本次改成通过。当前结果不支持 BP 替代优势、完整 foundation model、奖励资格或模型质量增益。

证据目录只记录已发生的同一次完整尝试。任何后续模型前向或新科学对象都需要独立的明确范围和预算；此目录没有重新执行授权。
