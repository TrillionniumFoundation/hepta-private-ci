# MiniLM 原 13 项资格：desktop 依赖缺口与一次固定路径核定

状态：source-only；本包未启动 H、未运行候选、编译器、模型或拟合，没有宿主写入、下载、凭据操作或普通 ref 写入。新请求由 Root 单次调度。原 8 pure Rust + 4 ORT forward + 1 ignored exact Cell 资格仍未执行。

## 1. 当前结论与可执行下一步

desktop 是值得继续的真实资源路线。Root 已接受的普通提交 `7efcad398f461ee1e67bd0f25fcb97a0136276aa` 中，完整 desktop 观测给出持久盘可用 28,804,902,912 B、MemAvailable 114,468,302,848 B；原固定 Rust 1.96 路径和 GCC13/cc1/ld.bfd 路径存在。持久盘比 12 GiB 根上限 + 12 GiB 保留门合计多 3,035,099,136 B。这里没有资源预留、编译峰值或随后执行成功的证明。

下一步已经写成单个可派只读请求 `REQUEST.json`，完整源码与固定 stdin 随包。它在 desktop 上完整 hash 原 97 个编译对象，加 5 个 manifest、2 个固定工具及 12 个 source/cache 指纹，共 116 件；另外仅观察固定 runtime/model 路径的 metadata，以及现有 Python 的 sysconfig 包目录。它不启动原资格、ORT 构造器或包 import。原编译 profile 的 64,682 B 文本以原字嵌入，保留纳秒整数，不由 JS Number 重写。

## 2. 已实际知道的差异

来源是上述正常 ref 的 `desktop/OBSERVATION.json`，blob `2cab2ece7e90eccf90bd7fd00c89dc6d6beffa3d`，23,896 B / SHA256 `d03d4e1ea3070d2f7808d41f0261b707bd760170d2c70e764772b69ccd5d30d6`。它是目录项/版本观测，不是文件内容核验。

| 固定路径 | 原合同字节 | desktop 观测 | 可以得出的结论 |
|---|---:|---:|---|
| /usr/bin/x86_64-linux-gnu-ld.bfd | 1,890,472 | 1,359,128 | 已确定原字节身份不相等 |
| /usr/libexec/gcc/x86_64-linux-gnu/13/cc1 | 30,619,688 | 30,487,984 | 已确定原字节身份不相等 |
| /usr/bin/git | 4,551,864 | 4,066,232 | 已确定原字节身份不相等 |
| /usr/bin/python3.14 | 7,477,160 | 缺失 | 原入口不能原样执行 |
| 原 Rust 1.96 rustc | 646,032 | 646,032 | 长度相同，SHA 尚未知 |
| 原 Rust 1.96 cargo | 42,865,872 | 42,865,872 | 长度相同，SHA 尚未知 |
| /usr/bin/x86_64-linux-gnu-gcc-13 | 1,023,032 | 1,023,032 | 长度相同，SHA 尚未知 |

desktop 实际执行观察器的解释器版本为 Python 3.12.3 / GCC 13.3.0。原 ROG numeric binding 是 Python 3.14.4 / GCC 15.2.0，NumPy 2.3.5、ORT 1.24.1、tokenizers 0.22.1。原 NumPy `_multiarray_umath.cpython-314-x86_64-linux-gnu.so` 和 ORT `onnxruntime_pybind11_state.cpython-314-x86_64-linux-gnu.so` 是 CPython 3.14 扩展，不能把这些原字节直接放进 3.12 环境就宣称兼容。tokenizers 的 abi3 文件也不构成整个运行时兼容证明。

原资格根 `/home/qian-qi/.cache/ndu-mm384-282018-v2`、原部署根 `/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2` 和原 observer v4 根在 desktop 固定路径处均不存在。这不排除其他有来源的副本。新请求只增加两个先前准备合同中明确记载的 Agentd workspace/cargo_home 根，不猜任何桌面同步目录。

原容量 H 的六层 cgroup 链完整映射：该观察 H 自己有 128 MiB 限制，四层非根祖先的 memory.max 是文本 max，最顶层 cgroup 根没有该文件。缺文件不能解释成 0 或无限额度；旧观察 H 的限额也不是未来科学 H 的限额。完整观测包含 MemAvailable 前后与 mount/cgroup 原件；本次新请求只复查 MemAvailable/statvfs，不重复 cgroup 扫描。当前没有发现共享挂载候选，不等于证明所有共享机制不存在。

## 3. 最小已知落地量与未知项

按原完整 TREE、CACHE_LENGTHS 和 numeric catalog 的确定长度计算：

