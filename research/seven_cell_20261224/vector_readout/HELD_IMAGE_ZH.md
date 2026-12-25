# 持有已封存的主 ELF：真实加载资格与适用边界

2026-12-25。本切片给研究 readout 增加持有镜像字节的加载边界；没有接入 ordinary Reader，也没有发放 source、参数选择或 FinalUse 权限。
实现是 [pinned_image.py](pinned_image.py)，独立测试是 [test_pinned_image.py](test_pinned_image.py)。
修复后的 **13 项独立进程测试全部通过**；当前测试源的 V2 驱动耗时 2.723210 秒。
原件：[V2 测试记录](results/held_image_tests_v2.json)、[V2 完整日志](results/held_image_tests_v2.log)。
V1 的同一 13 项也全部通过，耗时 2.905546 秒，其[记录](results/held_image_tests_v1.json)、
[日志](results/held_image_tests_v1.log)及[测试源全文](results/held_image_test_source_v1.txt)均保留。
V2 仅删除根 `AGENTS.md` 禁止且本测试未使用的 `__future__` import，再运行同一门禁；两次不是 26 项不同测试。
这些是有限功能与失败边界测试，不是 13 项任务收益实验；没有重复随机 kernel 资格或使用真实任务数据。

## 一、首次失败保留

初版 `_snapshot` 在 `open(O_RDONLY)` 之后才检查 regular file；路径换成没有写入端的 FIFO 时，open 会阻塞。
真实探测在 1 秒超时后终止并回收子进程，未等到文件类型拒绝。
[首败 JSON](results/held_image_fifo_probe_v1.json)保存初版 loader 全文、摘要、超时和运行期间源码未变事实；[首败日志](results/held_image_fifo_probe_v1.log)保留原记录。
初版源码 SHA-256 为 `1e30810d2c1376fb1eee71acc8661c3fa24b8343b160ce7cbd8f1fc27e91418d`。

随后实现方增加 `O_NONBLOCK`，继续由 fstat 拒绝非 regular file。修订还明确了 dlopen 失败后的 FD 留存、
实际导出映射核对和本环境 Python 未提供名称的 Linux sealing 常量。
本次完整门禁对修复版本执行，FIFO 拒绝用例实际通过；没有覆盖、重写或把首败改标为成功。

## 二、实际身份与加载路径

本次 loader SHA-256 为 `18926ab61a5d9f3c0fb6a82bcade0f69868c04d16d929c2bd012afab4faa42f2`；
当前 V2 测试源为 `653241106092dd5db377fd77e93c963c7fbfd7af2d2005211fdd348b621f8658`；
V1 测试源为 `965394f61d3152d6429e7c3aa943590f029e3e3e9e926f5cb530780868a19aee`。
loader、测试及三个既有 adapter 共五个文件在门禁运行前后字节不变，完整清单见测试记录。

| 本次实际导出 | 主 ELF bytes | 主 ELF SHA-256 |
|---|---:|---|
| `readout` | 23,400 | `0cd05109aa5f86e6d9f06eafa7787146c69262e6b2dd3965b29274a434e0d202` |
| `readout_signed` | 23,408 | `6a027739c749d3fef0309a09c9fbd59ef9e06e27361c9e9632ad359070cb40e0` |
| `readout_simplex` | 31,816 | `2c30b1acf9b4bb37366ecad98bd3d11e1ee50a687f25a717c548ec855c56d1c0` |

这些是本门禁实际使用的二进制，不能替换成其他实验的同名 ELF 摘要。
本机 `/proc/self/exe` SHA-256 为 `ffa91f4fb142089dcfe1b2b874ce8641ef1a6f55c2505b8a81ca687ed7b8e796`，
记录环境为 Linux x86-64、glibc 2.41、Python 3.12.16。

调用方必须提供受信任宿主选定的主 ELF 和 process-image 两个非零 SHA-256，以及允许的导出名。
loader 先观察当前 `/proc/self/exe` 并比较 process pin，再以不跟随末级 symlink、非阻塞的方式打开主文件。
主文件必须是 1 byte–4 MiB 的 regular file；完整读取前后核 inode/device/size/mtime/ctime，比较 SHA，并核 ELF64 little-endian x86-64 头。
读取产生的字节写入新的 memfd，施加 WRITE、GROW、SHRINK、SEAL 四项 kernel seals，再读取同一 FD 核对摘要。

在尝试 dlopen 前，FD 登记到进程存活期 reservation；dlopen 使用 `/proc/self/fd/<同一 FD>`。
取得导出后，从 `/proc/self/maps` 核对真实函数地址所在映射的 device/inode、可读可执行且不可写权限，
以及函数落点对应的文件偏移必须在该主 ELF 范围内。通过后才交给原 readout adapter。
测试在真实 kernel 上读回四项 seals，并确认写入、缩短、扩展和追加 seal 都被 `EPERM` 拒绝。

