# Held primary image：独立实现审阅

本审阅只覆盖研究目录中的 `pinned_image.py` 和其调用的三个既有 adapter。未修改 loader、adapter、冻结 R2/R3/R4 源码或实际三导出测试；没有拟合、预测或评分真实数据，也没有创建 commit/ref。修订版源码 SHA256：`18926ab61a5d9f3c0fb6a82bcade0f69868c04d16d929c2bd012afab4faa42f2`。

**结论：在可信本进程、可信主机选择与 Linux x86-64 的明确前提下，修订版关闭了本次发现的主 ELF 路径/FD 名缓存绑定缺口；未发现该小切片仍存在的返回错误映射 reader 的路径。** 这是源码审阅结论。完整三个真实导出的执行测试由另一审阅者承担，本文不冒充其测试结果，也不把它外推为完整 runtime attestation、生产接线或 ordinary/FinalUse 授权。

## 1. 初稿发现及实际证据

初稿 SHA256 为 `1e30810d2c1376fb1eee71acc8661c3fa24b8343b160ce7cbd8f1fc27e91418d`，发现以下问题后由实现者修订：

| 问题 | 原机制 | 修订后的实质变化 |
| --- | --- | --- |
| 非 regular 路径可能阻塞 | `os.open` 在 `fstat` 之前，对 FIFO 的只读打开可能等待写端 | 增加 `O_NONBLOCK`，随后仍只接收 bounded regular file |
| `dlopen` 后异常释放 FD 名 | `CDLL` 已成功、但 owner 构造等后续步骤异常时，原 `except BaseException` 仍关闭 FD | 进入 `CDLL` 前先登记 reservation；尝试后不关闭，失败也占容量；尝试前失败才清理 |
| 登记表看不到外部加载历史 | 其它代码曾加载 `/proc/self/fd/N` 后关闭 FD，本模块再次使用 N 时可能命中旧 linker 对象 | 对实际选中导出地址查 `/proc/self/maps`，核对可读、可执行、不可写 VMA 的 dev/inode 与持有 memfd，以及文件偏移范围；不匹配即拒绝 |
| Python 常量未暴露 | 本地 Python 3.12.16 虽为 Linux x86-64，`fcntl` 无 `F_ADD_SEALS/F_GET_SEALS/F_SEAL_*` 名称 | 限定 Linux x86-64，使用实现者核过系统头文件的 UAPI 数值，并实际执行/回读 kernel seals；不是模拟成功 |

缓存问题做过一次**独立 loader-only 子进程探针**：把现有 `readout.so` 写入 memfd，以 `/proc/self/fd/N` 调用 `ctypes.CDLL`，关闭 FD；再把现有 `readout_signed.so` 写入新 memfd，使其复用 N，并再次用同一路径 `CDLL`。没有调用任何 readout 导出，也没有使用科学数据。实际返回：

```json
{"same_fd_number": true, "different_image_hashes": true,
 "fd_b_contains_image_b": true, "same_dlopen_handle": true,
 "image_b_handle_exports_old_readout": true,
 "image_b_handle_exports_signed_readout": false}
```

这次探针刻意只测 `ctypes`/linker 的路径缓存行为，没有施加 seals，也没有声称修订 loader 已通过该探针。seals 不能使旧 linker 路径别名自动失效，故此事实与新增映射核对有关。前一次拟带 seals 的探针在访问缺失的 `fcntl.F_ADD_SEALS` 时立即退出，未进入 `CDLL`；没有通过 monkeypatch 常量把失败包装成成功。[探针记录](results/held_image_cache_review_probe.json)

## 2. 字节选择与 snapshot

两项选择值都必须是非零、64 个小写十六进制字符；选择值来自可信 host，不能由模型请求自行提供后被当作权力来源。`observed_process_image_sha256()` 仅观察 `/proc/self/exe`，按 regular file 读取且限制 512 MiB。它不覆盖 libpython、libc、其它共享库、Python 模块或已执行字节码。

`_snapshot` 以 `O_RDONLY|O_CLOEXEC|O_NOFOLLOW|O_NONBLOCK` 打开一次原始路径，实际读取该 FD；前后比较 dev/inode/size/mtime/ctime，总量限制 4 MiB，并核对读出长度与独立选择的摘要。最终路径的 symlink 被拒绝；父目录路径解析并未被整体禁止，但接受的快照仍必须匹配所选摘要。ELF64 little-endian/x86-64 的简要头检查用于拒绝明显错平台对象，不是完整 ELF 验证器或 compiler/source admission。

