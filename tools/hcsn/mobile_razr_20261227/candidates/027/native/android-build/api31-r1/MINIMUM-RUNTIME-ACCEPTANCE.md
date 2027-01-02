# API31 JNI：构建后最小运行验收

本路线由 root 唯一操作 AI MAX/手机。这里不触发安装、签名、ADB、HIA 或 App 操作。实际构建 job 返回成功后，仍需下面的独立证据。HOST fixture、旧 UID2000 R4 轨迹、compiler exit0 均不替代 App UID 验收。

## A. 产物与安装输入

读取实际 `BUILD-COMPLETE.json`、`BUILD-RESULT.json`、`BUILD-MANIFEST.json`、`NATIVE-SOURCE-MANIFEST.json`、`INPUT-DESCRIPTOR.json`，核对逐字节 SHA 链。exact producer 为 37,407 字节 / `1fc711429d388f088030c3f3ca6a3a6a56794892d230ade04efa0420a54f5791`；目标必须一致为 `aarch64-none-linux-android31`。

检查实际 JNI ELF64/AArch64/ET_DYN、无 PT_INTERP、SONAME、只含指定六个导出、LOAD 至少16KiB对齐、RELRO/NOW/不可执行栈及限定 Android C 直接依赖。复核11个真实编译单元、generated JNI header、javap descriptors、实际 link/readelf/nm 的原始日志和 return0。只读取 JSON 时，必须明确没有独立检查 ELF 本体。

原20个源、原参数992716…、STEM101fee…、HEAD936d8e…与SDK八库保持固定。检查新 API31 sysroot 的独立 staging 记录和原 CRT17ff905…/60ac716…，不修改旧SDK。descriptor 的结束复核只证明本次构建前后输入一致。

已审包构建器通过精确 Java producer/source manifest、native marker、artifact preparer、原 ABI/accessor/DEX/HIA/JSON ABI 门禁产生无签名包；root 按既有安装流程处理签名。App manifest 的 minSdk=31、targetSdk=35 与实际设备 API/ABI/页大小需相容。新的 JNI LOAD16KiB检查不意味着所有 vendor 库也已取得16KiB资格。

## B. 当前环境与单任务范围

保留原当前设备、用户、进程、安装包身份的实测记录。所有真实 App 操作均从原控制入口在已绑定的后台虚拟屏幕进行。实际 display必须大于1，与 task、owner、background generation、display lease匹配；不得把默认屏或cover屏当作后备测试目标。

独立采集安装后 APK SHA、JNI SHA、App artifact manifest SHA和真实 App UID/process，形成 `Deployment` 输入。不能把任务自身声明的身份反过来当作独立安装证明。运行配置明确选择新的 HTP316 profile/typed route，原 GPU和旧NPU consumer不改写、不借用成功记录。

## C. 最小数值运行

先检查 App 自己产生的 runtime binding，绑定原 task/worker/runtime generation、APK/JNI/manifest、固定模型/head、真实 Linux UID/PID/TID 和原任务 deadline。JVM thread ID另存，不与Linux TID混同。

一次 `open` 必须：

- 来自真实 App UID，原 owner执行，固定 QNN2.37 provider/build和八库身份通过。
- 实际执行 affine slot11；fresh raw、execute/profile均成功，存在正值3004，输出有限且通过原精度探针。
- phase为open，affine计数为1；业务dense计数仍为0。

一个完整数值事件必须包含 `begin_event` 后依次11条dense，slot0–10、weight_index=2×slot、同一原始event deadline。每条raw必须是新bank receipt的复制，one-node/four-tensor、profile3232、FP32存储/数学契约、全部输出有限且接受；无退休、超时、CPU回退或复用旧raw。最后dense事件完成数增加1。

v1未序列化bank epoch、graph handle或Java调用括号。typed consumer只能形成明确标注的derived session bank scope；不能声称直接读到这些不存在的字段。硬件精度遥测字段继续为false，不因3004正值而改成tensor利用率证明。

## D. 退休、关闭与失败路径

正常成功路径由独立控制worker发出`retire`，随后原owner join该worker并执行`close`。retire只能证明退休建立，不能证明资源已释放。close必须明确bank/control/runtime/environment四项完成、cleanup_known=true、phase=closed，并且没有新增数值输出。

若失败、poisoned、cleanup pending或deadline过期，保留原始拒绝和任务身份；不得自动切到CPU/GPU/外部模型、更新deadline或把部分序列填成成功。原owner和process lease只有在其原清理协议允许时释放。用户Stop后的原owner reconcile可以证明清理完成，但不能补写业务成功。

## E. 一个真实 Notes 业务闭环

数值入口通过后，使用实际 Notes 工作流在同一后台VD创建可追踪的测试备忘录。完整证据还须包含原HIA授权、dispatch、独立effect观察、持久化结果、状态/receipt因果连接、原任务终结和模型/显示租约清理。Journal内容一致只是其中一个门禁。

新的`htp316_native_journal.py`严格接受 `open + F×(begin_event + 11 dense) + retire + close`；`F`必须来自独立owner event窗口，不能单凭forward计数推导硬件成功。实际Notes consumer/controller传输和生产者衔接使用其各自冻结版本。主屏/cover屏前后保持不受操作影响，由原domain guard实测。

上述一次Notes成功只能闭合该已测工作流。查机票、购物及其他App仍各需后台VD下独立效果和清理证据，不能从Notes或standalone数值通过直接外推。
