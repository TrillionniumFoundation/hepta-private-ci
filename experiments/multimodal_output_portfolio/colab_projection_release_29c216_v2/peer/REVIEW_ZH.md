# Colab 投影 release V2：最终独立差分审阅

## 判定

**ADMIT_CONDITIONAL_SOURCE_ONLY**。绑定 SOURCE_MANIFEST `55e0f7058d0b6b702b27cd59a1464f174bd4ddcc77fc6fccdee17d2bd2dde38e`。CP-B01/B02/B03 已由具体源码修复，未见新确定阻断。root 可据此决定固定14组零模型协议资格、create-only 源物化和真实原 map 的独立准入；这不是已部署、账户可用、F/R 成功或模型训练资格。

本轮只执行我方标准库 metadata/AST 检查：**882 项 PASS，133 payload、134 原 ZIP 成员、83 Python AST/compile-only、29 嵌入 science ZIP 成员**。候选导入/函数、14组 fixture、下载、模型/AD/provider/H/ref 操作均为0。完整命令返回和逐项结果分别保留在 METADATA_CHECK_PROCESS.original.json、METADATA_RESULT.json。V1 HOLD 保持原字，不追认其成功。

## 原件及覆盖

| 原件 | bytes | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 17405 | 55e0f7058d0b6b702b27cd59a1464f174bd4ddcc77fc6fccdee17d2bd2dde38e |
| _delivery/HANDOFF.json | 3327 | 8c585adb31260ec7a7fd9de6ebbfdbd0e0a56fbd4a92da265910d9b47252d16a |
| _delivery/SOURCE_ORIGINALS.zip | 1000595 | c54591928c23d15ae83fe91f5b937ecc3c59491fd96810ab449e952b20b3e6f6 |
| science/SOURCE_MANIFEST.json | 3593 | 4e4fbdee7cadd7f6c6453350e38a5eab2d62c8af9efb797a8c8db0f87331d7a3 |
| SCIENCE_ENTRY.py | 126426 | 3b7bd918b6c4268be11fbddbf6ca1f2d2785d700e0e9797afde2a915cb6b910f |
| metadata/RELEASE_MANIFEST.json | 3217 | 01abfa07f8ba698e98a0330175533f51a681999f6e3c6c22cb624a60c3508bec |

全部文件及 ZIP 命名空间、类型、重复名、CRC、全字、EOF、SOURCE_PACKET base64 均独立核同；不是只核外层SHA。science MF/ZIP/template/ENTRY、嵌入 preparer/recipe/contract、protocol/phase/adapter/runner/release manifest 的生成关系逐层核同。

相对 V1：**23既有 payload 改动、98原字相同、12新增、0删除**。完整身份差分与重新生成的 code patch一致。V1全部121原件仍原字；V1同行 HANDOFF/REVIEW/ZIP 三件确实进入新 provenance。新23项差分全文已读；未改变部分沿 V1完整源审范围，具体文件身份在 READ_SCOPE.json，不把旧21身份检查扩为重新全文审阅全部历史授权模块。

## CP-B01：已关闭

ep_replay_readback.py 的唯一运行 AST 变化是把两份完整 origin JSON metadata 比较改为：

```python
canonical(admission['origin_readback']) == canonical(tape['origin_readback'])
```

两份 typed 原件仍完整保留。将此一个比较还原后，**整份 reader AST 等于 V1**。张量dtype/shape/布局/原字、W/hidden/mask/pool/norm/unit/seed/gradient、实际 request/return 和旧 archive 关系全部不变。

origin 是完整 JSON metadata；直接 Store 保留 list，Calls.keep 原投影产生 tuple，canonical JSON明确允许这一表示差异，仍比较所有字段、顺序、值、SHA和ACK。bool/int表示不同，非有限数拒绝。没有将全部typed图转JSON，没有删字段或拿摘要代原件。本轮未跑 R；这是源级 ABI 闭合，不是实际9次R调用成功。

## CP-B02：已关闭

science 根新增原 NDU_BOUNDARY_SOURCE_PINS.json，**501 B / b39f61f2a00a32f89071be1a7448901ef6a79cb1e6e8ea786efe91e83655f353**，等于旧 provenance与旧encoderMF；它实际进入新 science MF、29-member嵌ZIP及ENTRY。sealer.keep_docs也保留该文件。

