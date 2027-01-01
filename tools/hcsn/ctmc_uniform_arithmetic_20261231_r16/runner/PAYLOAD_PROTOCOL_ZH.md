# R16 明文源码与普通输入材料构建合同

## 来源与范围

本构建器固定科学七源 e793d03d54cda792fd7f1e3da968bb2ba7a1db3f、SOURCE_MANIFEST SHA d393776a3b3eb8752e92d2d41a5227745992ba3cbc03893a772c85ae99179ee4，以及修正后单进程 runner 3ab8153a16c6c0c70a9e9465d82fb3575143117b / RUNNER_MANIFEST SHA 3f45f2f5bddce1cc98a35bd089cee2063849b97313ee0d68dee445b183a1f1d6。构建只复制、哈希、解析新生成 payload 的语法；不导入科学源，不执行 bootstrap/wrapper，不计算 Poisson 或模型。

唯一普通输入是完整 R10_RESULTS.json：3738658 B / 961301cf881eb132a0588cf6a1481eac84b77ac68d96ffa0db95facf498e4221。构建时原件与副本均读回，单件满足正式 4 MiB 门，总量满足 8 MiB；输入不嵌入源码、不压缩、不拆分、不经 URL 下载。来源原件仍固定 Git 44bd56b4254a079c9e5274866e53c2ae9612b92d。

## bootstrap 与同 PID 执行

生成 payload 是不超过262144 B的明文 Python，包含11件已固定源码/文档/清单。最早 bootstrap 入口安装默认并解阻塞的 SIGALRM/SIGTERM，整个本方程序60秒，AS192MiB、CPU45/50、FSIZE4MiB、CORE0、实际单核。输入与每件源校验和完整物化后，记录 exec 意图，调用 os.execv(sys.executable, [executable, '-I', '-B', wrapper, ...])。exec 不创建子进程；沿用同 PID、资源和 HCSN_R16_ENTRY_MONOTONIC。wrapper只能设置从该原起点计算的剩余秒数，不能延期。bootstrap意图收据不是 wrapper成功或科学成功；执行后须核 wrapper PID等于 bootstrap PID、完整 acceptance、外部权威终态和正式收集。

bootstrap只用 sys.platform 与 os.uname() 五字段记录环境，不调用 platform.platform/processor。源门前实查没有科学模块/NumPy。默认信号强杀会丢失未落盘后缀，不能宣称原子保留未写完目录；已有目录/receipt拒绝重放。

云使用正式 HEPTA_PRIVATE_INPUT_ROOT、输入与进程 attestations、实际 payload SHA 和 request绑定。ROG候选按已审固定 BASE 下持久路径，实际CPU0/cgroup由wrapper验证；只有正式云准入明确不可用后才另冻ROG元数据材料与唯一计划，不能复用云 UNKNOWN 开新科学身份。

## 正式 artifact 声明

用户声明只列12个 R16_ARTIFACT_00.zip 至11.zip、R16_RECEIPT.json、R16_BOOTSTRAP_RECEIPT.json，共14件。hepta-input-attestation.json 与 hepta-process-resources.json 是正式 provider自动添加的系统保留名，不能重复作为用户artifact传入计划。最终 provider清单应为16件。构建收据分别保存 user_artifacts 与 reserved_artifacts_added_by_provider，避免把二者混成重复的计划参数。

原始输入不重复收进输出ZIP；已完整Git保存的原件身份及执行前后hash单列。现行wrapper12卷、每卷3MiB、科学文件3MiB−8KiB、总30MiB/31MiB、30秒科学及60秒总门均不变。

## 材料成本与失败

构建器单进程25秒ALRM、AS192MiB、CPU20/23、FSIZE4MiB；外层 H准备请求最多35秒、256MiB cgroup，CPU2，和任何科学CPU隔离。源读取、整件输入复制、payload语法、前后身份分别保存started/completed。普通异常保存已算前缀；OS强杀仅承诺已fsync收据。源物化/构建及正式计划成本独立记录；当前没有R16科学执行或账号预留。
