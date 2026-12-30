# Exact joint-law HIA retained outer：独立完整源码审阅

## 1. 结论与准确身份

**结论：`ADMIT_SOURCE_ONLY_CONDITIONAL_ON_EXACT_CURRENT_AUTHORITY_AND_ORIGINALS`。本次全文范围内没有发现必须修改冻结源码的确定阻断。** 这是源码条件准入，不是 retained producer、独立 saved reader、安装或当前运行权限的实际通过。本报告没有填写根审批字段，没有运行候选、HIA、项目 helper、模型、原数学检查器或 reader，也没有修改任何 Git ref。

审阅的作者冻结源是 `ndu_theory/exact_joint_law_hia_retained_outer_v1`，不是旧 minimum composition 的自动执行资格：

| 对象 | 字节 | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 11100 | `956b2a4a3452aca6dbc2a812f247709742fd680fd988160b2537058394e93dd9` |
| 完整 SOURCE_ORIGINALS.zip | 289610 | `eda246853be293209ccf2713c94928f3b0dc5cf9b220aaf8fdcc0828493e7425` |
| 源外 INSTALL_SOURCE.py | 5185 | `4d49e4ab55d46fe99120f529a59a6f40ad09b4f5b3582623fad76e849c8c61fd` |

61 个 payload、62 个 ZIP 成员、24 份源码 AST，以及外部 installer 的 AST 全部一致。23 个父原件逐字核同；四份 `minimum_source` 仍是父 MF `5ba56035ce91d71b7afc32e327e77dea1e6db73108cd6c520dad3594a2df00de` 所列原文。九个新增活跃模块合计 75697 字节；它们与完整 5185 字节 installer 均已全文审读。

真正剩余的执行前提是：根给出实际 provider/解释器/state/artifact 路径与权限、四 role 的完整已完成资格链和原件、340 的实际 fixture 来源，并按完整输入摘要签入明确审批。现有三份 normal 都仍是模板；未知路径、340 输入、实际 producer/reader 仍为 `null`，审批仍为 `false`。这些空项不能由本报告替填。

## 2. 阅读覆盖和实际做过的核验

`READSET.json` 保全了 79 份全文原件的原路径、独立副本、完整长度、SHA256 和读取时 stat token；报告封口前逐件复核原路径与副本全字相同且 token 未变。来源范围包括完整 source 和本次 delivery 的源、normal、模板、说明与身份文件；不将作者的 immutable 回执当作本次独立验证。

全文语义阅读覆盖：`RUN_RETAINED.py`、`READ_SAVED.py`、`jr_admission.py`、`jr_contract.py`、`jr_execute.py`、`jr_io.py`、`jr_normal.py`、`jr_runtime.py`、`jr_saved.py`；继承的 `minimum_source/{__init__,abi,composition,saved_consumer}.py`；父 `controls/MAKE_REQUEST.py`；源外 installer；三份请求的完整控制结构和所有 stdin；输入、来源、根 review 模板及两份主说明。安装请求中的整段 base64 未当作可读代码省略验证：独立解码后逐字等于整个冻结源 ZIP，内嵌 installer 又逐字等于独立 5185 字节文件。

官方大源只对与本次调用有关的具体函数做语义审读，不声称整份 259408 字节 service 或整个 HIA 后端已全文审计。完整文件均已保全和 hash；精确已读函数、行范围及仅作身份核验的其余文件见 `READING_SCOPE.json`。重点包括 service 构造/关闭、普通 acquire/invoke/release、native slot ledger 对应方法、scope 进入退出、完整 installation hash、native runner 的异常杀组/等待，以及 proof/evaluation/adoption 回执的实际构造。

本次运行的唯一自写核验是 `VERIFY_METADATA.py`：只使用标准库读取字节、JSON、ZIP、AST 和 stat，**475 项**关系通过。它没有导入审阅模块。结果完整保存在 `METADATA_RESULT.json`，包含每项而非仅通过总数。它还对现成 225 原 ZIP 做全文件 SHA，并完整读回指定 case 所在 member 的 CRC/长度/SHA/EOF，按原 offset 切出完全相同的 case 45 原行；没有重新运行 225 functional checker。

## 3. 四核资格链与当前运行权限

`jr_admission.qualification` 对四个 role 只接受冻结六 profile 与 installation。输入中的 source artifacts 必须是原四 Core、四 workload、objective 和 cost 的十个精确 SHA；candidate 的 JSON 内容必须等于原 Core，规范化 candidate 的 SHA 则由真实 ref 与完整 raw body 绑定。不能把 authored Core 的尾部换行 SHA 当作 canonical candidate SHA。现成 grid56 的真实 candidate/build/request 三原件也已完整核对这个区别。