modal_execution/natural400_input/natural400_media 的原完整文件pin不改。边界函数本身原字不改；caller仍须先准入并加载同字NDU、packet与同点cotangent。补文件解除FileNotFound，不替代真实NDU来源，也不把F/R入口变成完整训练器。

## CP-B03：已关闭到声明的测量边界

新 projection runner 在 artifacts.json 写入/fsync/whole hash **之后**采样 parent_elapsed，立即核 \(0\le elapsed\le2340\)，final status 保存同一采样值。projection-only成功消费者要求 type为int/float（排bool）及同一范围；NaN/Infinity/负数/超限均不能通过。

独立AST核：sample紧随manifest hash、gate紧随sample；删除新增采样/gate并还原final值后，完整projection函数回到V1。再归一四处明确hash literal，整份remote_runner AST回到V1。旧owned runner原AST不变；adapter仅新增这一projection-specific gate。

最终status I/O、网络和shared-kernel物理延迟仍不受该采样门硬保证，文稿已明示。原科学子进程absolute deadline保留。修复保证已观测超限不标成功，没有新增未实现的cgroup/共享kernel强杀能力。

## 不变项与来源

其余17个science/dependency Python、13份encoder依赖、数学THEORY/WORK_COUNTS、真实四模态processor路径及VJP公式原字不变。qualify_release、materializer、环境preparer、entry template全字不变。原39包/15资产/10份Transformers源与第11源规则、56下载对象/1882954537 B预算不变。

prep/science/parent仍900/1380/2340秒；scienceCPU1260/1320、AS16GiB、1CPU、96MiB科学档/128MiB总artifact及输入/输出caps不变。资源profile名称不变是因为尚未部署且科学定义未变；新release/control label明确为 owned-projection-29c21622-v2、owned-projection-control-29c21622-v2，旧目录不覆盖。prepare_task/map proposer仅相应label变化；旧map完整34477B/SHA门及registry/allowlist保留。

协议本体仅固定SCIENCE_ENTRY SHA变化；phase observation只更新准确protocol SHA；runner adapter/sink/protocol常量绑定真实新字节。旧21 release文件、manage create/bind、resource_profiles、old owned runner/UNKNOWN历史均保留。所有新builder改动全文已读，未执行builder；其冻结生成结果已独立全量核同。

V1报告的F/R定义继续适用：F四次真实foundation forward；R从同一次新F的完整数字W/H/mask建立新图，4次projection+4次pool+1共享W VJP；R不恢复旧autograd handle。只对已有末端W求导，没有optimizer、tower反向、post-update weights输入或自然质量结论。F64→F32实际种子cast与归一化链不等于IEEE程序的实数导数证明。

## 可进入的下一层与限制

固定14组纯协议源矩阵不变，8个预设拒绝、返回先保全、40秒wall/CPU20,25/AS512MiB/8MiB档原门不变。它不创建runtime、不加载模型、不执行F/R，也不证明typed R或parent I/O延时。因此未来14组成功只准入这一协议范围。

materializer只写两个新目录27+27文件；map proposer只产生独立proposal。实际原map、账户权限、FREE CPU/runtime/kernel归属、环境完整字节/资源及实际normal仍必须由root取得。新profile不清除旧SessionBusy/UNKNOWN门，不得把UNKNOWN改记未启动或自动换key重试。

F必须消费真实四份原observed payload。R必须消费这次新F的完整archive、typed tape及同一W/embedding点的实际NDU cotangent。真实NDU图/完整normal/两流/whole archives/typed独立读回是后续caller义务，不能只看provider succeeded。源码准入不会补造这些实际证据。

新增DESKTOP_FEASIBILITY仅是分析：现Colab ENTRY不能用伪变量/receipt直接当desktop入口；独立host/environment/normal合同需另版审阅。文中根报告的desktop资源normal本轮未重读，不计本同行实际环境验收，也没有新增desktop执行器。

## 保全

V1 HOLD原件和本次V2独立结论分别保留。新的三项修复关闭只指上述固定源，不回改历史。完整882 metadata检查、所有文件pin与真正退出记录随本peer保存；候选函数、模型、provider、H、ref操作均为0。本次可交root进入下一层原门验证，不宣称新科学或性能/质量成功。


