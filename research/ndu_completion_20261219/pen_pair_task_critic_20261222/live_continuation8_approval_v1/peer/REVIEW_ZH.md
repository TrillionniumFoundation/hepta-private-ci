# live8 外层限定独立审阅

## 结论与范围

对 DELIVERY_INDEX 82ede2535ae81e67b5a048c9b85a59d6f8e6cef1 指定的最终外层，未发现本次限定范围内新的确定阻断。此结论只涵盖源码、字节身份、接口关联与有限预算算术；没有执行 Python、Rust、Cargo、候选诊断、模型或 H，没有改动宿主或 Git ref，也没有把旧 Rust 独审当作本轮编译通过。

本次完整读取四份外层 Python、三份精确父源、首次 core 的两份被替换源、全部交付元数据、四个原 bundle 及其字节成员，并核旧 Rust 的 JSON 输出接口与新 parser。原 continuation 状态机和完整旧 Owner 的一般正确性不重新扩大审阅。独立首末读取共 37 对象、2,610,535 字节，逐字相同。29 payload 共 2,485,615 字节；新增外层资格、Root 批准、实际编译和实际 live8 的槽仍为空。

## 精确差分和源码绑定

PARENT_DIFF.patch 74c14cd2a6d347579e3bfd6540f66f45dc5b3342 已逐文件双向、零模糊重建：

| 父 → 候选 | hunks | 增 / 删 |
|---|---:|---:|
| worker_checks.py → worker_checks.py | 3 | 8 / 3 |
| pen_pair_build.py → pen_continuation_build.py | 8 | 33 / 50 |
| run_pen_pair.py → run_continuation8.py | 7 | 88 / 195 |
| 合计 | 18 | 129 / 248 |

RECONCILIATION_BINDING.patch c53f9d51cf16ebd1e08f27bbf1c6f957f290134e 也独立双向重建：live 模块 4 hunks +43/−7，entry 1 hunk +6/−1，总 5 hunks +49/−8。新 pen_continuation_live.py 是 277 行完整新模块，不把它的全部内容混计成三父差分。

完整四 bundle 解码 181 个 UTF-8 成员与两个 base64 二进制 fixture，各自内容哈希及 mode 与 BASE_PEN_PLAN 原 183 文件、1,987,197 字节全同。三新增 Rust 路径均原先不存在；追加 49,479 字节后，完整 186 文件、2,036,676 字节映射与 WORKSPACE_PROJECTION 全同。递归排序、紧凑 JSON 加末尾 LF 的独立映射 pin 为 29,336 字节 / 9ec5bf4e1d57cfd99cb3a60210e829b18539e73a9accda219305d9ec49545aed。

18 个 source payload 加 freeze 为 19 个原生文件、2,339,932 字节。逐个 source freeze、plan core、materialization map、MF、AUTH/request 当前 source/output 路径和完整 pin 已相互核同。map 只 create-only；批准 AUTH 不被模板代替。原 Owner 6b52886a069e834bb7a76ec6302da90ab971b423、IO 389ef67adcc409a9b530bbafbed9be0b80ee73a5 及 prepare/Meter 原字保留。原 Cargo.toml、Cargo.lock、24 个锁定 archive、31 个外源合计 2,326,690 字节均未更换。

## 前序 teacher / reconciliation 的消费

pen_continuation_live.py 57–177 与 run_continuation8.py 95–116 的顺序正确：先完整读取、核对 12 个固定前序文件及 AUTH 中的精确 pin，再创建新输出并进入 build。原 data H0、build H0 与科学 H1 分开；原科学结果明确要求 all_fixed_work_returned=true、completed=false、QUALITY=false，并保留原 entry 的已知回执快照别名错误。

新增只读 reconciliation 必须由 Root 以完整 H0 和正常 publication 批准，模板不自授许可。consumer 要求新 pack passed、无 first_error/cleanup，6 个完成名称、8 次 report、38 个原件首末身份相等、13 个 source 首末相等、runtime 首末相等，40 个 archive 成员及 19,599,360 字节未压缩尺寸。其 SOURCE_FREEZE 精确固定为 1,720 字节 / a665a33fd57f780b4bad27330d27c137bec1fecefb070e8995cd5a2ba9a38bb6。五个将直接消费的原科学文件分别与 pack 原输入和 archive 成员 pin 连接。

这些字段与已审生产者 CONSUMER_INTERFACE.json 67fe8d3668517dbfbff6e413868ce4dab372a89c 相合。外层自身不解压或重新全读 ORIGINALS.tar.gz；完整 archive 收回/验收明确是 Root 的先决条件。因此本报告不代替尚未读取的新 reconciliation actual 或 Root 的运输验收，也不把原 H1 改成 H0。

只从完整已固定 INFERENCE.json 中解析前两对 critic_fit 输入；只取完整固定 teacher_00 的前四个原 JSONL 行用于比较。其余标签、校准集和测试集不进入新动作选择。原 teacher 的后态不用于恢复 live session。旧 binary 仅由已接受 RESULT/MF 提供来源身份，不被再次执行。没有重放旧 wire tests、完整 teacher/test、fit 或训练。

## 原编译、产物保全和两次 Owner

pen_continuation_build.py 177–319 仍在独立新 workspace/vendor/cargo_home/target/tmp 中运行原锁定、离线、默认 features 的 ci-test；-j1 与 x86_64-unknown-linux-gnu 不变。唯一 compile_continuation_binary 构建真实 hepta-pen-pair-experiment，严格从 Cargo JSON 选择固定 package/manifest/src/kind，要求唯一成功 build-finished。