每核都完整连接 context、candidate、Core proof、emit/build、native proof、evaluate、adopt 七步的原请求和响应，且七 key 互异。context 固定 1 candidate、0 model tokens、7200000 ms total、30000 ms native 与 `536870912` 字符串内存门。build 必须是 canonical lowering、shared ELF、无 machine plan、无 foreign buffer exports，签名必须是该 role 的精确 scalar ABI；object 和 ELF 都保留完整 raw body 与 SHA。

Core `core_admission` 与 native `encoding_check`、`lowering_refinement` 必须全部为 `proved`。原 assumptions/evidence 全文被保留，evidence 的 `proof_binding` 接回原 check 的完整作用域；context/candidate/installation/profile/subject 也逐项比较。本 reader 不重新运行求解器，不重新证明信任的 checker，也不把 scoped `proved` 扩大为整个后端安全。根 `complete_four_role_qualification_reviewed` 仍是完整原 proof 和假设审阅的明确前提；它不能被一次有限 sample 成功代替。

evaluate 是同一 artifact 的 self-comparison，要求 `unchanged`、完整 workload、确认终止。四 workload 是 17/6/8/6 共 37 个资格 case；每个 case 的原顺序、function、ordered arguments 和两 VM/两 native 的 status/values 均核。这个层次没有速度提升主张。adopt 接回原 previous/current、active artifact、retained baseline、future-only 和 in-flight 保留；版本采用原十进制 u64 字符串，未虚构不存在的 `adopted` 布尔。

`jr_runtime` 不从旧实验猜路径。根必须显式给 actual `hepta_root`、state root、helper manifest、artifact roots 和 Python argv 路径。task/state/installation 两两独立；helper manifest 不得放在本次可变 task/state 内。新进程没有既存 `hepta` selection；显式进入官方 `native_helpers_scope` 后创建官方 `HIAAgentService`，拒绝其它 producer/execution route，并核当前完整 installation hash 和六 profile。五份直接涉及的官方 Python 原字也在进入前全字核，结束前再核；installation hash 另外涵盖该官方实现规定的全部 Python、资产和后端身份。

本报告没有观测部署机器的当前 paths、slot 或 context 剩余预算。旧采用成功不证明当前 slot/generation、context 时效或权限仍可用；实际 acquire/invoke 的原门会再次决定能否执行。不能为了让模板可跑而更换 source、helper、profile 或放宽这些门。

## 4. 85 个 public 操作与所有权生命周期

成功路径是 4 次 acquire、77 次目标 scalar invoke、4 次 release，共 **85 次明确 public lease 操作**。77 目标调用细分为 6 decode、2 mask、51 compare、18 rank；不把 service 内部 native helper、source hashing、资格链原执行、OS 或 Python 工作隐藏成零。

`Owned.acquire` 的顺序正确：request intent 先耐久保存；真实 `service.acquire_slot` 返回后，立即把原返回加入 `self.owned`，然后才编码、写 return、检查 shape/ID/generation/artifact。官方 reference 和 native ledger 两条 acquire 实现均生成字符串 lease ID，原四字段返回与外层检查一致。后验或保存失败因此不会丢掉已经取得的 owner。

invoke 仅允许当前四 role 的同名 export，并使用该 role 的当前 owned lease；第 78 次之前就拒绝。真实返回进入内存 trace 后才做写入与后验门。每次 return 的 artifact、generation、returned/termination 和 scalar 类型都要与原 lease/ABI 一致。没有将报告里的期望值直接用作 native 结果。

关闭逆序释放所有真正返回的 owner。release request 写失败会被单独记录，但不会压掉接下来的一次实际 release 尝试；释放返回又要求 `released=True`、`artifact_retained=True` 和原 generation。重复 ID 不自动重放，某次未知返回不猜成取得成功或释放成功。真正 acquire 未返回时没有可编造的 lease；这类未知保留失败，需根观察原任务，而非换 key 重提。

官方 `run_native_batch` 具备原 child CPU/AS、process group 和 Linux parent-death 防护；其工作 alarm 异常支路会 kill group、等待并重抛。此处仍不能承诺 hard-close 时所有 owner 均已释放：外层明确只承诺已 fsync 的前缀，失败和未知不冒充完整归档成功。

## 5. 225/340 来源、零 sentinel 和 trace 映射

