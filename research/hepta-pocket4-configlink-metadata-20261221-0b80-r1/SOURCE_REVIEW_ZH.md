# Configlink 最终源静态准备

未运行目标源码、ctypes/syscall、现场探针或任何夹具。AST 解析仅用于语法与身份检查。

Linux v6.18 原表已通过 GitHub 原 blob ced2a1deecd7ce082b786a8e7a7b094f6b74904c 原字恢复，15793 B、SHA ae37c49896f869681c077b14a4722b7ea3909c1906de31a2e273eacdd496102b，267 common readlinkat sys_readlinkat。绑定的是稳定 syscall ABI，不假称 Pocket 正在运行此内核版本。

实现使用 libc.syscall 的直接267调用，明确 ctypes 参数为 long/int/char*/void*/size_t，返回long；在 Linux/x86_64、64位指针/long、little-endian及非x32约束下运行。没有 libc.readlinkat fallback，也没有 /proc/self/fd 路径。

原8路径只O_PATH逐分量打开，末端普通文件不读，链接仅4097B buffer单次调用。所有未知目标原字符串不输出；fragment通过既定路径格式/前缀/.service门后只输出词法路径，不进行目标解析。其他7类链接不输出路径。保持same-fd前后身份，明确排除atime比较。

实际-c源码字节重新哈希，与完整protocol/source size绑定；原seed固定SHA不可替换。CPU2/AS128MiB/NOFILE32/NPROC1/CORE0及单核/nice15，4秒alarm保留至最后flush与预算验收，H6秒外限只requested。stdin 16KiB、stdout 64KiB提前计账。任何错误只固定码/errno，不抛未知路径内容；失败/未知不自动重跑。

Endpoint uid作为元数据观察，不猜所有系统生成引用的owner；执行进程uid/euid严格1000。此处无权限绕过或正文读取。正常Python与动态库加载不包含在config/HFX/OMS数据读取量中，不误称整个解释器零文件I/O。链接atime/cache可能变化已被根确认属于既有只读授权。

当前protocol为DRAFT_FOR_SOURCE_REVIEW，目标程序会拒绝它；只有根完整源审后机械status冻结、记录新protocol SHA与请求原字才可派发。前两事件FAILED保持不变。
