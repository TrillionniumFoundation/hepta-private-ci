# 原生 Cell 来源复查的时钟优化与 Observer 关闭连接修复

## 结果与范围

本片解决实际 gen4 工作流里反复解析时钟历史的成本，并修复完整 Observer 响应已经收到后在 macOS 重新查询已关闭连接导致的错误。资格基线为本地 `26ebeb4d1a3e98caa0d70d0331583a72773305c6`，公开 stack base 为 [#8123](https://github.com/TrillionniumFoundation/hepta-private-ci/pull/8123)。

实际执行：contracts 全包 201/201；operator 全包 158/158；同一原生二进制、固定 A–B–B–A 顺序的 4/4 gen4 实验通过。每轮由 A、B、C 三个原来源 owner 完成 3 次 fit、4 次 publication 和最终三个来源的原始 parent read，四轮共 12 次 fit、16 次 publication、0 provider 调用。

这些 fixture 证明这条有限来源结构的原生控制流程与耗时，不证明教师质量、独立有用性、任意深度来源图、网络规模、模型采纳或 PoUW。

## 1. 只在明确的 u64 时钟存储上跳过重复解析

原实现每次复查都读取全部文件、逐帧重算摘要、重新反序列化整个历史，再与原 snapshot 比较。实际成本剖析显示这一段占据了大部分来源复查时间。

新增 `FileAuthorityFrontierStoreV1<u64>::create_clock/open_clock`，保存已经成功验证并持久化的精确字节影像。每次复查仍保留完整文件读取和原有文件／目录身份、UID、权限、链接数、长度及读后检查。读取结果逐字相等时，可以直接复用原 u64 snapshot；字节不同则仍走原 parser 保留错误优先级，随后拒绝。任何失败仍使当前实例进入 poisoned 状态。

open 使用同一份已经通过原 parser、同步和后验的缓冲；create 使用实际成功写入的编码字节。append 在写入之前预留缓存空间，原文件写入、文件同步、目录同步和后验全部成功后才推进缓存与 snapshot。没有减少同步、刷新旧 lease、延长产品截止时间或跳过 CURRENT／registry 复查。

泛型 `create/open` 保持原行为。不能把这项优化自动推广到任意 `F`：`Clone` 可共享可变状态，历史 `Deserialize` 也可能有状态。新增负控直接覆盖这两种情形。

缓存的逻辑长度仍受原 16 MiB 文件上限约束。它不是 allocator capacity 或 RSS 上限。每次完整读取仍为 O(历史长度)，持续累积的总扫描成本仍可呈 O(N²)；本片仅消除其中的重复解码和摘要工作，不宣称已经解决无限增长。

## 2. 原始 gen4 流程的四次固定顺序测量

A 为原 full-records 路径，B 为显式 clock-bytes 路径。两者使用同一已编译二进制、同一完整 fixture、原授权与 fsync、原 10 秒公开入口截止时间。试验无自动重试、无采样 profiler；允许背景官方模型下载，因此不是隔离宿主或总体统计结论。

| 完整公开阶段 | A 两次中位数 | B 两次中位数 | 观察到的中位数比例 A/B |
| --- | ---: | ---: | ---: |
| publication 入口至全部后验 | 4.613314 s | 1.926310 s | 2.3949× |
| observation 入口至全部后验 | 7.650139 s | 2.784327 s | 2.7476× |
| 三来源 parent 恢复与读取 | 5.948818 s | 2.302456 s | 2.5837× |

| 顺序 | 模式 | 整个 just 子进程 | 子进程累计 CPU | 原生用例时间 |
| --- | --- | ---: | ---: | ---: |
| 1 | A | 72.396253 s | 30.192467 s | 67.704 s |
| 2 | B | 42.058771 s | 2.726182 s | 41.005 s |
| 3 | B | 41.253335 s | 2.595259 s | 40.354 s |
| 4 | A | 69.296210 s | 30.057271 s | 68.435 s |

四轮各执行 3,335 次原始 clock 调用，均无失败。A 原始 Replay 到期的主动等待分别为 12.438157、12.703119、12.778095、13.184101 秒，全部计入整轮时间。没有把等待扣掉后包装成反事实性能，也没有重复相加嵌套阶段。最大子进程峰值约 335–339 MB，仅是每轮包装器报告的单个最大子进程峰值，不是全宿主并发 RSS。

第一版分析用错了到期记录的文件名，因此把等待统计成零；原报告和分析脚本保留。修正版要求每轮恰有一份实际 `old-replay-expired.json`，以上结果取自修正版。三个主要阶段的原测量值未因此改变。

## 3. Observer 完整响应后关闭连接的确定性错误

原 transport 在请求发出前已核实实际连接 peer 和 endpoint，完整读取 bounded response 后再次调用 `peer_cred()`。原 server 正常写完并 flush 后即可关闭连接。在本机锁定的 Tokio 1.53.3 macOS 实现中，查询顺序先涉及 `LOCAL_PEEREPID`；对端已关闭时会产生 `ENOTCONN`，从而丢掉已经完整接收的有效响应。Apple 的 [getpeereid 文档](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man3/getpeereid.3.html) 将凭据定义为连接建立／监听时的快照。

修复只移除完整帧读取后的第二次 peer credential 查询，保留披露请求前的实际 peer 校验、连接前后 endpoint 身份和全部 ancestry 检查、帧长度与 read_exact、外层请求 ID／schema 检查以及下游原签名 owner 验证。没有把任意 `ENOTCONN` 当成功处理。

新增确定性 RED 使用单线程调度：server 收完实际请求，在一次小写入后不再 await，立即关闭；原代码真实失败为 macOS errno 57。修复后的完整帧通过；截断帧、替换 socket inode、改为可写祖先目录均拒绝。直接 transport 测试中的任意响应字节只验证 framing，不替代签名或授权资格。

## 4. 测试、失败与提交对应关系

- contracts：201/201，nextest `55777096-bbcd-470e-be90-a888d4673f25`，测试 2.559 秒，含编译整段 21.622041 秒。七项新增负控涵盖原／新格式互读、no-op、同 inode/长度/mtime 的历史损坏、有效重编码、文件替换／链接／模式／截断／删除、真实只读 FD 写入失败和泛型副作用。没有将写入失败冒称为独立的 fsync／掉电注入。
- operator 第一轮 142/154：11 项缺少实际 CLI 依赖，一项暴露 Observer 原错误。第二轮补齐 CLI 并修复 Observer 后 147/158，剩余 11 项因外部 TMPDIR 过长，在 provider 调用前触发 Unix socket SUN_LEN 限制。
- 第三轮仅把 launcher 的 TMPDIR 改为 `/Users/qianqi/hfr-b611`；16 个冻结源码文件和两个已构建 CLI 摘要均不变，158/158 通过，nextest `ec16bfbb-8261-4bb0-a6ae-5b1529b0121e`。测试 93.393 秒，整个 just 98.421818 秒、子进程 CPU 49.937633 秒。
- Observer 单项原代码 RED、源码传输前摘要检查失败、所有构建、三轮 operator 以及四轮性能原始记录全部保留，没有用成功运行覆盖失败。
- 性能实验使用 SOURCE_FREEZE02；Observer 修复后的完整 operator 使用 SOURCE_FREEZE04。二者共享原时钟改动，但不是完全相同的整树快照；不混写为同一二进制资格。
- 最后按仓库要求运行三个包的 scoped `just fix` 与 `just fmt`。对每个已测 Rust 文件独立应用完全相同 rustfmt，结果逐字等于最终源码；其余文件保持逐字不变。Clippy 对两个无关既有文件的修改已记录并恢复。没有在格式化之后重新运行测试。
- 两个已有 `pretty_assertions` workspace dev-dependency 边也执行了根目录 `just bazel-lock-update`。退出 0、冻结源码不变、`MODULE.bazel.lock` 摘要仍为 `366b2121f31377b8262528a3afb8d0168b56b4f5d23b61d8eb2af2242a7f60a1`。这只是依赖锁门，不能称为 Bazel build/test 通过。

## 5. 仍然需要继续解决的成本与信任问题

此片后，fsync 和完整历史读取仍占相当比例。进一步降低调用频率必须证明不会跨越撤销、CURRENT、deadline 或来源释放边界；历史压缩需要新的 rollback／witness 协议，不能直接删掉旧记录。多 cell 并发还受共享 encoder、锁、存储和网络临界路径限制。

所有测量仍在受信本机 owner 组合内。它们没有把公开 receipt／JSON 变成权限，没有认证不可信远端执行的物理成本，也没有建立去中心化 useful-work 共识。高维训练授权、真实教师质量和成对 Evaluation／效用账本另行推进。