选中产物先经原同一 target 内一链接或精确两名字规则核验，再保全为独立单链接、0755、至多 16 MiB 的 execution_artifacts/inference。新 live 只执行该独立副本；原 Cargo 产物和副本各有收尾全读/metadata 门，不把旧 target 文件的曾经存在当作当前可用。

worker_checks.py 45–107 的新增参数只允许 bytes stdin ≤262,144，stderr cap 为非负整数且不超过原 stdout cap。原 run 仍唯一启动/关闭子进程；调用点分别为 compile 210 秒、stdout/stderr 各 16 MiB，以及 live 60 秒、stdout 4 MiB、stderr 64 KiB。entry 正常路径要求恰两个 complete 原 Owner 观察。实际 returncode、wait、ECHILD、group_absent、双 EOF、无 cleanup_error 和完整流 SHA 均仍是通过条件。

本版在每次命令返回时立即重新读取持久 receipt JSON，并把反序列化后的独立对象留存。returned receipt 只在该返回边界同持久字节比较；后续 Meter 采样不再借共享 report 对象修改已观察 receipt。末端 manifest 对的是独立 receipt_pin、stdout_pin、stderr_pin。原 Meter/Owner 源无需因这项消费方式另行更改。

## 129 行、实际 paid Emit 和额外计量

pen_continuation_live.py 179–244 对齐已冻结 Rust bin 的 live_route/live_complete JSON：8 个 route，各 15 snapshot 加 1 route footer，最后 1 batch，共 129 个 LF 行；单行 16,384 字节门、总体 4 MiB 门和 schema/case/route/顺序一致性共同约束。每路 12 个真实 point step 后调用原 Emit0、Emit1；终态 paid mask=3、Complete、held 全零、无首 fatal。teacher 仍仅比较，不被构造成新完成回执。

正常有限计数为 16 begin、96 point、16 paid Emit、120 snapshot、64 teacher-child 比较和 8 commute 比较。15 维全部 route 上界为：
[192,16,2304,4608,4608,2304,2304,2304,2304,7680,384,2304,2304,96,9216]。
其中 hit 槽 6/7/8 按实际 spike 计且各 ≤2304，其余维度在正常完成时取精确值。parser 要求 8,808 word pairs、22,844 integer pairs、4,722 boolean gates。一次 model load 的 48 gain/原谓词及额外审计谓词、至多 48 exp/48 ln1p 单列；没有把 JSON、hash、copy、观察或额外 FFI 价计成已知物理成本。此处只是静态接线与数目核对，不是实际计数证书。

## 预算核算

H / work / final 为 600 / 540 / 580 秒；请求内存 8 GiB、CPU200，Python 写帽 1 GiB、新拥有树逻辑磁盘 2 GiB，原 sample 96 次与目录/文件计数门保留。Reader 总 8 GiB、200,000 calls；Owner stdout 预留 20,971,520 字节后，Reader 剩余帽 8,568,963,072 字节。没有把采样磁盘门表述成连续瞬时物理界。

19 source + AUTH 上界两遍为 5,204,152 字节，另 bootstrap 原 393,216 字节帽；12 前序文件两遍上界 38,797,312；31 外源两遍 4,653,380；两 compiler snapshot 各至多 2 GiB，均仍受共享 Reader 帽约束。四 bundle 来源校验与 vendor 解包沿原限制，未增加网络下载或放宽 archive 类型。

正常证据包括两份 argv/stdin/双流/receipt、RESULT、保全 executable 和 MANIFEST，共 13 文件。独立相加 63,324,160 字节，小于 96 MiB 的 100,663,296 字节帽，余量 37,339,136。129×16,384=2,113,536 字节，小于新 live stdout 4 MiB。声明的独立上界不保证所有极端同时达到时仍能完成；共享读写/条目/时限可以先拒绝。没有承诺 8 GiB 必然足够或实际编译能在 210 秒内完成。

## 首错、晚错和通过条件的边界

新的 build/live 在异常时保留 first_error、已观察 command/receipt/流与 parser 前缀，entry 再逐个完成 source/AUTH/前序文件末读并收集 cleanup。部分 route 只有已 flush 的 JSON 前缀可称已保存，未返回 route 的内存快照没有被宣称 durable；没有自动重放。

run_continuation8.py 119–198 的正常 RESULT passed 依赖 build passed、entry_error 空、entry_cleanup 空、byte CLEANUP 空。随后 exact 12 个 manifest 成员、原 stdin 和每个 receipt/流全 pin 再连接；末端仍拒绝晚期 Reader/writer CLEANUP。若 RESULT 或 MANIFEST 写入/回读/末端 stdout 发生晚错，顶层 exit1 并保留原 first_error/entry_error 与已写前缀，不覆盖既有文件。

因此 RESULT 内部 passed=true 不是充分验收条件。Root 仍必须完整收回最终 H0、双 EOF、无截断/运输错误、完整 MANIFEST 及原日志，并核实际两个 Owner 和 129 行结果。新 AUTH 的 12 输入 pin、compile/reconciliation H、reconciliation archive/publication 及批准仍待 Root 填真实值；任何缺项都不可从本次源码审阅补成成功。

结论仅为：上述固定新外层在所审接口、字节和有限预算范围内无确定新增阻断；不改变原科学负结果，不认证收益改进、一般停止过程等价、硬实时成本或新执行成功。
