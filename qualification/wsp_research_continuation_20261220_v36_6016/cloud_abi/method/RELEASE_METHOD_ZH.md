# 正常 control-only ABI 发布：实际五项资格与固定请求

## 当前实证

v2 五项新增功能检查已单次全部通过。唯一 child CPU 1.324224 秒、启动至终态 wall 1.366130050 秒；父 bookkeeping CPU 0.162950743 秒。全部 15 行 STARTED/FIXTURE_RETAINED/TERMINAL 与五个完整夹具 ZIP 的每个成员 SHA 已只读复核。SOURCE_ONLY v1 两个负例的构造问题在执行前修正并保留，v1 从未执行。新实验、SDK、网络、账号、注册表写和旧测试重跑均为 0。完整结果 Library ID 与源 pins 在 QUALIFICATION_ACCEPTANCE、FUNCTIONAL_LIBRARY_RETENTION 中。INSTALLER_SOURCE_DRAFT_REVIEW 的 PENDING 是实际五项执行前的原草稿记录；以本文件和资格原件为当前状态。

## 正常版本边界

当前 native registry 原字 19,457 字节，SHA e677b2f18d1cb9a95f8cafd802b69324d00bc1d97278cc890371734863dcca71。此次候选 19,465 字节，SHA f21a77fe04f205897b59ae18de266b5b238c51f8d33f80b89990f7673801dce2。保留 job_registry 全部十个描述符、current、runner、SDK 和所有无关值；不增加重复 runner 的 job release。仅更改 control 的目录、label、stage_registered_runner.py 的固定源 SHA 以及由原算法计算的完整 control SHA。

新目录为 /home/qian-qi/.hepta-colab-releases/private-inputs-phase-chunks-stage-abi-v2，完整闭包 17 件。唯一新生产文件是已资格的 stage_registered_runner.py 8658 字节 / 123960b146bd9d5131f55cd8123432114b4f452cef15dbeb70c7af2ee1de5d54；其余 16 件从当前已正常注册 control 读取并按原字 SHA 复制。新 control SHA 为 5d7aa62c7224db0e9b69c6f7f38cae4d533e137f1d90d12454b0c266fd5d1711。原 dispatcher 的 owner/path/完整源闭包/SDK/runner 唯一性和 schema-2 control/current 绑定检查不变。

## 准备与发布顺序

1. SOURCE_PACKET_UPLOAD_REQUEST_FROZEN 只用正常 h.binary_write(expected_version=absent) 创建普通任务 source ZIP。ZIP 31,553 字节，SHA119b921935a81e614b71dc8d1252d2e793c0ad0698e892b31772cb0252619c5b，16 成员共110,758字节。完整原字正常回读后才进入下一步。
2. SOURCE_STAGING_REQUEST_FROZEN 用 /usr/bin/python3.14 -I -S -B -u - 和固定 stdin，在普通任务目录 create-only 暂存 source-cache；不进入 runtime sidecar 或正式 release。只改变前次已成功 stager 的固定路径、16成员pins、count和两个目录名；八个 I/O helper AST 相同。每成员普通关闭，最终回执 fsync；不声称源缓存掉电耐久。CPU5/6、AS256MiB、FSIZE8MiB、wall30秒，正常进程 timeout45秒，源校验、16件最终全字回读及原durable终态必须完成。
3. CREATE_ONLY_CONTROL_RELEASE_REQUEST_FROZEN 调用已暂存 install_control_once.py prepare。该程序首先复核完整五项原始 RESULT、EXECUTION_RECEIPT、profile、15行case activity、parent/child源pins、协议及两流；资格文件里的 source/17 SHA 必须等于候选完整闭包。再核当前 registry 全原字、原正常 routing map 与当前完整 control、固定账号配置源 SHA。仅创建一个全新17件control目录；全部复制用O_EXCL/no-follow、owner/mode、完整readback和fsync，并以前后 registry/账号源一致收尾，必须输出 PREPARED_NOT_REGISTERED。程序不写registry、读账本、导入SDK或调用provider。CPU10/12、AS256MiB、FSIZE8MiB、NOFILE64、单CPU/nice15、wall60秒；正常process timeout75秒。十二个原合格control-only发布helper AST未变。
4. 只有实际 PREPARED_RESULT、17完整副本和fresh normal registry metadata均核定后，才申请执行 NATIVE_PUBLICATION_REQUEST_FOR_REVIEW 的唯一正常 native CAS。expected_version 是本次真正 read_multiple_files 返回的 opaque 版本，保存于私有准备包；不由脚本代写、不放宽版本冲突、不在拒绝后换接口重投。CAS脚本请求现已具体化，但尚未执行。
5. 原native成功回执及其绑定必须以真实字节另行冻结，再按原 install_control_once.py verify-registered 进行正常只读核验。实际回执尚未产生，当前不伪造读回请求。verify仍核全17闭包、原十个job、候选registry、账号源及原prepared+native receipt。

本包可供前三步静审；实际远端上传/暂存/prepare/CAS均为0。任何拒绝、冲突或unknown都保留同身份原状态；不自动重试或自动回滚。

## 原任务范围

修复只允许正常 stage-inspect 识别明确已资格的新 adapter SHA；不会给原 ConnectionError 创造成功回执。原任务 wsp601614-private-chunk-probe-20261220-v1、原 job 74477ccd-5f61-4924-885b-28a892dfcfba 保持同身份。正式注册核验后可按正常入口只读 inspect/阶段检查，且只有既有门实际通过才 collect/release。不重发原 execute，不补历史阶段、不修改 unknown、无新科学预算；旧 Adam1000 v2仍0。
