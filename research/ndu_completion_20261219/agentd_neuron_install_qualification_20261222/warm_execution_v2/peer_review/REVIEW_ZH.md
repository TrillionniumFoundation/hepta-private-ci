# Agentd warm v2 最终源码独立复核

## 结论与范围

对最终索引 `bf5b597d80ed2923c9d150efea8bfe81ed008616` 所列源码、元数据，以及新增的 `CORE_FIX01` 做限定独立复核，**未发现新的确定正常路径阻断**。本结论覆盖源码接合、固定身份、原有 Owner 的最小差分、产物保全与收尾、预算算术；不表示 warm Cargo 或八个测试已执行通过。

本审阅仅使用 Git 只读与不可变 blob 创建。没有 H、宿主、Cargo、模型、候选入口或资格执行，也没有改 Git ref。静态字符串补丁、JSON 身份连接及整数预算加法不算候选执行。

最终包有 26 个 payload，共 344,623 B；另有索引和 MANIFEST。固定物化集合是 8 个 payload 加 SOURCE_FREEZE，共 9 个文件、141,481 B；Root 另提供 AUTH 与完整观察回执两个动态文件。不能把所有 26 个交付材料都当作 native 运行源。

## 1. 本次实际读取与保留的历史边界

46 个不同 Git 对象、574,214 B 均做完整 UTF-8 首末读取，原始字符串与 SHA256 相同。其构成为当前 26 payload + MF/index、7 个精确父对象、5 个已审 observation FIX01 依赖、4 份原正常引用观察摘要、2 份新正常引用的 Root review/H_READ。逐项身份见 READS.json。

原 observer FIX01 的限定独审索引是 `4c5c7b33218503878d416fb3cad1eecc6d2bd6aa`。本轮复用该已审读取/过程原语，核其最终 pins 和接线，没有重做原八个科学测试。

观察摘要正常引用为 `d93b459fb5add2ae027b294ef1a5039ef4261221`。新完整运输发布为 `363586c8f5d4b973f70b8f7fce3fad3de489a05b`，前缀：

`research/ndu_completion_20261219/agentd_warm_observation_20261222/actual_v1/`

本审阅独立全文读取 RESULT、OUTPUT_MANIFEST、H_STATUS、H_DISPATCH、ROOT_REVIEW 和 H_READ。原观察 H 为 `1a2b15520db-d253-2d950`，request digest 为 `71e5e6354c7d904bc2bcd65677f61ca4567c105ddb8b8cc2b753c869f8fc085d`。摘要和完整双 EOF 291/0 B 相互接合，RESULT 10827 B / SHA `2e413fd8531850d8968d709672402b86455d2f0b090613b4cb6415ae6fe0a54f`，MF 1553 B / SHA `e9a7305f209f1c022b805e83438f9d82251f3006aeee7ec7c4b3c21f5d6743b0`。

Root review 记录 14 原件共 49,818,954 B 已经由保留原字节的 ZIP 运输；ZIP 为 6,007,529 B / SHA `cced1f905845fc19cf65486f2fdfdf03971e2820ac4e642168232790a81befde`。**本审阅没有独立取回并解压这个 ZIP，也没有逐行审阅 49.8 MB 的完整大清单。** 当前 report 正确将本审阅的六份摘要读取与 Root 的完整运输核收区分。

原失败发布 `4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8` 不变；历史 group_absent=false、PID/PGID 未知，均未被当前 unit not-found 覆盖。新观察两次均有 525 项 cwd 访问缺口。Root review 和 warm 回执都明确不证明全局无写者，观察成功自身不授予编译权限。

## 2. 精确父差分及 CORE_FIX01

| 文件 | 父 blob | 最终 blob | 精确差分 |
|---|---|---|---:|
| run_agentd_neuron.py | e8de2fad11faba791253890148e7c8dd5a8b5af7 | 32063decddfbbb51225f7423ad37d6490ad798be | 10 hunks，+190/−151 |
| agentd_checks.py | 2bde3f036b5b6c84637804b2d0998ce1ee10d340 | a454598dcaad0a6ff9c813a18258dbb63fbe0fa3 | 12 hunks，+129/−20 |
| owned_command.py | f63107c6786ada223029e7ea0a572b5ed796f783 | 37b64cc5c94a59545e26512266be3d6e9e81901d | 1 hunk，+1/−1 |

