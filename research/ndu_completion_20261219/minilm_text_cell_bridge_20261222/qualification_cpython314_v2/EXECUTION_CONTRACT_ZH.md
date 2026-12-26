# MiniLM 384 → Cell/completion：固定资格外层

## 交付与边界

本包把冻结科学源 `65b8b62099a644c2040b3a7075100862d0eca23b` 接到既有 Owner7、完整 worker-host workspace、原 Cargo lock/default features 和原 byte reader。作者没有编译、执行 Python/Rust、调用 ORT 或读取宿主。本资格的实际 H、当前模型目录、当前运行库、批准和产物 pins 仍为空。

原库被实际编译为 `codex-hepta-infer-worker-host --lib`；不创建替代 crate。现有 8 个纯 Rust 方法原名逐个 `--exact`，先完整列出 normal/ignored 名单，再要求那一条真实 packet 用例确实注册为 ignored。每次 Rust 用例都必须报告恰好 1 passed / 0 failed / 0 ignored，空过滤器不能通过。

## 原接口、固定读取顺序

1. `minilm_start.py` 在 `-I -S -B` 下只用 stdlib，核完整 21 文件集合、全 SHA、SOURCE_FREEZE 和 Root 选定 AUTH，再导入 payload。
2. 主入口核 AUTH 中 source/workspace/cache/target/output 全部固定路径。每个阶段输出目录必须不存在；只 create-only 建立这一次输出、commands 与 tmp。
3. 重读原 Owner7 实际资格的 15 个 critical 文件，然后核 Root 当前完整 compiler profile，再全读 10,505 文件 / 110,829,486 B workspace。build 还全读新 CARGO_HOME 的 2,268 primary / 343,508,292 B。
4. build 只执行一次真实 lib-test Cargo、两个完整列表和 8 个精确用例。Cargo stdout 必须给一个正确 manifest/src_path 的 `compiler-artifact` 以及一个 `build-finished.success=true`。测试二进制只接受该次 target/deps 的普通 nlink1 文件；任何不同布局保留失败，不能照搬普通主程序的双链接例外。
5. 首次全读选中二进制时直接 create-only 复制到 `build_run_v1/execution_artifacts/worker_host_lib_test`，记录原路径与原 metadata；副本必须独立 inode、nlink1、0755、全字节 SHA 相等、readback/fsync。收尾重读原件和副本；integration 只依赖已独立保全的副本。
6. integration 先核 Root 接受的 build H0、RESULT/MANIFEST、8 个实际用例、11 个闭合 Owner 与副本 pin。接着一次原 Owner 执行 numeric 子进程；该进程真实完成 4 次 ORT 后保存两 packet + 两 invocation。
7. numeric 首先核七个模型目录文件：六个固定公开模型文件和当前真实 source.json。后者完整 SHA 由 Root 选定，JSON 语义必须等于原 MODEL_SOURCE；不能把历史格式化文件的 SHA 当作 modeldir 原字节。
8. 完整 current runtime catalog 在第三方导入前全读。实际 Python 版本/prefix、NumPy/ORT/tokenizers、CPU AVX2 和 module origins 必须等于 Root 独立选择。加载对象包含 module 文件与 /proc maps 命名文件，均必须属于已批准 catalog；未声明原生库不能自行“发现后批准”。源码、完整映射文件身份和 modules 在 before/after 保持；/proc/maps 原始地址文本只记录，不要求 ASLR 文本相等。
9. 一次原 MiniLM session 加载后才作 before snapshot；固定顺序 legacy0 → observed0 → legacy1 → observed1。无额外 warmup forward。若 legacy 在中途失败，其真实 forward prefix 仍按科学核保留 unknown / 0..1 上界，不能倒填 0。
10. 只有已接受的四个原始输出文件及 SHA 被传入唯一 ignored exact Rust 用例；沿原 Reader、Cell/journal、grant/worker、validator 和 completion。两个实例各一次真实 Reader 成功与一次 fixture completion；失败、重复和 reset 用例保持原门。
11. 最后重读所有固定输入、源、运行库、保全产物、四 packet 文件。原 Owner 仍要求 wait/ECHILD/双 EOF/自然进程组消失、首错与 cleanup 正确。H0、完整双流 EOF 和最终 MANIFEST 必须同时成立，早写的 RESULT.passed 单独不构成通过。

## 作用域与 socket

