# ROG 原编译与 Owner 身份只读观察后继

状态：source-only，未执行。Root 是唯一 H 调度者；本包不运行原 13 项资格，也不创建、改写或删除宿主文件。

## 1. 交付与父件

父桌面观察器为 `67a662936a75e545864957525071e92738252d7b`，70,298 B，SHA256 `188c815bec5f947d8bdbec941db639cbbb97429d3bf05eb8bdf0c07c69ec5da5`；父请求为 `f34e534ed2cb5084ca686c72fcbeecb1b4e44daf`，8,423 B，SHA256 `5581c57419d8eb88f62f18ed960826f3de1d33330c9939b527bebbbdab67eb78`。两父全文按原字核验，未重建父文本。

新源码 `rog_identity_observer.py` 为 56,532 B、892 行，SHA256 `9b33ad3e148aef5006dc256e167f160db4d2351d07bcdcbfb3d893d90682cc4d`。源码差分为 14 hunks、+68/−59；请求差分为 6 hunks、+118/−42。合并的 `PARENT_DELTA.patch` 已按实际 patch 文本逐 hunk 正向、反向恢复全部原字节，包含末尾 LF，不做换行或 EOF 规范化。

`REQUEST.json` 包含完整 `process_start` 参数，`args[-1]` 是上述源码的完整原字。它无需先材料化 .py 文件。请求固定 host `rog`、`/usr/bin/python3.14 -I -S -B -c`、独立 idempotency key。Root 审阅后可按请求执行一次；本包未派发。

## 2. 改动范围

主控制流程、完整文件读取、FD 收尾、别名解析、资源观察、最终通读、输出和错误处理沿父件保留。32 个函数中 23 个完整函数块原字相同；未新增函数。变动集中于主机/解释器身份、原 ROG plan 的严格使用，以及不允许角色缺失的准入描述。

- 使用 CPython 3.14 的实际 executable、stdlib 模块路径和扩展 ABI；不沿用桌面 3.12 身份。
- 保留原 97 compiler 路径、5 manifests、7 fixed 对象的路径、顺序、scope 和预期 pin。不改任何旧输入文件。
- 删除未使用的桌面 TOOL_PLAN 模板，移除“用观测 pin 覆盖原 plan pin”的赋值；12 个 manifest/fixed 原 pin 必须与新完整读取相等。
- 保留 15 个 Owner 角色全部必须存在、互不重复、单链接、每件不超过 32 MiB 的原门。删除桌面 pyc/libzstd 缺失适配说明；没有允许缺失的角色。
- 原 13 项科学资格、Owner 实现、defaultfeatures、lock、数值来源和原科学资源门完全不在本次修改范围。

## 3. 两个嵌入输入与原 Owner 接合

| 输入 | 原身份与处理 |
|---|---|
| 原 TOOL_PLAN | Git `51ca68590cb2a6fc17979cbff36af1e1a630d946`；13,780 B；SHA256 `208aaae1a26fe569cfcc4760d8608958a13c2c426e58e59d22ada812c2cc6473`。原字完整嵌入；启动核 UTF-8 bytes、SHA256 和 Git blob ID；独立解析两份相等对象。 |
| 原 build_profile 源 | Git `6e6b62e24ac1bb67b50f9476056031d6167c3007`；1,778 B；SHA256 `a07a42939ba5567781128bdc78e203e4fb4a9544d0966b24521e2f2b2b38515e`。只保留和核验出处字节，不 import/exec 该源码。 |
| 原 OWNER_RUNTIME.json | Root 已提供参考 2,872 B、SHA256 `e431ef23efff8d98952aa55bbd588cdc3a6f5e7f4a7dcc0f351173d591d303f9`。本作者未取得完整表，不猜 blob 或内容；没有将未知表写进新程序。 |

15 角色为 python、ctypes_init_py、ctypes_init_pyc、ctypes_endian_pyc、ctypes_endian_py、ctypes_extension、hashlib_extension、loader、libc、libcrypto、libexpat、libffi、libm、libz、libzstd。对象来自实际 stdlib 属性和当前 maps 中的固定库族；库未映射时仅解析固定 ABI soname，不扫描目录或猜发布版本后缀。pyc 属性只说明候选缓存位置，不证明本次 import 实际使用了缓存。

Root 必须先核原 OWNER_RUNTIME 全原字的参考 pin，再将其 `files` 与新 `owner_runtime.files` 完整相等比较：相同 15 个 canonical 路径、每项长度和 SHA；不准缺项、额外项、改名、默认值或适配豁免。此比较是外部待验字段 `original_owner_files_equal=null`，H0 本身不将其变成 true。