上述 23 hunks、+320/−172 已按原字节正反重构相等。新增 agentd_warm.py 为 320 行。AGENTD_WARM_PLAN 与 SOURCE_FREEZE 的原父差分合计 8 hunks、+281/−118，同样双向精确。

Owner 唯一字节改变是 `DISK_INTERVAL_NS = 10_000_000_000` 改为 `60_000_000_000`；删除这一常数差分即逐字等于已资格 Owner7 父。close/reap/wait/drain 等实现没有改写。七个历史 Owner 资格不被记成新 cadence 的实际资格。

CORE_FIX01.patch `155076ea273a2a54be9d0a814e293c8f2df15d22` 对首稿 `ddcb777454ff0ff04f05f909e92cced6502331fb` 为唯一 1 hunk、+4/−2；正反逐字一致。旧首稿未执行的状态保留。

最终入口 453–460 行根据已保存的 `copy_created` 检查整个 execution_artifacts 目录的名称集合：

- 尚未创建文件时，只允许空集合；
- 已创建文件时，只允许实际 copy_path 的唯一 basename；
- 已创建而文件缺失、额外名称、未声明目录状态，均拒绝。

因此已创建产物被移走后，旧的 `all(empty)` 真值不能再通过此门。该修订没有新增大文件内容读取、Owner 调用或上限变化。产物内容、元数据和收尾全 hash 仍由原保全步骤负责，目录集合门不是内容门的替代物。

## 3. 输入身份、准入与授权

SOURCE_MAP 的 9 个新文件逐项对应当前 payload/MF/freeze，17 个保留 external 与 plan/freeze 全同。原 11 个 external pins 不变。工作树仍绑定固定源 commit `eed3f9e1e63c775135294da4c539c4361befa3c0`、10492 文件、110705193 B，Cargo.lock 原 SHA 不改。没有从项目最新分支静默取新 Rust 源。

完整 EXPECTED 角色集合独立重构为 80 个互异绝对路径：

| 角色 | 数量 |
|---|---:|
| 新固定源及 freeze | 9 |
| Root AUTH 与 observation receipt | 2 |
| 原 source/AUTH/external | 22 |
| 原失败输出及 MF | 11 |
| observer source/AUTH/UNIT | 7 |
| observer 输出及 MF | 14 |
| Owner runtime | 15 |

这不是只比数量；完整排序路径集合与冻结 STATIC 所列集合一致，已知 pins 逐项接合。15 项 runtime 共 18,965,582 B，两端全读的计划相符。

agentd_warm.py 67–122 行把真实 request、dispatch 的原 start_response、status、完整 read 以及 Root 的六字段限定审阅投影接合。请求 argv、原 freeze/AUTH、job identity、日志 seen/stored/EOF 和 stdout 中 RESULT/MF pins 都要相同。Root_review 必须是源码规定的六字段投影，不能把整个 5529 B ROOT_REVIEW 文档直接放进这个 exact-key 字段。

125–204 行完整读入原失败资料和 observation 的 13 个成员；INPUTS_BEFORE/AFTER 必须精确同值且角色集完整，然后核当前文件完整内容和 metadata；SOURCE/CACHE 要有 content_complete，PROCESS 只接受其明确的有界范围。观察摘要本身不能跳过这些读取。

当前 final AUTH 模板仍 approved=false、source_publication=null、两个明确授权 scope=false；observation receipt pin/publication 仍为空。REQUEST dispatchable=false，argv 的实际 AUTH SHA 为空。新 warm H/artifact/eight_cases 均为空，源码审阅没有补成通过。Root 已发表的完整观察可以用于后续填写真正的限定回执，不需要因此改冻结科学源。

## 4. 新构建、独立产物与八个测试

agentd_checks.py 232–319 行仅从原 Cargo JSON 的唯一实际 lib-test artifact 选择文件：包、manifest、src、kind、crate_types、default/production-cognitive-write features、一次 build-finished 成功都受门控。现有 single-link 普通可执行文件准入保持，不泛化成任意 hardlink 放行。

