# NPU 032 无线最小接线候选

## 状态与边界

这是供根协调器审阅和串行执行的 HOST 源码 overlay。**实际 030→032 安装与原 Calculator 030 的最终应急释放、journal 归档均已绑定并通过 HOST 消费。**该安装原件为 207423 B / acafe974f91587f92654cf65a064f5d01cb861e15692cfcfd6e5608bb98a5293。没有任何 NPU 手机执行；根协调器后续仍须串行安排完整 fresh idle、真实 Binder 和 test v2→v3 安装。数值入口继续要求实际 test-v3 安装回执。

本次没有手机命令、JNI 执行、SDK 或 probe 重编译。原测试 APK v3、两套 same-owner r6 JNI、12 个已 staged 输入、原数值容差和原 deadline 语义全部保留。6 组后端尚未取得手机数值或性能资格；scalar FP32 HTP 也没有被改称 HMX。

## 实际 HOST 验证

source-check-r1/RESULT.json：5065 B，SHA256 4d646b1586509cc2cf768064e6c37d09e72df10d9110b031fb13f5b953dde121。
作业 1a2d4457430-5600-39bf：52 checks、10 expected refusals 通过，subprocess/phone/native 均为 0。

随后 actual-binding-r1/RESULT.json：2757 B / 664f45e837099d1f5c9366c231eeb46d8c5d7131348b8312df7e92dd881777d2；作业 1a2d44aa7fc-5600-3a42，8 checks / 3 expected refusals 通过。它仅核验新增的真实032安装 pin、完整 HOST 资格合同和安装专用输入，没有重复原数值套件。初轮 pending admission 的原件保留在 source-check-r1/admission032.py。

初轮检查针对本次变化：固定无线 selector 与硬件标识分离；每次命令内的 serial/boot 守卫；唯一测试 APK 的实际已校验文件描述符；原锁、latch、四选择文件、数值判定、原 owner 恢复代码的 AST 保持；原 r4 native/test/staging 合同尾部逐字保持；缺少实际安装或释放证据时拒绝。没有重复原完整 JNI/Java/HOST 资格套件。

ACTUAL-RECOVERY-PROOF.json 的 78 个原始文件引用来自实际 r4 pure consumer，结果 1515 B / aa03fcb7e541d708c7fbe45ee60ebd0cb9bca34a418b1cb62b1991f0673999e1。原 cleanup 失败继续保留，ordinary_original_cleanup_succeeded=false，NPU latch 未触碰。

## 不可变依赖和交接

运行根目录为本文件所在目录。operator_entry.py 先校验本目录 SOURCE-MANIFEST.json，再核验同级 instrumentation-owner-operator-source-r3 的完整固定 Python 清单，随后导入本次改动文件和原 r3 未变 helpers。

- 本次 SOURCE-MANIFEST.json：2074 B / 2e2fd041820b41348fc80802d707eb8217d548b8782552338a50e2f3b16fa7e5。
- 原 r3 SOURCE-MANIFEST.json：7257 B / 260f63fefe2a8a80ccb4d5e6e1b5b242efe7278f9c525c2d4cd88a998fa15219。
- 原 r4 qualification_contract.py：8427 B / 6f444afc71bf8b4478304d7e1d5c89fe5a5146f8e733a7c77b44549d4469ba47。
- unchanged test APK v3：541276 B / 430a807ad913436c714d6af52b8a59f10882df5258074cc4577f6181e895d1f1。
- 已准备主包 032：110232224 B / 7b12bdeb85afb65175d817ae82ad7d62e8986b5562f7be5f2f943a2102721905。

SOURCE-BASIS.json 和 DELTA.patch 记录五个派生文件及旧基线；admission032.py、wireless_transport.py、prepare_operator_input.py、operator_entry.py 是本次新增接线。derive_overlay.py、check_source.py 和 check_actual_binding.py 是 HOST 构建/检查源，不应在已经交付的目录再次执行派生或覆盖文件。

## 无线调用与测试包安装

硬件 serial 固定 ZY22LS7WZT；boot 固定 bb5a93d4-42c9-4b5c-98fa-b56646967ade；唯一 transport 为 192.168.0.3:45001。cfg.serial 保留硬件 serial。每个 Phone.call 和 RecoveryPhone.call 都在同一 adb shell -T 内先读 getprop ro.serialno 和 boot_id，成功后才 exec 原命令。

原安装器有独立 Popen 路径，因此也必须使用同一守卫。该路径使用 Android 标准 PackageManager stdin 安装：

    cmd package install -t -r --user 0 --pkg org.trillionnium.hepta.npuqualification -S 541276 -

