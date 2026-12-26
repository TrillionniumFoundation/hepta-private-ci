# MiniLM CPython 3.14 / ORT 1.24.1 科学后继：独立增量审阅

## 结论与范围

对象为最终索引 3d370fc715ec8c3b34e80e660d33bdf0e197e10e，父 e8e74c944f81b9b6d6a6f401f26b3d7a641fd7e0。限定源码、完整字节差分及实际前件接合范围，未发现新增确定正常路径阻断；不要求修改冻结后继。这不是当前机器 runtime、Rust 编译、四次 ORT 或真实 Cell 资格的实际通过。

只使用 Git 读取、不可变 blob、静态 JSON/哈希/补丁/整数核对。没有候选 Python/Rust 运行、H、宿主、Cargo、ORT、下载/安装或 ref 写入。此前 c1c042 resolve/deploy peer 与本科学后继分别审阅，不能互相代替。

## 1. 完整身份与差分

最终 41 payload、MF、索引、父索引、15 个父目标及原 84 B v6/__init__.py，共 60 个不同 Git 对象、8,185,720 B，首末两次全字节相等。详细语义审阅范围是下表增量及原 runtime/Owner/产物接合；没有重新审阅全 10,505 个生产源码函数。

| 分组 | 文件 | hunk | 增/删 | 独立结果 |
|---|---:|---:|---:|---|
| CORE_DELTA | 3 | 3 | +4/−4 | 正反原字相等 |
| METADATA_DELTA | 10 | 44 | +140/−119 | 正反原字相等 |
| TREE_ROOT_DELTA | 1 | 1 | +1/−1 | 正反原字相等 |
| CACHE_ROOT_DELTA | 1 | 1 | +1/−1 | 正反原字相等 |

三 Python 只改 minilm_start.py/byte_inputs.py 固定 ROOT 为等长 v2，以及 minilm_epoch.py 第 31–33 行 ORT 版本门/说明。epoch 增 18 B，其余两件长度不变。21 native 共 2,106,642 B，相比父 +18。20 payload 中 15 件原 blob 不变，5 件变动为三 Python 和两清单；freeze 是第 21 件。

另独立按 ROOT_BINDINGS_DELTA 核精确 UTF-8 byte-splice：TREE offset110 替换52 B；CACHE offset255 替换51 B。全其余原字节不变；删除 top-level root 后完整 JSON 相同。因此10,505源/110,829,486 B及2,268 cache/343,508,292 B全部成员字段、历史来源、mode/blob/size/SHA未变，不是重新选最新分支。

freeze、21项 map、两 AUTH、两 request 的原字节 pins、路径和 freeze SHA逐项接同。TREE 的 __init__.py 原行仅列 Git blob/84 B；独立读 ae85bb2330104a0ace3d9e3910f947814fc1038b，得到 e48c0b6136220a43e666e0616e415b365f4041f4ce1211846d9a144d7073bfed，符合 numeric freeze。tree_snapshot 第121–125行本来核 Git blob/length，并在存在 SHA256 字段时追加比较，故不是字段缺失导致的运行阻断。其余4件 numeric 源 SHA直接对齐。

## 2. 原13 command和产物不变

13项是13次 Owner command：build 11（Cargo一次、normal/ignored两inventory、八exact），integration 2（含四forward的numeric子进程一次、ignored realCell exact一次）。逻辑科学计数仍8纯Rust、4真实ORT、1真实Cell，而非13个独立科学用例。

run_minilm.py 第59–83行的 crate/default features/--locked/--offline/profile/target/八原名均与父同字。第50–56行要求唯一summary的1 passed/0 failed/0 ignored及实际名称；第68–76行核八名normal且非ignored、Cell同时在all与ignored，空filter不能通过。

