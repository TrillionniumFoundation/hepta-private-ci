# 新 r1 正式 plan、末审和唯一 execute 派发

本子目录追加真实记录，保留上级 8957f55e91f8fdaf76e1005fffd1bda972535b75 前置包原30文件不变。先读 ADMISSION_LAYERING_ZH.md 的两层资格，再按原时间顺序读 PLAN.stdout.txt、ROOT_ATTEMPT_ADMISSION.json、ACTUAL_PLAN_VERIFICATION.json、EXECUTE_DISPATCH.json。

正式 plan 由原 /home/qian-qi/.local/bin/hepta-compute 产生，Runtime job 1a2ca0dbdfd-13a23-798 exit0，原stdout4556B、stderr0，目标 cpu/600。真实同次 readiness 为授权的 qiqian、active_runtime_count=0、无blocker、ready=true。它只代表当时正常路由可创建计划，不是实际allocation或目标数值环境通过。plan状态PLANNED，effects/receipts均为空，digest b2ec2d693109ddb003e47af4d9f6c4c1ae51b70532257abd67c99e7c1cf77ed8。冻结源、私有manifest已从正式新plan目录读取，字节与原源/新owner-only声明完全一致；intent与资源contract SHA已独立重算。

root随后明确批准一个完整尝试；准入原件3176B、SHA ed208fcab2f7c8049b26bf5f2772a383ff0578080522c6b70acb1d0a0447ad6b，原件逐字保留。execute仅使用新r1已规划身份，不重新提交旧对象。实际原CLI argv为 execute --request-id b949-quadratic-independent-colab-20261230-r1；Runtime job1a2ca10fb39-13a23-7e0已launched且reused=false，尚待该同一作业/provider的结果。原CLI parser没有execute --json，未添加该参数。

H 1800秒只限制ROG控制面进程，覆盖正常allocate/bind/输入运输、原适配器最长run调用与回执观察；并非把科学预算扩成1800秒。Colab科学子进程仍为wall600/CPU550,560/AS16GiB/FSIZE4MiB/NOFILE64/nice15/单CPU affinity，原入口内部work570不变。process_profile明确cgroup_enforced=false，不声称聚合CPU/RSS硬上限。科学结果仍受原32MiB与每进程1GiB RSS、128MiB数值/工作规则约束。

18个有限控制包括fixture solve；四seed真实hidden cache前向发生在全四seed门之前。全四seed门只先于第一次自然文本quadratic solve。它们全部计入这一次原预算；任何失败不改变seed、lambda、容差、源、输入或预算，不装依赖、不换账户、不重投旧key，不把依赖metadata、dispatch、science_started或fit_attempts当成功。

NEW_OBJECT_DRAFT.json和COLAB_PLAN_ARGV.json保留正式plan开始前的状态。其execute_authorized=false是当时事实；后续唯一授权以ROOT_ATTEMPT_ADMISSION.json为准。CURRENT_EXECUTION_STATUS.json记录本次封存时的真实阶段，未观察的数值计数用null而非虚构0或通过。后续实际结果会另附原始记录，不覆写此派发证据。