stdin 直接来自原已签 APK 的固定只读文件描述符。打开前后与读取后检查 regular/single-link/canonical/dev/inode/size/mtime/ctime/SHA。没有内联 APK base64，也没有额外手机 staging。仍只允许 test v2→v3；主包不会在此重装。原 150 秒等待、未知状态保留原 transport、无自动 retry、完整安装后 APK/UID/选择/配置/真实 Binder 验收均保留。

标准接口来源：
https://android.googlesource.com/platform/frameworks/base/+/refs/heads/main/services/core/java/com/android/server/pm/PackageManagerShellCommand.java

## 实际安装门与运行入口

source-check-r1/PENDING-AUTHORITY.json 是保留的初轮未安装状态，不能作为执行输入。当前完成的 authority 位于 actual-binding-r1/ACTUAL032-INSTALL-AUTHORITY.json，1693 B / 2506a52051f65983af85165608e538747160014b0b713d62a29e66f148f3a97e。安装专用输入已实际生成：

    /home/qq/hepta-razr-d1b5e200-npu-groups-r1/OWNER-OPERATOR032-WIRELESS.INSTALL.private.json

5203 B / efa75bbfe95bf5c9c2a8ae2c6f82587a69151f3fa869c6eeb2e60942dfd16f87。仅用于 test-v3 安装合同；它没有虚构 test-v3 已安装或数值资格。真实主包安装原件位置：

    /home/qq/hepta-razr-daf91a-20261231/release022/release568766032-r1/install-functional032-r1/RESULT.json

必须是 schema hepta.hcsn.package-upgrade-result.v1、install-once、PACKAGE_IDENTITY_OBSERVED，before 为原030、after 为032，且原 scope/preservation/Binder 标志完整。不能填 check-only、031、旧030安装结果或自造摘要。

唯一允许的释放来源：

    /home/qq/hepta-razr-d1b5e200-controller030-readonly-r1/calculator-orphan1057-emergency-r1/continuation-r4/ARCHIVE-RESULT.json

55979 B / 1c0ac8c7312fc15f37ebcf5147971e4b7e1d217b31401672db5f26e9432d9ea7。
consumer 为同目录 calculator030_emergency_continuation_r4.py，40974 B / 4148f7c4072e29e764593f320d8fc9ce1d8e12dae5c06ebba2aeef6b8c67f4a6。

准备输入的入口格式如下；其中占位项必须换成已经审阅的真实路径和 SHA，不能直接执行示例：

    python3 -B operator_entry.py --manifest-sha256 2e2fd041820b41348fc80802d707eb8217d548b8782552338a50e2f3b16fa7e5 prepare -- --authority AUTHORITY_PATH --authority-sha256 AUTHORITY_SHA --out FRESH_INPUT_PATH --for-install

安装使用同一入口的 install 子命令，再传原 --input/--input-sha256/--name/--check-host 或 --install-once。只有根协调器可以执行 --install-once。安装结果真实通过后，再创建新 authority 和数值输入；run 使用原 --mode old11|grouped6、--events-per-case 2|0，以及 --check-host、--preflight-only 或 --numeric-once。

顺序保持 old11 smoke → grouped6 smoke → old11 full → grouped6 full；每个下一 leg 都必须引用前一真实通过且已清理/恢复服务的回执。原 compare 直接复用 r3。新绝对 deadline 仅在该 leg 的原启动处确定，JNI、receipt、原 owner 恢复均不可续期。

## 退出、恢复与状态保持

主/工作资料用户的 general-app-choice.v1.json 和 explicit-profile-choice.v2.json 共四份选择原字节都保留。真实 accessibility ServiceRecord/Binder 是前后条件；设置文本相等不能单独代表服务已绑定。只在原 JNI 明确 cleanup_known=true、原 instrumentation 完整退出且完整 idle 条件成立后，才允许恢复本次实际移除的单个 Hepta accessibility 组件；其他服务或全局 flag 变化则停止覆盖。

UNKNOWN-CLEANUP 检查保留 absent-only lstat，任何文件、目录、symlink 或读取错误都不能放行。unknown 时原 worker、资源对象、UID/PID/TID/start/nonce/DSO/deadline 保留；只允许原 recover 入口进行有界状态读取或单次原 owner cleanup 请求。原 API 阻塞、进程消失或新 instrumentation 均不能替代成功释放证据。本 overlay 不清 latch、不结束旧进程、不删除候选或库。