仅 Cargo 成功且原 Owner 完整关闭后开始保全。首次 full read 同时 hash 和复制，不先额外 hash 一遍；新目录和新文件 create-only，文件 O_EXCL/O_NOFOLLOW，保存 partial 前缀。实际写完 flush/fchmod/fsync，再同步目录并完整回读。两份 dev/inode 必须不同，新副本 nlink=1，mode/owner/payload 要相符。复制前还检查当前全任务 A+S≤12 GiB、free≥S+2 GiB。

四次完整产物读取分别是原件复制读、副本读回、原件最终读、副本最终读。list 与八个 exact 走独立副本；每个命令前后核原件及副本 metadata，避免把 Cargo target 的未来寿命作为隐含假设。

346–395 行仍为 1 Cargo + 1 完整 list + 8 exact，共 10 个原 Owner。八个名称、原 Cargo argv 与父 plan 完全相同。list 必须确实含完整八名；每个 exact 核真实一例通过、0 skipped、正确 filtered count 和实际名字，空过滤不能充数。没有重跑旧 Native35、原 40 项或 Owner7 资格。

单独保存一个 ELF 不等于复制动态链接器、全部共享库、工作目录或数据依赖。源码/协议正确保留这个范围；此审阅不据单一 ELF 宣称任意将来时刻独立可执行。

## 5. 收尾、第一错误与预算

入口 372–425 行保存首错，并继续尝试当前来源、cache、target/tmp metadata、proc、compiler/runtime、全部输入、两份产物及最后磁盘检查。原 observer FIX01 的 close 错累计清单在 Cargo 前和最终收尾都明确检查。后续错误不覆盖已有 first_error。

RESULT 较早落盘以后，若完整回读、固定输出集合、MF 或最后 strict scan 失败，487–501 行以非零退出，并尝试 create-only FINALIZATION_FAILED。因而不能只读早期 RESULT.passed 就判整个 H 通过；实际验收仍须完整终态及所有末尾输出。部分副本保留但不成为合格执行产物，不回滚、不自动重试。

独立整数复算：

| 项目 | 保守字节 / 次数 | 上限 |
|---|---:|---:|
| observation Reader | 1,422,161,586 B | 1,610,612,736 B |
| compiler/artifact/command Reader | 6,837,700,946 B | 6,979,321,856 B |
| 两者合计 | 8,259,862,532 B | 8,589,934,592 B |
| Reader 固定块/EOF/allowance 调用和 | 73,602 | 80,000 |
| 最大 artifact + Owner streams + metadata 写 | 622,854,144 B | 1,073,741,824 B |
| 正常非产物证据 | 57 件 | 64 件 |
| 正常加一件晚期失败记录 | 58 件 | 64 件 |

两份读取额度互斥，合计仍为原 8 GiB；不是各增一个总帽。总余量为 330,072,060 B。原 compiler 两遍费用项沿用已冻结父范围，本审未现场重扫编译器。byte_inputs 的显式预算不冒充 Cargo 自身或 OS import 的所有内核 I/O。

H/work/final 仍 1800/1680/1760 秒，Cargo/list/each exact 仍 1500/10/30 秒；8 GiB memory 是请求上限，不是实测 RSS。整根 12 GiB 包括保留证据、生成树、新 source/transport/run 和产物副本。60 秒全扫描与 1 秒 cheap-free 是节流条件，不是硬最大观察间隔；当前进程/目标树数量仍可能触发原调用、文件数、目录数或时间帽，表中余量不证明任何当前树必成功扫完。

## 6. 必须继续保留的限制

没有新增确定源码阻断，不要求为本审阅改最终包；但以下项仍是实际前提或证据范围：

1. 必须填真实 observation 回执、完整 publication 和明确限定 AUTH；不得将本报告当新 H 通过。
2. 历史 group_absent=false、当前 525 项 cwd gap 和未来外部写者未知都保留；不存在全局互斥证明。
3. 本轮仅旧固定八个 Agentd 机制测试，不证明 daemon 已常驻部署、生产多模态 NDU 或完整神经最优。
4. 本审独立读取六份观察摘要，完整大清单/ZIP 的运输核收来自 Root 明确记录；两者不混写。
5. 没有候选执行；warm 编译时间、缓存命中、产物大小、八例结果仍须 Root 的唯一真实 H 给出。

本报告与 STATIC.json、READS.json 一起构成限定的源码/身份/预算独审记录。