225 固定使用历史完整 actual ZIP `3719032 / ff6def3ad32a9cd1bd5ec62a4e93a95e6440d4be6440476d1978a6c9f026b46a` 中 `functional/EXACT_CASES.jsonl` 的 case 45；原 member 为 `3564225 / 11a8aea659679a8cbf87f02417a78020d274d63422e4fd8de902a8dea229c478`。偏移 82749、长度 1838 的原行 SHA 为 `6b1c80fad0b19a027cecfd0afaee5622c9d42c0d6baff43e969feec0bfa5c251`，与本包完整副本相同。boundary index 2 是原第一 threshold 的相等点。旧 Python functional/saved PASS 只证明这个历史输入来源，未被当作新 native retained PASS。

340 只固定 reference MF `39dc0208ec7db964b9ae900bc1b5dd6ed64642dcb06af51006abce7e8a20f467` 及原两份数学源。实际 case、原档/member/行、完整 functional/saved 的根准入仍待填写。`FIXTURE_ORIGIN_REVIEW` 是新的根来源映射，不伪装为旧 producer receipt。即使根提供 `passed`，也需完整 pin、法定 schema、law bits、raw case 和来源门同时成立。

6 次 decode 真正接入两份 fixture 的 2+4 个原 F64LE word。每次 actual 结果必须正且逐字等于原 grid；非法 decoder 的零 sentinel 在任何 classification 前拒绝。输入 word、grid decimal、权重、CDF threshold、所选 R 和 atom 都是原始整数/字符串关系；没有新增随机数，也没有证明输入 R 的概率分布。

225 的 classification 是 `1 mask + 3×2 compare + 3 rank = 10`；340 是 `1 mask + 15×3 compare + 15 rank = 61`。全局 calls 保持 sequence 0..76 不变，225 取 6..15，340 取 16..76；派生 consumer view 只把本段 sequence 改成 0 起点，其它字段连 operation、lease结果、arguments 都保留。`jr_saved` 逐条全字段比较派生 view 和原 global row，核两段完整、无重叠、无遗漏，最后 cursor 必须 77。

继承 `verify_cdf` 独立用保存整数重建两类权重/threshold，并逐 scalar spec、operand 链和 mask/rank 关系核验。它执行时是 saved-only 算术，不是 native 概率构造，更不是一个合成的 native sampler。whole native law、随机性资格、模型/encoder 训练、whole backend refinement 与 production adoption 的 claims 继续为 false。

## 6. 独立 saved consumer 的实际边界

reader 不导入 `jr_runtime`、官方 service、VM 或 Core 执行入口。它与 producer 共享原件准入函数 `jr_admission`，并复用父 saved integer consumer；因此“独立”指独立的一次保存档消费与关系验证，不是重新写了一套 HIA proof checker。

输入 producer ZIP 先核完整外部 pin，再逐成员 CRC、EOF、长度和 SHA；report、receipt、OUTPUT_MANIFEST 与实际全成员表必须相同。成功 namespace 精确要求全部 source/evidence、source/runtime before-after、77 call 原件、85 对 public request/return、两个分类、trace map、ownership、result/error/state。任何额外或缺失成员均不满足 success。

正常退出不是仅信 `STATE=True`：必须连接完整原 normal（包括 raw stdin）、exit 0、stdout/stderr complete、durable；stdout 原 hex 解码必须逐字等于外部原 receipt，stderr 必须完整为空。source-before/after 的所有文件 pins、9 字段 token 和目录 token 相同；runtime 精确源/helper/installation 也要关闭相同。生成 JSON 的 tuple/list 差异在此没有被当成直接 Python 容器相等门，关键结构比较使用 canonical JSON bytes。

根还必须在 `actual_original_paths_and_pins_reviewed` 中绑定真实任务的 status/log/normal 来源。当前 consumer 不另行查询 job，不证明任意提供的多份 transport envelope 在服务端属于同一历史 job；它在根填定的原件上验证明确字段、完整 stdout 和 normal。这是外部 actual 来源准入边界，不能写成自主验证了 H 调度历史。

reader 自己输出新的完整归档、原 producer report/receipt 和全 producer member pins；它不把几十 MiB 的 producer ZIP 再嵌套复制到新 ZIP 中。原 producer 完整 ZIP 仍须按其 pin 保留。这个保存策略没有将旧原档当作本地已下载或重新执行。

## 7. 资源、关闭与 create-only 安装