新 ROOT 为 `/home/qian-qi/.cache/ndu-mm384-282018-v2`。原 `Host::new` 使用 `tempfile::tempdir()`，原 issuer 在其中创建 `feature.sock`。较长的早期规划路径会超过 Unix socket 路径空间，现固定 TMPDIR 下典型 6 随机字符路径长 87 B。

活动采样只允许本 integration tmp 下 `.tmp<bounded ASCII alnum>/feature.sock`：当前 uid、0600、nlink1、size0、0700 canonical 私有父目录，最多一个。strict 首末扫描不允许遗留 socket；最终 TMPDIR 必须为空。没有放开其他 socket、FIFO 或符号链接。磁盘扫描沿原实现，是有界采样而非全程原子 filesystem 快照。

原两个生成 symlink 例外只限 bubblewrap LICENSE→COPYING 与固定 nucleo LICENSE。其余受控文件保持原门。原 10 个 Cargo pack/idx alias 例外只在新 cache 的后续观察中允许精确两名同 stamp + whole pin；初始复制必须 nlink1，旧 cache 不写。

## 预算与失败保存

build 请求上限 1800 s（work 1680 / final 1760），8 GiB、CPU200；Cargo 独立 1500 s，list 各 10 s，8 个纯例各 20 s。integration 上限 600 s（540/580），8 GiB、CPU200；numeric child 180 s（160/175），真实 Rust 120 s。这些是拟议硬上限，不是已观察到足够的运行时间或资源。

父 byte reader 的总 returned-byte 上限 8 GiB、200,000 calls 保持原值。integration 在启动前扣除 4,606,787,589 B 的嵌套读取上限：原 Epoch 2 GiB、numeric 本地 256 MiB、原构造器 24 MiB、cpuinfo 1 MiB+1、bootstrap 16 MiB、原 Rust executable reader 2 GiB、四输入 393,220 B。再扣两个 Owner 各 1 MiB 的返回 stdout 预约；父剩余 3,981,049,851 B。numeric 32 MiB 写入也从父 1 GiB writer 额度中预约。原 Owner pipe/log I/O 另有每流帽，不能伪称已被全部 filesystem syscall 计量。

每阶段完整 RESULT 上限 16 MiB，父 MANIFEST 1 MiB；numeric 另存 REAL_CHECKS≤512 KiB、两个 packet 各≤128 KiB、invocation 各≤64 KiB。Evidence inventory 最多 256 文件、写 RESULT 前合计≤1 GiB。Cargo target 不冒充不可变证据，但仍进入 12 GiB active / 20 GiB aggregate 的完整磁盘采样。所有预算、当前 free-space 与耗时必须实际通过；失败不自动扩帽或重跑。

同一个 H 的未知返回只允许原 exact request/key 的幂等协调；终态失败不能换 key 重放。若 Root later 修订源码，必须新身份和保留原件。

## 当前不能声明的内容

两个真实文本只证明冻结 tokenizer/encoder 的完整 384 维 F64→Q24 传输和完成协议关联。它们不是任务质量统计样本。Rust head 和回声 driver 明确是 protocol fixtures；没有给出已训练的兼容 384 维 sequence head、语义 decoder、Native CLI 真实 invocation provider、完整未来 g/c、真实 physical price 或全模态可用性。

原型 numeric binding 模板 actual=false；历史 `/workspace/scratch/.../multilingual-minilm` 不属于本英语模型，也没有证据证明属于 ROG。当前模型/运行库缺失时准入必须失败，不能安装、下载、补默认目录或用 hash/random embedding 代替。

## CPython3.14 / ORT1.24.1 最小版本后继

相对原 e8e74c944f81b9b6d6a6f401f26b3d7a641fd7e0，三个Python只改两个ROOT常量为等长v2根，以及minilm_epoch的ORT版本门和描述；TREE.json.root与CACHE_PLAN.json.root也各改一个等长字段，满足原严格root比较。两份JSON的10505源成员和2268缓存成员逐字不变，完整正反unified diff及紧凑精确byte-splice同时提供。原Rust科学源、原Owner、compiler/default-features/lock、13命令、8纯例/4forward/1真实Cell、所有数值帽均未改变。当前source21文件总2106642B，比父增加18B。

原三包版本保持NumPy2.3.5/tokenizers0.22.1，ORT从1.23.2改为1.24.1；这建立新的待观察数值epoch，不能继承旧epoch或旧失败为通过。部署与本资格分离：已有ABI正结果不提供模型前向；部署未来成功只提供文件来源，Root仍须独立给完整current numeric binding。所有实际槽保持空。