| 组件 | 文件数 | 字节 | 证据及边界 |
|---|---:|---:|---|
| 最终 checkout | 10,505 | 110,829,486 | 原完整 path/blob/mode 清单；没有在新主机证明可复用 |
| Cargo home 固定集合 | 2,268 | 343,508,292 | 原完整长度/SHA清单，保留 10 个 alias 合同 |
| 原 venv 已加载文件子集 | 113 | 82,442,254 | 原 182 runtime catalog 中落在 venv 内的文件；不是完整安装闭包 |
| 英语 MiniLM 模型及 source.json | 7 | 23,516,451 | 原固定模型文件，不改模型权重/tokenizer |
| 上述私有输入小计 | — | 560,296,483 | 原固定目标目录缺失 |
| 资格入口/支持源 | 21 | 2,122,447 | 原 d8fc 资格包的固定源 |
| 加入口源后的已知落地字节 | — | 562,418,930 | 约 536.36 MiB；没有包含全部解释器/未加载运行库/编译输出 |

这不是“至少必须从网络传输 562 MB”。两个已知 base-copy 根或其他经来源固定的对象可能复用；重复内容可减少传输。反过来，113 个已加载 venv 文件不足以证明迁移闭包，完整安装、Python 标准库、loader/native 依赖还可能增加落地量。原全 182 文件 catalog 总量 104,570,698 B，其中 69 个非 venv 文件为 22,128,444 B，与编译 profile 可重叠，不能盲目加总。

若坚持原工具字节，已知缺失 Python3.14 加三个长度不符工具所对应的原字节合计 44,539,184 B；这只量化严格旧身份的缺口，不要求覆盖 desktop 的 /usr 文件。原 97 编译对象合计 637,943,421 B，也不是一份完整可迁移 OS 闭包。是否保留原字节或采用新已审 compiler epoch，必须在新准备方案中明确。

## 4. 本次固定路径请求覆盖什么

1. 完整 hash 原 97 个 resolved 编译对象、5 个工具 manifest、python3.14/git 两个固定工具。原别名另做 readlink/metadata 观察，不跟随未批准的 symlink。比较 bytes/SHA；新 host 的 inode、设备号、时间另记，不要求伪装成 ROG。
2. 两个精确来源已知的 workspace 根各读 Cargo.toml、Cargo.lock、worker-host Cargo.toml 三个指纹；两个已知 cargo_home 根各读 serde/syn/tokio 三个固定归档。四组共 12 件。命中只足以推荐后续完整清单核验，不能替代 10,505/2,268 全树核验。
3. 原 182 runtime 和 7 model 路径只读 metadata；与上一步重叠者可引用已经完成的全 hash。不同 runtime 期望 pin 独立比较，不能因某工具 pin 通过就自动通过 runtime pin。
4. 对已经启动的 Python3.12 只读 sysconfig 的 stdlib/platstdlib/purelib/platlib、SOABI/EXT_SUFFIX；仅在其报告的 purelib/platlib 下检查 numpy/onnxruntime/tokenizers 目录和 __init__.py。没有 package import、RECORD 遍历、pip、venv 搜索或版本推定。
5. /proc/cpuinfo 有界读取 common flags，观察每个可见 CPU 是否有 AVX2；这不是 ORT 数值资格。前后 MemAvailable/statvfs 仍是无预留观测。

文件长度与 SHA 核定使用路径各组件 O_NOFOLLOW 和 FD，完整读、fd/name metadata 前后以及最后一次固定路径 metadata。不存在项只报告当时缺失；不是全时段断言。没有全局原子快照，也没有禁止其它进程写的锁。Root 必须消费完整观察结果、close/late failure、原 H 终态及双 EOF。

## 5. 迁移时哪些原门需要明确后继

以下定位来自 SOURCE_BINDINGS 内完整原件，原 scientific 8+4+1 不因迁移改动。

| 现有实现 | 实际约束 | 最小可审后继 |
|---|---|---|
| run_minilm.py 入口 | sys.executable 必须 /usr/bin/python3.14；固定 source/output roots | 按真正选定的解释器和 create-only 新根改常量；新 SOURCE_FREEZE/AUTH，旧失败根保留 |
| build_profile.snapshot | 读 TOOL_PLAN manifest/fixed pins，97对象和每个alias完整metadata | 原 SHA 能复用；新设备/inode/time必须形成新的原始 profile。若 ld/cc1 字节采用 desktop 版本，显式新 compiler epoch |
| run_minilm.py compiler_before 等式 | 整个 snapshot 与 approved expected_profile 相等 | 不能只改 metadata 去冒充旧 profile，也不能取消门；Root 接受新 profile 后完整前后比 |
| runtime_snapshot / OWNER_RUNTIME | 原15个 Owner运行库完整 pin | 新主机重新固定真实 Python/ctypes/libffi/libc 闭包，原 OwnedCommand 实现保留 |
| observer_snapshot / 四字段投影 | 原 v4 observer 根、完整11输出、candidate原字和四个Root填槽 | 新主机需真实新observer及原完整关闭证据；不能把旧candidate四字段之外偷偷改成新主机库 |
| MiniLmEpoch.preflight/imports_complete | interpreter prefix/version/executable、三个版本、完整 loaded files/maps/origins/aliases、CPU provider | 明确新 numeric epoch；保留包版本/算法合同，全部新对象实读，不伪填旧pin或删延迟加载门 |
| minilm_numeric.model_snapshot | 7原模型全字节，完整冻结英语模型身份 | 模型只允许同bytes/SHA迁移；新绝对目录/metadata明确，不换多语/哈希特征 |
| cpu_observation | 原绑定完整 CPU capabilities 且 AVX2 | 使用 desktop 新实际 CPU 绑定；同x86_64或AVX2不是数值输出相等证明 |
| source/cache/retained binary门 | 完整清单、原模式/alias规则、输出完整读回 | 新copy后完整核，保留原12GiB floor/根帽和8GiB科学H；独立保全新ELF |