之后载入的是该快照的 owned memfd，原始路径即使再被 rename、覆盖或替换，也不再承担已返回 reader 的代码来源。正常 regular-file snapshot 的元数据检查和摘要检查是互补措施，不应把元数据稳定本身写成内容证明。

## 3. memfd、异常和容量

写入使用循环处理短写，然后设置 `SEAL|SHRINK|GROW|WRITE`，回读全部要求的 seal bits、文件长度，并从同一个 FD 回读核对摘要。未成功完成这些步骤不能进入 `CDLL`。它们约束 backing file，不承诺整个进程映射内存、私有重定位页或动态依赖永不可变。

在 `CDLL` 尝试前将 FD 记入 `_IMAGE_RESERVATIONS`，容量为 8；失败尝试也占槽位，且无 eviction。尝试前失败关闭 FD，尝试后失败保留 FD。这样，即使库已经映射而 Python owner 构造或符号解析失败，本模块也不会主动把同一 FD 名给下一幅 image 使用。成功 owner 按摘要缓存，Python 全局 registry 持有 library；返回 reader 也持有 owner。异常后的资源保留是刻意的有界策略，不应当改成普通无条件 `finally: close(fd)`。

该生命周期是正常受控进程中的约定：其它可信代码不能擅自关闭这些 FD、清空 reservation 或直接 `dlclose`/改写映射再要求原保证成立。`MFD_CLOEXEC` 意味着 reader 的 `/proc/self/fd/N` 不是可以跨新进程直接重放的持久路径；子进程需要自己的可信 bootstrap。当前 R3/R4 恢复逻辑未因本文件出现而自动迁移到这种 owner。

## 4. 实际导出映射而非只看路径

当前工厂先限定 `readout`、`readout_signed`、`readout_simplex` 三个名字，随后取得实际函数地址。`_export_mapping` 有 4 MiB 的 maps 清单上限，要求该地址落在可读/可执行/不可写 VMA，dev/inode 等于 `fstat(owner.descriptor)`，且 `VMA offset + address − VMA start` 在原 image 字节长度内。

这个核对对本次外部旧 FD 名缓存问题有效：旧对象即使仍被 linker 返回，其实际导出地址属于旧 backing inode，不能因新 FD 内恰好有合法字节而通过。它也拒绝 `dlsym` 从其它依赖对象取得同名导出的情形。失败时不会自动换别名重试；即使 cache 中已登记了该失败 owner，后续调用仍须重新通过映射核对才能返回 reader。

这不是整个函数调用图或所有映射内容的度量：入口位于所选 image 不等于被调用 libc、PLT 目标、Python 或后续内存状态都已绑定。`RTLD_LOCAL` 也不应被解释为沙箱或完整符号隔离。

尤其是，**`CDLL`/`dlopen` 的 native 初始化及可能的符号解析器可在导出映射核对前执行**。因此调用者必须先拥有可信的 image/source/build 接受决定；本模块不能先加载不可信 ELF 再依靠后置核对来授权它。没有把 INIT/FINI 或动态依赖从可信进程假设中删去。

## 5. adapter 与声明范围

`object.__new__` 跳过原 adapter 的“路径哈希后再次 CDLL”初始化，显式注入持有的 library、已核验 function、image owner、calls 与观察字段。三个 adapter 所用字段均已初始化，原 `scores/call_raw` 的矩阵形状、数值域、缓冲区与输出检查得以复用；不应把本工厂看作新增完整训练/参数接受语义。

ABI 保持三个 `size_t` 标量、三组 pointer/length、`uint64` 返回。平台仅是 Linux x86-64/64-bit pointer；不承诺 macOS、Windows、其它架构或缺失 memfd/sealing/procfs 能力的平台。缺失 kernel 能力会失败关闭，不会改用原路径 loader。

`loader_file_sha256_at_bootstrap` 是当时源码路径的观察值，不是正在执行的 Python bytecode 的 attestation；这个命名比初稿的 `loader_source_sha256` 更准确。`whole_runtime_attested=false` 与 `ordinary_source_or_final_use_granted=false` 必须保留。所需 source、参数 generation、compiler/build profile、调用权限仍由上游提供，不能从“两个 SHA 非空、一次核成功”推出它们存在。

本文可据此支持的变化仅为：**可信研究 bootstrap 将所选主 ELF 快照、sealed backing FD 和选中导出的实际文件映射进行绑定，并在已知失败路径上保留有界 FD 生命周期。** 生产 Reader 接线、可信来源选择、ordinary admission、全 runtime 身份、FinalUse race 仍是各自问题。
