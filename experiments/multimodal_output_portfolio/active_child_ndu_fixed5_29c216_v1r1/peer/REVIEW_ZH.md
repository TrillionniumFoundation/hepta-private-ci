# Gain continuation V1R1 最终独立源码回审

## 结论

**ADMIT_SOURCE_ONLY — GC-B01 已闭合；所审冻结范围没有剩余确定阻断。** 根可以据此审阅并填充实际来源、发布和预飞绑定，然后在独立 V1R1 命名空间运行原固定资格。此次准入只覆盖源码可执行接线、完整原字和静态闭包；没有运行候选、原生数值程序、模型、codec、有限差分、保存数据 reader 或任何 H 作业，也没有取得新的性能或质量结果。

V1 的 HOLD、原源、原 MF、原静态报告及我的首版同行报告保持原字。本报告不把 V1 改记为通过。当前 V1R1 仍要求根的独立实际环境/资源准入和完整正常执行、原件归档、独立保存数据读回，三者不能由本报告代替。

## 冻结身份与实际核验

| 原件 | 字节数 | SHA-256 |
|---|---:|---|
| V1R1 SOURCE_MANIFEST.json | 64,304 | a8425cd4fc100ac062fcedf4fcfc8c5e8e45e494e607d3e6f06ca34d2f1ca50f |
| V1R1 SOURCE_ORIGINALS.zip | 1,292,957 | 9f7bd0f0161ed6e48638702ed408a82a90ec0bd6f6d3964ee0490bacbcae8c55 |
| V1R1 delivery/HANDOFF.json | 6,914 | 7655dfdd9f407d10f7d65d0f90a0bf54efc4a06660af588a93fc1bf1e7768c61 |
| 原 V1 SOURCE_MANIFEST.json | 62,769 | 53f349d9f27b49ed58d20230ae809ea1226687c9ec4e24ee6f3c549947fb33ee |
| 新 gc_reverse.py | 13,517 | f5ae549dac55f5ecb9358caa849b757a810fbc3369dccf100371602f7fd2ceb0 |
| 新 gc_qualification.py | 8,568 | be9b53cd16d294e609af233560f57a677f366cb3036bab9177aae3c5eba4c9e7 |

独立标准库检查实际 exit 0。核验全部 321 个 payload 和 MF，共 322 个 ZIP 成员的唯一安全名称、CRC、逐成员 SHA、完整 EOF、ZIP 与源目录逐字相等以及整档 SHA；同时核验源目录精确成员集和检查前后身份。151 个 Python 仅 AST/compile，没有 import 或函数求值。3,612 项是身份、语法、差分和原字关系谓词，不是科学实验。

Active 268 个 payload 加 MF 共 269 件、其内部 Joint 240 加 MF 共 241 件及 paired 186 加 MF 共 187 件均按各自原 MF 核同，且与 V1 的相应文件逐字相等。原全部 311 个 payload 没有移除；其中 298 件不变，12 件发生声明的修改，另 1 件是重新生成的 metadata/STATIC_CHECK.json。新增 10 件仅为差分、修订说明和原始 provenance。没有新增可执行模块。FULL_DELTA.json 保存全部前后 pin 和新增清单，完整 REVISION.patch 已由原/新文件重新生成后逐字核同。

第一次本地元数据检查错误地要求 V1 根目录只有 MF 成员，因其已有 HANDOFF.json、SOURCE_ORIGINALS.zip、SOURCE_PACKET.json 三个外层交付原件而失败。失败、原检查器和原工具返回均保留。本次只在元数据检查器中明确这三个原有外层成员并分别记录身份；V1R1 的严格成员门不放宽，候选源码完全未改。第二次检查实际通过，不把首个失败隐藏或改写为成功。

## GC-B01 的具体闭合

原失败链是 qualification 清除 packet 身份后进入中心反向，数值 candidate tape 的完整保全随后到达 Store._stencil，而该函数要求明确的行身份。原门拒绝没有 packet 的 stencil 是正确行为。

最终接线如下：

1. source/gc_load.py 第 25、60–62 行建立同一个 Capture，并将其 snapshot 和 set_phase 一起传入 run_loaded。
2. source/gc_capture.py 第 51 行原字转发到同一个 Store.set_phase。原 Store 第 97–102 行仍检查截止、阶段格式、packet digest，然后同时设置 phase 与 packet_identity。
3. source/gc_qualification.py 第 94 行显式将同一个 set_phase 传入 gc_reverse.consume。对全部 151 个 Python 的 AST 调用点清点确认，这是唯一 gc_reverse.consume 调用，没有保留旧签名的调用者。
4. source/gc_reverse.py 第 152–154 行把 set_phase 改为必需的仅关键字参数，并拒绝非 callable；第 162–165 行在实际行验证之后、任何该行 _row_scalar 或候选反向保存之前执行 set_phase("center_reverse", row["packet"].identity)。
5. 两行各自完整完成后，第 199 行以同一阶段名清除 packet，再进行跨行参数和 embedding 聚合。没有拿第一行或上一行身份充当第二行身份。
6. Store._stencil 第 160–175 行原字不动，仍按实际 packet_identity 与模式构造归属键，原 source/shape/word 全读回门没有删除、放宽或补造。