| 层次 | 明确限制 |
|---|---|
| source installer | 单 CPU、nice≥15；CPU 30/45 s；AS256 MiB；FSIZE32 MiB；60 s hard alarm；normal60 s/512 MiB |
| producer / saved reader | 单 CPU、nice≥15；CPU240/270 s；AS512 MiB；FSIZE128 MiB；NOFILE64；CORE0 |
| 工作与关闭 | 工作240 s；进入 finally 后最多60 s，且不晚于 start+300 s；close alarm 直接 `os._exit(124)`；normal360 s/1 GiB |
| 输入与归档 | stdin≤1 MiB；单原件≤16 MiB；materials≤256且总≤64 MiB；源码≤128项/16 MiB；ZIP≤100 MiB、展开≤96 MiB、≤1024成员、单成员≤16 MiB |

上述是拒绝/终止上限，不是容量或性能充分性证明。全 proof 原件若超帽，应失败并保留；不能删 evidence、缩小报告或增加预算后仍称本源 actual。240 秒 work 抛异常进入关闭，close 则为不会被普通 `except` 吞掉的退出。CPU 限额或平台硬截止可能先结束进程，因而文稿正确保留“前缀而非保证完整归档”的边界。

installer 不导入项目，只解整个冻结 ZIP、核全 MF、解析 AST，再在新 basename 下创建 source_package。目的必须不存在；每个文件 `xb`、fsync、显式 0444、目录同步、完整读回，最终所有 files 再读。目录父链与最终 root.parent 都有同步。嵌入的原 ZIP 字节、两层 source SHA 和完整 62 成员都已独立核过；没有从现场其它祖先目录静默复制。

installer 失败会留下创建过的前缀并向 stderr 报错，未声称失败也有完整 source install receipt。producer/reader 的 archive 会枚举实际存在的 output 文件，而不只枚举成功 put 的账本；这样保存后验失败的已建文件也能进入失败档。若保存/关闭本身触硬限，仍保持 FAIL/UNKNOWN，不改称成功。

## 8. 三份 normal 与未决字段

安装 key 为 `ndu-exact-joint-law-hia-retained-29c21622-v1-install-source-once`；producer 为同前缀 `-producer-once`；saved 为 `-saved-once`。没有复用旧 minimum 资格 key 来伪装新的实际 retained run。

三份 normal 均使用真正 `stdin` 字段。installer 的 `-c` 参数是完整 5185 字节原脚本；producer/saved 的 `-I -B -u` 入口都在自身脚本中显式把 source 目录加入 sys.path，故 isolated 模式没有遗漏本地 import path。root_task_root、cwd、host、Python 等必须在根填定后与 `jr_normal.expected` 完整匹配，不能保留模板 `<ROOT_TASK_ROOT>` 或 null 派发。

两份 ROOT_REVIEW 的 binding 是完整 control 去掉 root_review 后的 canonical SHA，避免自指；source SHA 必须本 MF，actual 必须 null。根应保留完整工具 envelope，并按显式 selector 获取嵌入原 JSON；不能经 JavaScript Number 重新序列化大 u64。当前 saved 模板为 stdout_hex/stderr_hex 预留的路径也必须来自真实完整原件。

## 9. 已识别的适用范围与未执行项

没有确定 must-fix；没有把作者静态结论当作 actual。所有拒绝对照仍是 18 项未执行计划，不声称其中任何突变已实际被拒绝。本次也没有启动一个“试跑”来绕过根 source/current 权限门。

下列事项仍独立于本报告：当前四 role complete qualification 与有效 slot/context、340 原始结果来源、正式 runtime 路径/owner 许可、实际一次 producer、一次 saved reader 和它们的完整档根读回。实际读回应保留全部成功与失败；现有 source、minimum 父源、旧225 PASS、其它 HIA UNKNOWN 均不被重分类。

本包只覆盖两个固定保存 boundary 上的 77 scalar retained 观察。它没有给所有概率词/所有 R 的一次运行统计证明，没有新 entropy、概率建构 native 图、全模态物理训练、HIA 性能收益或部署普遍安全结论。

## 10. 交付

正文为本文件；`READING_SCOPE.json` 区分全文与函数级阅读；`READSET.json` 保留完整原件身份；`VERIFY_METADATA.py` 与 `METADATA_RESULT.json` 保全本次实际标准库元数据核验。同行 SOURCE_MANIFEST/ZIP 和 delivery HANDOFF/immutable 映射单独封装，不触碰作者 `956b2a4a` 原源，不创建 tree、commit 或 ref。
