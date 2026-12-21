# 两项独立构建与身份门（仅源码候选）

本组 qualification_common.py / build_actor.py / 本协议没有执行：没有 import 候选、构造 HIA 文本/Core、验证、emit、编译或调用 native。原 194 行 kernel 三源仍是发布 3f8336dd5d47b45c60653d8b296d2d16361d0e01 的原字节；A/B/C 已定版源不改。

## 冻结输入

正式 SOURCE_FREEZE 将绑定所有本资格源码、kernel 三源、恢复的 52 个 compiler 文件（695,781 B），以及实际目标主机的 Python 版本/二进制、GNU cc/cc1/collect2/as/ld、libc/libm/动态加载器和 fenv.h/bits/fenv.h 两个布局入口。compiler 的一手原始身份文件摘要为 dc98070457a5e58d42da86df71f197a47cfa74ca150bbd26979649244f9c3316；原件中的绝对路径只作为历史，正式映射使用同一相对文件名和字节身份。

目标主机/工具身份还须在正式 freeze 前按只读元数据实际取得；本候选不将本地头文件/旧 Python 3.12 或 ROG 3.14 互相替代，也不声称某个尚未探测的 GCC 已安装。plan 的路径只定位这些固定字节，不能改变其身份。全部源码目录拒绝额外文件、链接及特殊文件，Python 禁用优化和 bytecode；环境拒绝 LD_PRELOAD/LD_LIBRARY_PATH/LD_AUDIT 注入。

D V2 新增环境输入门：verify 在任何 HIA/compiler 候选导入前拒绝所有继承的 HEPTA_HIA_ 前缀环境键，避免固定编译器按环境选择未冻结的外部 native helper。失败只记录键名，绝不记录值，也不清理变量后伪装通过；通过时身份记录明确保存空键名集合。此门不修改全局配置、MCP、slot、532 次调用、ABI 或 Owner。原 D 已发布源码及清单单独保留，不能把新增门追溯称为旧版已经具备。

全部旧资料先经 B 门完成真实退出与 21/9/3 成员闭包验证。新 output 必须与源码、compiler、旧资格及三份 profile 路径互不包含。构建阶段至少预留实际 128 MiB 磁盘；不适合当前空间不足的本地环境时，先准备已授权隔离主机，不能静默降低门。

## 一次 HIA 构建

只生成一次 ordered source，assemble 一次，公开 emitter 一次，compile 一次；固定实现内部复核使实际观察入口总数为 assemble=1、verify=3、emit=2、compile=1，超过或不足都保留并失败。保存实际文本、完整 canonical Core、machine text、object、BUILD、命令日志和 ELF。Core schema 与唯一导出名逐项核对；foreign export extent=4096，原 MAX_EXTENT=1 MiB 不改。

恢复 compiler implementation SHA 必须为 1bce6bd84adb214e8b26a4a0ca0cb842f9c174eaff04faf0b016634162bd4275。使用实际冻结 GNU ld，预计两条真实命令（version、link）都必须 completed/returncode0，外部链接总预算 30 秒；保存完整实际命令输出，不把内部 native_emitted_not_executed 当执行通过。借用 ABI 与闭合导入检查继续使用该固定实现，不把它称为自举编译。

## 一次 C 包装构建

计划恰四条 C tool 命令：cc --version、cc -dumpmachine、包含系统头的 -M 依赖读取、唯一实际 -shared 编译/链接。前两条各 10 秒，后两条各 30 秒。每条都由真实 Popen.wait 获取退出；超时或异常只保留/收尾，不自动重试。使用任务私有临时 -B 目录的四个符号链接定位已经冻结的 cc1/collect2/as/ld；不修改全局工具链，结束删除本任务临时链接。

固定选项为 -std=c11 -O2 -fPIC -frounding-math -fno-fast-math -ffp-contract=off -fno-lto -fno-builtin，正常链接 libm，并使用 defs/noexecstack/relro/now/no-build-id。完整 stderr 保留，包含 -v 输出的真实工具调用；不吞掉警告。头文件依赖在编译前读取并逐字节哈希，编译自身的 -MD 另输出实际依赖，再要求路径解析结果、集合及每个文件摘要完全相同。直接 fenv 两头和本 C 源必须确实在依赖图中。

C output 只作 ELF64/小端/x86_64/shared 头检查并记录完整字节身份；它不是 HIA verifier 的产物。运行阶段还须证明自身实际加载的 libc/libm/loader 与固定身份相同。所有已冻结输入在两项构建后重新核验。没有资格调用前不能将新 ELF 标记为行为正确。

## 后继 owned 执行边界

后继外层将先完成 build 的真实进程退出、所有自有后代 ECHILD 和完整 artifact 清单，才允许 worker 加载两个 ELF。仅读取内部 RESULT 的 passed 不足以放行。worker 仍固定 532 次 actor 调用，独立 C capture 次数也为 532；不新增模型/生成路径/旧 NumPy 重跑。

拟定 build 与 worker 的 leader wait 窗口各 180 秒，总 360 秒；worker CPU 上限 120 秒；整个外部 durable job 另设 600 秒。各阶段正常结束/超时后的 bounded cleanup 及身份 I/O 独立记录，360 秒不能表述为全部 I/O 的绝对墙钟上界。任何 setup 在科学 try 之前失败，可能只有父进程/原 stream 证据；不承诺每种失败都能留下完整 RESULT/MANIFEST。

