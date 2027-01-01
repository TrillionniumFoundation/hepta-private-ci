# PR8937 HIA 最终后像独立审阅

## 结论与身份

在固定 b38 来源、最终 32 个输入和本次实际 62 个生成后像的范围内，未发现需要阻止这组元数据提交的来源错配、历史保留破坏或门槛放宽。完整原件、前后像、依赖顺序、历史逆投影和原 45 个方法的实际日志已独立核验。这里接受的是精确来源绑定维护及其原有元数据控制；没有新增 HIA 原生执行、模型实验、项目构建或远端 CI 资格，也没有把历史资格转记给新输入。

固定源为 `b38ef5db4647304d0163ad4d409d0e9b76a8cbdf`，原生成器 Git blob 为 `3d2e0a1b424d69d8c8e7dece55229d96d95877ee`。本次输入来自最终 32 件索引 `fdef81643c28953bbf590f0b2275e6d7056f9a0b`；它的 9,836 B 原字节和 SHA256 `9acd9e18fa815c5d1c50a6124f84984b501ee827eaa7b0ddafe624a1d94c4c12` 已与独立读取的索引逐字一致。实际小索引 `a77e985bb2a74686e420827e9ae510799c699f90` 已通过 Git 全文回读，72,436 B，SHA256 `ae5ef43186ff26c6a6f4b6ba1611468c5069cf9989e943e6afc7ebacf081e169`。

## 完整原件与唯一实际作业

原作业是 Mac `1a2d172a9c6-5600-cda`，稳定 key 为 `hepta-hia-final-bindings-b38-refresh001-ed6d`。已读取原外部 status、stdout、stderr；权威终态是 `succeeded / exit 0`，无超时、无自动重试、无截断。13,972 B stdout 与实际 RESULT 逐字段相同，stderr 为 0 B。此审阅没有重新派发该作业。

完整归档为 `/tmp/Hepta_HIA_Final_Bindings_Actual_001/ALL_ORIGINALS.json.gz`：2,952,839 B，SHA256 `af0141c200a61be7e2a29dcd7a8efbf9adde710356b6cd71a4cebf1d4c15f5c0`。解压原 JSON 为 14,287,341 B，SHA256 `6a0704fdd5c4bfd638b3f8bc77efc3c41062d7f8f8f59916235633ddf0aff0a7`。独立重算了全部 241 件成员的字节数、SHA256 和 Git blob 身份，成员原字节合计 12,901,813 B；路径无重复、无绝对路径或父目录逃逸。归档内的完整请求、82 份初始前像、3 份原生成阶段报告、原方法日志、原差分和最终输入回读均已核验。

原阶段保留为：`before-check` exit 1，`write` exit 0，`after-check` exit 0。第一次 exit 1 与 62 个陈旧绑定、321 个身份字段差异一致，是本次维护所修正的实际前态；没有改写成首次通过。最终 check 的 changed paths 和 changed fields 均为空。后续 diff check 及所有留存读取阶段 exit 0，各直接子进程已回收。

## 后像、当前输入与历史边界

实际变更恰为 **54 份 current 合同 + 8 份历史逆补丁 = 62 文件**。54 份合同都有实际身份字段变化，没有只因重新序列化而列入的合同。变更字段严格是已有 current 清单中的 **97 个 bytes、127 个 sha256、97 个 git_blob，共 321 个**；逐项和原 write/before 报告的旧值、新值、清单、行号、路径完全相同。

独立比较了全部 74 份 current 合同前后 JSON 的键集合、条目顺序、行数、非身份字段和非 current 顶层字段，并使用保留 JSON 类型的比较，避免把布尔值与整数相等混为保留。全部保持；其中 20 份 current 合同连原字节也未改变。被重写的 JSON 不能笼统称为整文件字节不变，保留结论分别是非 current 值及结构不变、冻结原始材料身份不变。

全部 74 份合同的 **5,953 个来源条目、17,195 个身份字段、2,353 个去重输入路径** 与固定 b38 清单、最终 32 件输入以及依赖后像吻合。实际 4,661 件输入 manifest 与原完整清单相比，只应用已批准的 32 件 overlay，未加入额外来源。32 件中 `codex-rs/hepta-agentd/src/objective_runtime.rs` 原本就与 b38 相同，因此实际工作树总变更为 **31 个输入文件 + 62 个生成文件 = 93 路径**；没有越出集合。