## 三、失败、缓存及容量语义

容量是 **最多 8 次已尝试 dlopen 的 FD reservation**，包含成功加载、dlopen 异常和随后符号/映射拒绝；
不是最多 8 个成功返回的 reader。成功的同一 image digest 可以复用已有 owner，不额外占位，满容量时仍可复用。

在 dlopen 尝试之前失败，新 FD 可以关闭；一旦已经尝试 dlopen，即使抛出异常，也永久留存该 FD 至进程退出。
原因是动态链接器可能已经保留该 FD 路径名；关闭后复用数字会让后续路径命中旧映射。
本轮测试分别注入封存失败和 dlopen 失败，核对这两种不同清理语义，且原 owner 与无关 FD 均不受损。
容量满后明确拒绝，不驱逐、不替换已加载 owner；失败重试也不能绕过该上限。

还真实构造了模块外的旧 FD 路径缓存：先由外部 CDLL 加载一个 memfd，关闭其 FD，但保持外部 library；
随后 loader 的新 memfd 复用同一 FD 数字。实际链接器返回了旧 handle，导出映射核对拒绝了这个别名。
失败后的新 FD 仍被 reservation 持有，未将错误函数交给 reader。

## 四、独立门禁覆盖

每条测试在新 Python 子进程中运行；不清空或绕过 process-lifetime registry。13 条用例覆盖：

| 范围 | 实际检查 |
|---|---|
| 三个真实导出 | unit interval 剪到 `[0,Q]`；signed 保留负数及大于 Q 输出；simplex 在同余数时按 head 顺序联合舍入，拒绝不守恒模型 |
| 路径稳定性 | 加载后以另一真实 ELF 替换原路径、再删除原路径，已有 reader 继续执行已持有字节 |
| kernel seals | 读回四项 seals；`os.write`、缩短/扩展 `ftruncate`、再加 seal 均返回 `EPERM` |
| 生命周期 | 相同字节不同路径复用同一 owner；删除 reader 引用并 GC 后，registry 仍保留同一 FD 和 library |
| 调用前拒绝 | 错误 image/process pin、格式错误 pin、未知 export 不创建 memfd、不进入 CDLL |
| 文件拒绝 | 空文件、目录、末级 symlink、超过 4 MiB、非法 ELF/机器类型均拒绝；FIFO 无需等待 writer |
| 失败清理 | dlopen 前封存失败仅关闭新 FD；dlopen 已尝试后异常保留新 FD，并实际计入容量 |
| 容量 | 8 个真实加载的测试 ELF 占满后，第 9 个拒绝；旧 owner 全部保留且能继续计算；满容量重复加载已有 digest 不重新 dlopen |
| 符号与别名 | 已允许但镜像缺失的符号仍保留已加载 owner；真实外部旧 FD handle 被实际映射核对拒绝 |
| 读取期间变化 | 在第一次实际 read 后注入源文件变更，前后 fstat 不一致，未进入 dlopen |

容量测试使用真实主 ELF 加不同尾部测试标记形成独立摘要；它们用于占位和缓存验证，不是新增模型或训练结果。
测试不重复已有 96 组随机数值检查；三个确定性语义例用于证明实际导出选择没有混淆。

实际执行命令（在本目录）：

```sh
python -B test_pinned_image.py --record-prefix results/held_image_tests_v2
```

测试记录和日志用 exclusive create。再次验证必须选择尚不存在的新 prefix，例如 `--record-prefix results/held_image_tests_v3`，
不能覆盖 V1、V2 或原 FIFO 首败。三个原始 ELF 路径和固定摘要写在测试脚本中，可显式提供路径，但摘要必须一致。

## 五、尚未提供的保证

`/proc/self/exe` pin 仅覆盖该主可执行文件，**未完整 attestation Python 的动态库、libc、已加载扩展、依赖图或可信执行环境**。
`loader_file_sha256_at_bootstrap` 是 bootstrap 时磁盘文件字节的观察，不是已执行 Python 字节码的证明。
主 ELF seals 与入口映射核对也不证明所有下游调用、重定位或进程内存都不可被受信任进程修改；进程和依赖仍在信任边界内。

该加载器不选择 compiler/build profile，不验证参数 owner/generation，不授予跨 principal/purpose 的 source 读取权限，
也不保持原 Agentd 的 CURRENT/FinalUse 锁区间。参数准入和既有持锁接口的门禁不能与本次研究测试相加，宣称 ordinary 链已闭合。
下一接线仍须在同一调用上绑定实际 runtime/参数材料和原 source admission，并沿原 observation/receipt 产生真实任务证据。
