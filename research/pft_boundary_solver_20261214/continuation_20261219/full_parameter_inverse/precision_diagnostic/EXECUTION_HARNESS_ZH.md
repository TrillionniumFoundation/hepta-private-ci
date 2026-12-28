# 全参数执行精度诊断：可执行注册与部署

本目录现已包含 source-admitted CPU harness、独立外层监督器和一次传输 ZIP。科学诊断尚未执行；本地通过记录仅覆盖 NumPy、mock、源码身份和部署逻辑。原设计稿八文件保存在 `version_history/design_v1/`，不覆盖原科学 11 源或原实验结果。

## 冻结与一次部署

当前 `SOURCE_FREEZE.json` SHA-256：
`67e1262c687cc9d28575f076c3f0de476146b21f2efefd1e32afca6b48242876`。

ZIP 为 `precision_diagnostic_bundle_v1.zip`，62,031 bytes，SHA：
`86d86dbfe7c128d88affd4710aea8542aa81af85b75efeb883a508eb1a018c6d`。

`deployment/LAUNCH_ARGV_TEMPLATE.json` SHA：
`5afe0d2f09e85bda2541adbe501e203fdb55d473ea9188cbb2ccd1b4ee8b5b13`。

ZIP 有 20 个成员：19 个被新 manifest 固定的源文件，加 manifest 自身。原科学 11 项依赖、原 manifest 和原已审阅过程组监督核心完整随包传输；包含 calibration_forward 五项依赖，保留两个兄弟目录结构，不依赖未知的远端临时模块。

外层 bootstrap 先核监督器源 SHA，再核新 manifest。stdlib launcher 核全部 19 项源后，才启动隔离 ML 子解释器；ML 入口再次核 receipt 和源文件，随后编译会导入 NumPy/Torch 的模块。新包不得包含 bytecode 缓存。

固定任务根 `/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219`，新增包、科学输出、监督输出分别为 `precision_diagnostic_bundle_v1`、`precision_diagnostic_run_v1`、`precision_diagnostic_supervision_v1`。目标已存在即拒绝覆盖或自动重试。解包 argv 仅验包和落盘，launch argv 单独首次启动监督器。

原结果 SHA 固定为 `ad2d6ba62ba031f6e453c173a59c5c66a91a7ee8adf5100bcb343652cbfb831d`。原 `full_parameter_inverse_run_v1` 的结果、parent NPZ 和 76 个 J 块只读；每块检查文件 SHA/bytes、array SHA/shape/F64 dtype、覆盖与顺序，并在结束后再查原输入和源文件。只使用已固定两行 [0,1]、标签 [285,190]；parent NPZ 仅物化观测数组，不增加保护或 final 数据 forward。

## 固定观测与完整恢复

|部分|普通 forward 次数|内容|
|---|---:|---|
|父模型开始|4|两次重复，每次 grad/inference 各一次|
|候选点|12|三个固定 epsilon，各正负号、两种模式|
|父模型结束|2|一次重复，两种模式|
|普通合计|18|36 prompts、4,608 input token visits|

另有一次 forward-AD JVP 尝试，内部最多一次 model forward、2 prompts、256 input token visits。原 loader 的两次 readout parity probe 单独报告；不重算 reverse autograd J。JVP 与原 J 收缩使用同一 F32 tangent。若真实环境不支持，记录 unavailable 和已发生的计数，不重试或换实现；固定普通观察继续，但 overall complete 必须为 false。

所有正候选必须复现原对应候选的完整安装 state SHA。安装仍为父 F32 提升 F64、加原方向，再存 F32；正负实际安装增量不假定互为相反数。开始和结束检查全部参数与 buffers 的字节身份，每次普通 forward 检查状态不变；每个候选、JVP 和异常路径通过原 identity 的 finally 恢复。SIGKILL 时不能声称 Python finally 已执行，外层仅报告已观测停止和已落盘证据，原磁盘模型不被写入。

## 数值解释和 artifact

零步模式差、各模式自身余项和跨模式余项分别报告。字段 `cross_mode_remainder_using_current_grad_parent` 使用本次 grad 父观测，不冒充旧数值；另报告本次父观测相对旧父观测、正候选相对旧候选的差异。偶差扣除实际不对称安装的 `J(u_plus+u_minus)`；中心差使用实际 `J(u_plus-u_minus)`。JVP 是一次 forward AD 与已存 reverse AD 的数值交叉检查。

这些数值都不给出整球 Hessian 或均匀导数误差上界，不能把全部余项叫作纯 Taylor 曲率，也不回写原目标残差。是否存在模式执行差异由本次数据决定，不预设 Torch kernel bug。

主 `PRECISION_DIAGNOSTIC_RESULT.json` 保持紧凑；六份逐 tensor 安装记录独立放在 `diagnostic/INSTALLATION_DETAILS/`，主摘要中的相对路径包含 `diagnostic/`。原 1.3 MB 结果不被重复嵌入。

## 成本与监督边界

固定 qualified venv、CPU Torch 2.13.0+cpu / Transformers 4.57.3、4 CPU affinity、4 intra-op / 1 inter-op 线程。原 J 为 225,083,392 F64 array bytes；核验、多遍读取、模型加载、实际 forward/JVP、安装和恢复成本均记录。launcher 与外层成本单独报告。

复用原监督核心 `supervise_full_parameter.py`，SHA
`cfe9ab2665204ff7854792c924442dd70e2f9d724e31838f9129ab23f2e60f27`。
900 秒包含外层 preflight，传给子进程组的预算扣除已用时间。只终止自己创建的 launcher+ML 过程组，保留 leader 直到 group observation/TERM/KILL 结束，最后一次 wait4；reap 后不再按该 PGID 操作。信号处理只登记 flag，每种清理信号最多额外 2 秒 grace。

8 GiB 是每进程 RLIMIT_AS，加每 0.1 秒全组 RSS 采样超限终止；**不是 hard aggregate cgroup cap**，共享页也可能在 RSS 总和重复计数。失败、超时或未知状态保留 partial，不自动重试。组资源与 stop 证据不冒充科学恢复结果。

## 已完成的本地门

作者 9 项检查通过（unittest 0.432 秒，外层 0.978 秒），源码前后身份一致：三项 NumPy 代数、改源阻断、原 J 身份/F64、18+1 与 unavailable/complete 计数、紧凑 artifact 引用、隔离 stdlib mock 子进程、20 文件精确解包和已有目标拒绝。记录见 `EXECUTION_LOCAL_VALIDATION.json/.txt`。完成代码改动后执行 `just fmt` 成功，未要求改变源文件。

独立审阅者另外完成五项 mock/代数检查，核对最终 ZIP、19 源和原 11 源，并独立复跑最终 9 项测试；以其独立报告为准。以上均没有真实 Torch/model/JVP 执行，不能宣称真实 API 已合格或已经得到科学结论。