本包引用的 d2fa minilm_guards 是继承资格源；Root 另已给出 guard-only 后继正常 `1da93a38da4960f893e0c591ec35472426574c73` 与 actual `f75e3bbd42ecfed47852152fc36518f429049b4d`。本次没有重新读这两份原件，也不建议用旧 helper 覆盖修复。任何迁移源码须叠在 Root 接受的最新 guard 上。

## 6. 明确可选路线，不假称已经具备

优先路线是在已有 desktop Rust/GCC 体系下建立新 compiler profile，同时保持原工作区、Cargo.lock、default features、offline argv、Owner和测试名单。先完成本次97对象全hash，再决定确切差分；工具字节不同本身不意味着原科学不可移植。

数值路线分两种，尚未选择：
- 如果固定的现有 3.12 scheme 中发现兼容的同版本 NumPy/ORT/tokenizers，下一步完整读取其安装/加载闭包并生成新 observer candidate。必须实际满足同英语权重、真实tokenizer、384维、CPU-only、原F64/Q24转换和四forward/Cell约束，不能把包目录存在当资格。
- 如果没有这样的现成环境，考虑从已接受原件取得完整 Python3.14/runtime 依赖闭包，放在新的私有前缀。原 venv 依赖 /usr/bin/python3.14 和对应标准库，直接复制 venv 或只复制113个加载文件不构成可运行部署。需单独冻结可重定位路径、loader/stdlib/扩展闭包及新observer。当前无下载、安装或系统文件替换授权动作被执行。

两条路线都要保留负结果和全部原13操作，不把额外observer构造冒充四forward，也不以其他Python384参考实验替代原Rust/Cell资格。真实新Host ABI、CPU、浮点库和输出的可比范围由新资格结果决定；fixture head仍是协议资格，不升级为已训练语义质量证明。

## 7. 支持的运输接口

前一 operator-capacity 包 `be35db49cb2208658375e5ee4adc9ecb32c38642` 已保存 enabled-tool 原契约：h_binary_read(host,path,expected_version,offset,limit) 每chunk≤64KiB；h_binary_upload 以 upload ID/offset 分块，commit核总长度/SHA；h_binary_write≤1MiB 且 expected_version=absent 为create-only。可以由Root沿这些正式二进制接口搬运已固定归档，所有原件读前后版本/wholeSHA、新件create-only与全回读必须另列。

当前没有从工具目录证明直接跨host copy/checkout 或共享workspace接口。directory_create/move和file_move仅支持controller-local，不可冒作desktop远程目录工具。未查询Git远端凭据、未建隧道、不运行rsync/scp、不猜共享挂载。归档创建/部署目录若需要新只写准备H，须在依赖核定后另有具体源码/请求；本包没有启动它。

## 8. 请求、工作帽与接受含义

唯一 key 为 `ndu-mm384-desktop-dependency-inventory-282018167c22-v1`。host=desktop，/usr/bin/python3 -I -S -B -X pycache_prefix=/dev/null，H120/256MiB/CPU100，body work100秒/final检查115秒。116文件原期望总653,517,966 B，每文件最多额外1MiB长度容许，总可读文件长度≤775,152,782 B；另有小型proc读取。请求与返回字节各硬帽1GiB，16384read/16384open/32768metadata，最深20组件、最多21个显式活FD，stdout≤512KiB。任意短读或慢盘可能触帽而保留失败；这些是有限上限，不是已证明足够。启动/stdlib和H日志成本没有伪装成body内物理I/O。

本次 successful observation 仅表示检查流程完成、前后metadata门及close通过。文件缺失/不同可以与 observation_complete=true 同时存在；qualification_ready永远null、numeric_epoch_accepted永远false。若输出过帽则只有受限失败摘要，Root不得接受为完整库存。

## 9. 交付范围

本包只有新增只读观察器、精确stdin/request、本报告、来源、预算、静态接合记录。没有修改原MiniLM13、桥17运输包或任何失败记录。所有新实际结果、profile、numeric epoch、完整copy、资格成功字段均空。数据来源只包括既存工具/运行时/源码元数据和Root资源观察，没有读取PEN/UJI/CAL/test或任何模型数据内容；模型路径只作为既有pin合同列举。

完整来源pin及读域见 SOURCE_BINDINGS.json，字节与请求嵌入接合见 STATIC_CHECKS.json。没有运行本观察器、Python parser/compile、候选或新测试。