因此 numeric candidate 请求和返回携带的 stencil 在反向保存时获得了正确的实际行归属。set_phase 只调整保存器上下文，没有执行或重放 forward、C0、VJP；原生句柄和 ActiveStep context 的一次消费规则保持原字。异常仍沿原 failure/finally 路径传播，失败前缀不被成功标记覆盖。

## Reader 和命名空间兼容

保存条目的阶段名仍是 center_reverse，没有改成新的逐行 phase 字符串。gc_saved_relations.py 与 verify_saved.py 均与 V1 原字相等；reader 的中心图归属、16 个 context、五列返回、candidate/readout 实际 receipt、原生 wire、固定比较、public result 联结仍适用。新增 packet 上下文服务于原 stencil 归属，不替换这些 reader 判定。reader 仍只读取和核对已保存原件，不重新求 forward 或梯度。

所有运行代码、执行器和模板已清点，没有残留旧 V1 可执行 root/key/profile。完整历史 patch/provenance 中的 V1 标识是刻意保留的历史原件。

| 项目 | V1R1 实际声明 |
|---|---|
| profile | ndu.actual-active-child.same-N2-C0.v1r1 |
| science key | ndu-active-child-ndu-fixed5-29c21622-v1r1 |
| ROG root | /home/qian-qi/work/ndu-active-child-ndu-fixed5-29c21622-v1r1 |
| source root | 上述 root 下 source_package |
| science output | 上述 root 下 first_qualification_v1 |
| saved reader output | 上述 root 下 saved_readback_first_v1 |

输出子目录名保留 first_qualification_v1 不会回到旧 root；它处于独立 v1r1 根内。六份有改动的模板仅替换对应 root/key/profile，没有修改 executable、参数次序、CPU、AS、wall 或成功门。schema 的 v1 后缀是原数据格式版本，不是旧候选身份，消费者以实际 MF/profile/key/root 另行核同。

模板中 source SHA、实际 publication、root review、normal 和归档 pin 仍为 null；这些是拒绝空值的真实待填项，不是已完成的运行准入。ROOT_BINDING 要求根审阅原件、同一 MF、真实发布、24 文件预飞、原环境与资源接受，以及明确禁止新 target。源码 peer 不代填这些事实。

## 数学、调用和资源范围

两处逻辑修改以外，gc_contract 仅 PROFILE/KEY 变化，gc_runtime_contract 仅 PROFILE/KEY/ROOT 变化；去掉这些声明后 AST 全等。其余 forward、objective、terminal、active reverse、费用、direction、step、容差、原 native 和 retention/closing/reader 均原字不动。PROTOCOL.json 去掉新 key/profile 后与原版完整相等。

固定矩阵仍为：5 个完整 N2 forward，10 行；80 个真实物理 child 和 1,280 个实际 tick；80 个 Active candidate；90 个 readout/head 对、90 个 target-free terminal；235 个 CE cell 及 470 个 raw/zero CE 原调用；40 LINEARIZE、8 VJP、HELLO/QUIT 共 50 个原生命令。中心 16 个 Active context 各有五列，80 candidate raw PB、80 child readout PB、80 physical PB，另 common candidate PB 40、root readout/initial/input PB 各 10。固定两方向对应五列共 10 个 FD 比较。没有增加 optimizer、encoder、hard codec 或新 target 调用。

GC-P01 文案修为每行 194 个 physics/prefix Recorder.call：root preparation 6、四个 common 分支合计 8、raw/parent 2、critic/policy 2、八个 physical 分支各 22（包括完整 full_rollout），合计 194。input 65 和 checkpoint 61 独立记账；Active、terminal、CE、native 另列。此修订仅补入原来已真实存在的八次 full_rollout 记录，不更改科学函数或预算参数。

原限制继续成立：J 使用本 profile 的原 raw-log 递归目标和逐层费用；四 H 是同一生成图上的预声明 smooth target-free probe，不是实际四模态硬任务质量。固定五列和两个 FD 方向即使以后通过，也只给该有限图和方向的经验资格，不给 uniform Jacobian 误差、IEEE 全程序等价、hard codec 梯度、自然 heldout 改善或 foundation 联合训练证明。

科学外层仍为 1 CPU、3 GiB 地址空间、3,600 s 工作加不超过 900 s 收尾、绝对 4,500 s；normal 4,800 s。原生子进程另有原固定上限。证据、原始字、归档和自由磁盘门分别保留 24 GiB、23 GiB、25 GiB、64 GiB。保存 reader 的 3 GiB/3,600 s 门也未变。这些是可失败的明确上限，不是运行时间、峰值或完成保证，也不构成公共 600 s/32 MiB 云 profile 的准入。

## 读取范围与交付

本次建立在 V1 独立全读 21 个新 Python、协议、资源、保全与关键继承函数的固定报告上；其阅读清单和完整 HOLD 已原字纳入 V1R1 provenance。本次全文复读两个改动执行模块、namespace 合同，沿 gc_load → Capture → Store 回调链及 reader 收尾重新核对；完整阅读所有 12 文件差分、两份实际 binding 模板和修订说明。全部 321 个 payload/322 个 ZIP 成员做字节检查，不把所有继承文件的字节核验冒称新一轮全文语义审阅。

交付包含逐文件 READ_LIST、FULL_DELTA、全包 STATIC_METADATA_CHECK、只做标准库身份/AST 的检查器、原失败与两次实际工具返回。可运行源码仍是作者/根冻结的 a8425cd4 包，本报告没有另造或替换候选。根是唯一后续科学和 H 执行者。