独立从后像的 current 描述符和 projection files 重建了 82 节点依赖图，逐条等于原审阅图和实际生成报告；全部依赖先于消费者，没有循环或把陈旧派生文件当作外部叶子。固定模块数仍为 **189**。最新主干的其他模块数、源码或运行结果未用于这次验收。

## 8 份逆补丁的独立重放

除读取原 write/after 的 8 份通过报告外，本审阅另从 Git 读取 13 个精确 current 叶子原字节，与 2 个实际派生合同共同构成投影输入。没有导入或调用原生成器、原 projection 函数或项目测试。

独立实现采用从前向后拼接未改片段和原片段的方式，校验每段 current line、范围及顺序，再恢复输出；8 份逆补丁的 **75 个投影文件出现项** 全部恢复到各自固定 originals manifest 的字节数、SHA256 和 Git blob。75 是跨模块的出现次数，不是 75 个不同 current 文件。8 份 manifest 合计 **352 个冻结文件出现项** 的身份与固定 b38 来源清单一致；8 个 projection 的 schema、reference-manifest hash、文件集合及 original hash 前后不变。

这证明所保存的逆映射仍通向相同历史字节，不证明新 Cargo 依赖图与历史依赖图运行等价，也不授予当前原生实现旧测试成绩。原 4 合同检查仍是 `write=False`：四名合同完整，changed/written 为空，`qualification_executed=false`。冻结 Python 原件、历史 commit/tree、原算法和 ABI 门的声明没有被 current 刷新覆盖。

## 实际 45 方法与成本

已全文读取原 `metadata-tests/stderr`，逐行确认 45 个不同方法均 `ok`，0 skip、0 failure、0 error，结尾为 `Ran 45 tests in 0.661s` 与 `OK`。方法分布为：qualification contract refresh 9、current sources refresh 8、qualification source bindings 4、algorithm input provenance 24。覆盖包括缺失/陈旧/错 authority、重复路径、路径逃逸、symlink、错误 git blob、冻结原件变化、清单缩减、历史 capsule 重新绑定和 caller provenance 等原有拒绝控制。完整名称清单和 stderr 随独审记录保存；没有以 45 的汇总数替代逐行核查。

原作业记录总 wall 为 **19.398134458 s**，self CPU **0.608283 s**，children CPU **17.709031 s**；Darwin 的 maxrss 原值分别为 100,859,904 和 253,067,264 B。没有将这些数称为网络传输、准备、Library 保管或系统整体费用。生成后像原字节共 2,555,640 B，最大单件 108,533 B，均保持原 512,000 B blob 门以下。

## 本审阅操作与限制

本审阅只运行了独立的保存数据核验程序，读取 JSON、归档和 Git 原件；**0 次项目测试重跑、0 次生成器重跑、0 次 native、0 次科学或模型运行、0 次 ref 修改**。前期两次只读元数据形状探查因把 list 当 dict 而退出 1，原回执保留于 `READONLY_INSPECTION_ATTEMPT001/002.json`；它们不是项目门或生成器失败。完整核验脚本首次执行 exit 0。阶段一归档 `cd56b74062a3bf9c942d0d5c4b1cf491d3394d63` 保留了当时尚待完整日志的状态；最终检查仅把脚本归档路径绑定到实际交付位置，没有重新运行被审项目。

`MODULE.bazel.lock` 不在 2,353 个 current 输入或 8 个投影输入内。本次元数据检查不提供其生成资格，也不替代整个最终提交的普通锁、格式、Windows、Rust、Bazel 或真实 GitHub CI 门。最终提交须继续使用本次精确 32 输入和 62 后像，并按既有正常 CAS/父链规则发布；本审阅没有移动任何分支。

## 可复查文件

- `AFTERIMAGE_IDENTITY_CHECK001.json`：62 后像、54 合同全部来源字段的第一阶段独立核对。
- `INVERSE_REPLAY_CHECK001.json`：8 逆补丁、75 个文件投影的原字节恢复结果。
- `COMPLETE_ORIGINALS_CHECK001.json`：241 原件身份、82 前像、74 合同、321 条实际变化、全部原阶段及 45 方法。
- `METADATA_TESTS.stderr`、`EXTERNAL_RECEIPTS.json`、`EXTERNAL_stdout.log`、`EXTERNAL_stderr.log`：实际日志的原字节或原工具回执。
- 3 个独立 `check_*.py`：仅保存数据验证，无项目导入；13 个 current 叶子原件的精确 Git 身份随数据包保存。

审阅人：`/root/chain_audit`。结论针对上述不可变原件及限定功能范围，不构成对后续源码或更新主干的自动接受。