`tool_plan_raw` 是原 plan 值的新 canonical JSON 序列化。它可能因键序与原输入的整件 SHA 不同，不能替换原输入文件。输出 `host_epoch_proposal.tool_plan_pin` 与 `owner_runtime_pin` 仍指原输入；`observed_*_descriptor_pin` 分开指新观测 wrapper。Root 必须核原 TOOL_PLAN 的完整值逐字段相等，并保留旧文件原字。

## 4. 完整读取与失败语义

每个固定名称先核 alias、canonical 目标、真实软链文本/链及父目录身份。每个 canonical 普通对象第一次完整读取到 EOF，并核读取前/中/后九字段 metadata；随后对所有已观察对象再次完整 SHA 和 metadata 相等比较。最终再核所有名称、别名、对象 metadata、maps 路径族和可见 cgroup 身份。

九字段保持 dev、inode、mode、uid、gid、nlink、size、mtime_ns、ctime_ns。这是一组有界顺序观察，不能证明两个读取间绝无短暂写入，也不是原子快照或资源预留。

任何固定原 pin 不同、缺角色、读取/链接变化、计数或时间门失败均保留失败前缀。FD close 错误记录且不能返回成功；失败 close 的 FD 状态保持未知，不盲目重试。首错不覆盖。完整报告超 4 MiB 时只返回明确不完整的有界摘要，不能被当成成功原件。

完整正常 JSON 的进程退出码为 0，但 `ready=false`，仍待 Root 接合。完整负观察退出 2；输出失败/输出时截止退出 3。Root 必须核原 H 终态、exit 0、完整 stdout 与双 EOF、全文结果 pin、所有 complete 门及上述外部两输入接合。不得因 JSON 内出现某个完成字段而忽略 H 或末次错误。

## 5. 限额与费用

全部原父读取及时间限额原字保留：

| 项 | 上限 |
|---|---:|
| work / final（自启动）/ outer H | 420 / 470 / 500 秒 |
| address space / H memory | 各 536,870,912 B |
| 应用返回字节 / 请求字节 | 2,147,483,648 / 3,221,225,472 B |
| 每普通对象 / 每 Owner 对象 | 536,870,912 / 33,554,432 B |
| read / open / metadata / readlink | 32,768 / 1,024 / 32,768 / 4,096 |
| canonical 对象 / 名称别名 | 各 128 |
| statvfs / 目录枚举 | 2 / 0 |
| maps 每次 / mountinfo 每次 | 1 MiB / 256 KiB |
| cgroup 祖先 / 每祖先文件 / 每文件 | 16 / 7 / 4 KiB |
| 单 raw profile JSON / 总 stdout | 1 MiB / 4 MiB |

请求另明确 CPU quota 200%、nice 10。计数是应用层实际读取与 metadata 调用；CPython 启动、标准库 import 内部读取和 H 传输不冒充已经逐 syscall 计入。它们仍须受独立 H/进程边界约束。工作检查不是每个阻塞 syscall 的时限保证。观察内容的体积或当前吞吐不能作为未来足够的证明。

资源仍是父件的两次 `/dev/shm` statvfs、完整有界 meminfo/mountinfo 和当前可见 cgroup-v2 祖先。未将该路径静默改成 common-cache；这些字段不批准新的构建路径、不预留 RAM。准备器和科学执行前的原 common-cache 与聚合空间门必须另行通过，原 12 GiB/8 GiB/12 GiB/20 GiB 门不降低。

## 6. 新 epoch 的准确范围

历史 compiler descriptor `8c7f4da8adaa96cbeb077fd1829dbabfa06c0f05`（64,682 B，SHA256 `76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4`）仅是历史来源，生产 H 未获证明。本次读取不使用其旧 bytes/metadata 充当当前实际。

新 `compiler_profile_raw` 按原 `ndu.owner.compiler-profile.v1` 形状保存 97 名称、canonical 对象、完整整数 metadata 与全字节 pin。Root 将该 raw 字符串原字提取、核 pin、正常保存，不得经 JavaScript Number 重编码纳秒整数。实际 H、完整 observation pin、fresh profile pin、Owner 相等结论和 accepted HOST_EPOCHS 在本包全部保持 null。

## 7. 已完成的静态核验

已做全文源码审阅、父/新字节哈希、两个嵌入原件逐字校验、21 项文本接合检查、patch 正反完整原字恢复以及括号/字符串词法扫描。未调用 Python parser、未运行本观察器，未编译或执行任何候选；这些静态检查不记作实际资格。完整记录在 `STATIC_CHECKS.json`。普通 ref 与 H 均由 Root 后续处理。
