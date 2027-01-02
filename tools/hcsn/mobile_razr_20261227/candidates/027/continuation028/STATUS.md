# 027 当前接续交付

实际 API31 ARM64 JNI 已构建成功，并通过独立字节及 ELF 审核；当前 Java、APK 和控制器入口由 [CURRENT-INTEGRATION.json](CURRENT-INTEGRATION.json) 精确选择。此交付不声明 APK、App UID 推理或后台业务成功。

## 原生构建

将原 recipe 错误的 API21 目标改为原 018 实际使用的 API31，保留原 CRT、SDK、模型/head、六个 JNI 导出及严格 FP32 参数。原 SDK 未改写，API31 对象进入独立 staging。原 12 项定向 HOST 记录保留；没有为计数重复旧 43 项。

实际 JNI 为 229560 字节，SHA256 `5851dac0ceecef1f16d76c3607632ce5f35ddb07f128bd63794b671e724646ca`。独立审核核过 92 个原件、21 条成功命令、157 个依赖及完整完成标记链；GNU readelf/nm 原始输出随审核交付。ELF 为 AArch64 ET_DYN，六个 JNI 导出、四个 16 KiB LOAD，Android note 为 API31 / NDK r26c。SDK 与实际私有原件保留在原环境，只公开审核代码、结果和不含手机数据的静态工具输出。

## Java 与 APK 接续

当前源码清单是 r7，Java recipe 是 r6，APK packager 是 r4。两处修复只移动完整原方法，分别恢复 Mixed 与 Adapter 的旧匿名类声明顺序；方法体与其他生产逻辑字节保持。实际 r4/r5 编译和 ABI 失败证据保留，原严格 ABI、synthetic accessor、Android JSON、DEX/HIA gates 没有豁免。最新源码修复尚需实际 r6 class gate；不能从源审或旧编译成功推断通过。

## Typed HTP 控制器

当前消费者是明确的 HTP316 route，controller r2 将内嵌 Java source JSON 与已绑定 JAR 同级的固定原始清单核全相等，并移除旧文字直接通过的 readiness 分支。原 20 + 2 个 consumer/route HOST、10 个 controller r1 HOST 和 5 个 r2 定向检查保留其真实报告及原输出；没有改标为手机成功。新收集器限制任务/generation 闭包、64 KiB native 文件、4 MiB 任务文件和 64 MiB 关联总量。

## 仍需实际证明

实际 APK payload、签名后产物绑定、安装 UID/JNI/manifest、真实 NPU open/affine/full11-dense/retire/owner-close，及后台虚拟屏幕中的 HIA、效果、读回和清理仍各自需要原始证据。当前 QNN237 custom scalar FP32 执行没有被表述为已充分使用 tensor NPU。历史源清单中的未执行标志保留其生成时含义，以本清单区分各阶段；旧 API21、Java recipe r5、APK packager r3 与 controller027-r1 不是当前执行入口。

本提交不含 SDK payload、JNI/APK/JAR 二进制、手机私有日志、设备 ID、签名材料、已撤销 tracejoin 或未采用研究候选；没有更新分支 ref。