minilm_guards.py 第202–256行仍从本次 compiler-artifact 唯一选择真实lib-test，核该次 target/deps 下普通nlink1，在首次全读时create-only保全execution_artifacts/worker_host_lib_test；副本全SHA、独立inode、nlink1、0755、readback/fsync。不同实际布局保留失败，未放宽为任意硬链接。第259–265行尾核原件与副本。integration 的 accepted_build 第86–107行要求H0/双EOF、RESULT/MANIFEST、11闭合command、八原名、同freeze与保全副本实际pin/metadata；不依赖可能消失的Cargo target路径来做后续执行。

Owner、worker_checks、reader、disk、锁、Rust科学源、numeric forward和六固定英语模型字节均未改。

## 3. 新运行库必须实际准入

父build/integration使用系统 /usr/bin/python3.14 的stdlib外层；run_minilm.py 第112–134行的numeric解释器来自实际 NUMERIC_BINDING.runtime.python.executable，保持-I/-S/-B及固定单线程环境。系统父解释器不被冒充为新venv的数值身份。

minilm_epoch.py 第23–64行要求 actual=true、executable/prefix/exec_prefix/version/little-endian、NumPy2.3.5/ORT1.24.1/tokenizers0.22.1 精确相符。runtime catalog与本地pins disjoint 合并后≤2048，全部文件第三方import前全SHA；critical≤32、aliases≤32、canonical允许根≤8。第71–102行禁止Torch、核module/map catalog、实际origin/providers，只有精确__mp_main__单例别名获准。

minilm_numeric.py 第95–147行核七模型文件（source.json有真实bytepin且语义等原MODEL_SOURCE）、AVX2、五源、全preflight，随后单次model-load/before snapshot/固定四forward；第152–179行尾核after/source/model/binding/AUTH。本次版本变化是新epoch，不能继承旧数值一致性。

ABI c9cae113…只证明普通CPython/stdlib存在。BOOTSTRAP_INPUT_CAPTURE 第13–23行明确由Root在resolve之后保存、全读两stdlib源码和真实所选pip wheel，再批准deploy；不猜pip版本。安装成功也不替代numeric闭包或科学资格，科学H不自动安装。

## 4. 预算、失败与审批

与父 BUDGET 比较，除owned root和实际源+18 B外全部数字帽同字。独立复算 integration 嵌套预约：
2 GiB Epoch +256 MiB numeric reader +24 MiB原构造器 +(1 MiB+1) cpuinfo +2 GiB原Rust image reader +393220 B四packet +16 MiB numeric bootstrap =4,606,787,589 B。
父8 GiB再扣两个Owner各1 MiB返回stdout预约，剩3,981,049,851 B；numeric32 MiB写入从父1 GiB预约。父reader是returned-byte门，Epoch另有请求预约门，不能宣称所有import/loader OS I/O都计入。

build1800/1680/1760 s，integration600/540/580 s，8 GiB/CPU200，原每命令期限与磁盘帽均未变。根等长，原短socket例外和strict末尾TMPDIR空门不变。没有实测当前free-space/RSS/冷编译充分性；不足照原门失败。

run_minilm.py 第288–307行和numeric第177–193行在写最终输出前算局部passed，晚期失败会转最终exit失败；因此早写RESULT.passed不能单独作为通过。须本次H0、双EOF、完整末MF/原件、cleanup空及Root核收。原byte_inputs.close_one在无主错的close失败时抛异常，不是静默吞掉late close。首错/partial前缀不被删除重试。

两AUTH approved/source_review_complete/materialization_complete=false；compiler_profile/numeric_binding/accepted_build/actual_H/source_publication仍null。REQUEST.dispatch_ready=false，numeric actual=false，所有未来runtime、build和integration槽均未被源码审阅填成成功。scope expiry由Root按真实运行前冻结，过期按原门失败。

## 5. 科学边界

这份后继仍只拟验证真实384维encoder输出到原Cell/completion的协议关联。八纯例与两文本不证明兼容384维语义head已训练、任务质量改善、完整生成器、多模态或物理费用。fixture head/echo driver的性质在合同中保留。当前源码审阅不产生任何新的机器、数值、Rust或模型实际结果。
