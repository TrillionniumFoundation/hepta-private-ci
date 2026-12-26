# MiniLM observer 准入后继独立窄审

## 1. 结论与边界

对最终 INDEX d8fcff0f13c9cc3d82cb2dc50a81d10da6cd8114 所指向的新 run_minilm.py、四字段 numeric binding 接合、原 build/integration 保护门及派生 metadata，本限定审阅未发现新的确定正常路径阻断，不要求修改这份冻结源。

结论是源码级独立复核。没有启动 H、宿主进程、Python/Rust 编译、模型、构造器、forward、旧实验或候选测试；没有写普通 ref。只执行了审阅者自己的 UTF-8/SHA、JSON 身份关联和精确文本补丁复算。观察器实际 H/完整输出的接受、当前宿主准备、当前 compiler profile、后续真实十三项资格均不在本次实际验收范围内。

本次完整取得并首末逐字比对 55 个独立 Git 对象，共 2,435,882 B。最终包 35 payload / 2,238,883 B、21 native / 2,122,447 B 的目录和字节闭合已核。完整 TREE 的 10,505 项/110,829,486 B 是清单覆盖，不表示重新全文语义审阅全部仓库。本文不扩大旧 Rust 科学核的已审范围。

## 2. 固定目标与实际审阅范围

| 角色 | Git blob | bytes / SHA256 |
|---|---|---|
| 最终 INDEX | d8fcff0f13c9cc3d82cb2dc50a81d10da6cd8114 | 17149 / 816fc02b941d193954da105f425883b501465193bc3a7dd93b1a662050bbed75 |
| 最终 MF | 67f3b13e39a36a649d40c245d98161f3c36871d0 | 8108 / 93274992b195c0d316c989efda8ea5e86129edbeb6962a2f3e6b71e45339a485 |
| 新入口 | 7d7bbe10712b5ba25c3bd3411e8b5924fe6f17b7 | 34330 / 903876a5103acca311506f6fe64aa5883bea49a77e306d13ba2d79f2f158b7ec |
| 父入口 | 8c4cc937a963989e3c8e3aa8ff7849dfdeb9def2 | 18525 / 010fa193bb18287ec72e2f96282f160cb6504105f04f6619adc7febea6a9c02e |
| source delta | 740db344d60784a14b4c60a083bcd2ef19cdd662 | 18377 / 0655dafdf55a706bbbb7c6a9442c3de5530666328f66a9e66ab78ae2838e9e73 |
| metadata delta | 1632d0a4b209b96cbedba66479b6a39a072bfb58 | 19456 / b072f29cda4bd17a0b78aff64648e12e7ba2ad630786ff2fce37b33157db15ba |
| 新 SOURCE_FREEZE | 0a387904200c94dad5d2a240907b32898b936e4c | 3989 / 0d0ed25caa2d811efadbb6dac599b169b1f571b47845c25bfd84801777ebe5f4 |

新入口 538 行全文审阅；observer_snapshot、新旧入口的调用与 finally、原 guards、numeric/epoch/start、byte reader、compiler profile、worker command 的有关保护完整核读。观察器 parent 与 numeric 两个完整生产端全文核读；其 runtime 中输出 inventory、Owner、candidate projection、Epoch 前后与清理部分按接口范围核读。原 encoder、frontend、real checks 与 __init__ 的完整 Python 源已取得并核接口/四次 forward 语义。五个未变 Rust 科学文件本次只做 TREE/固定 blob 身份接合，不冒充重新全文语义审计。

保留原 Owner7 f63107c6786ada223029e7ea0a572b5ed796f783；没有换成 PEN 的另一个 Owner。原 Owner7 全文字节已取得且与父包一致，本轮不重审其全部进程算法。

## 3. 精确差分和 metadata 闭合

独立逐字正向应用、反向恢复均成功：

- 新入口：4 hunks，+234 / −4。
- metadata：7 个目标，23 hunks，+202 / −51。
- metadata 分别为 SOURCE_FREEZE、build AUTH、integration AUTH、PLAN、BUDGET、MAP、REQUESTS。
- 除入口和其派生 freeze 外，19 个 native 原件的 blob、长度、SHA 与父 INDEX 完全一致。
- 21 个物化目标的路径、0600 模式、blob、长度、SHA 与 INDEX/MF/freeze 接合；两个请求的 freeze 参数和 AUTH 模板 pin 与最终版本一致。

189 项独立静态身份/预算关联断言通过；此计数不含对作者测试 API 的执行。补丁结果与静态清单另存 STATIC_AUDIT.json，完整首末对象清单另存 READS.json。

模板中的 approved、materialization_complete、accepted_by_Root 仍为 false；compiler_profile、numeric_binding、accepted_build、实际 H 与完整观察器各输出 pins 仍是待填。请求中的 AUTH SHA 是显式待绑定占位。没有把作者/Root 报告过的 H0 直接灌入这些冻结模板。

## 4. Observer 生产和消费链

消费入口 run_minilm.py 128–332 的核心接合成立。

1. 先要求 Root 接受的观察器 schema、固定 root、source publication、freeze、批准 AUTH 和完整终态 H 投影。H 必须是原 job/digest，exit 0、complete、durable、terminal_confirmed 及双 EOF；普通源码不生成这些实际事实。
2. 完整读取固定 source freeze/AUTH/输出 MF，要求 11 个输出的精确集合；逐项 whole bytes/SHA 与稳定 metadata，单件 32 MiB、总量 64 MiB。读取失败在 caller-owned 前缀记录中保留，不能用部分清单当接受。
3. 父 RESULT 的来源、17 source 原件、实际 v4 install 三个 pin、before/after 相等、错误/cleanup 空值与零 forward 字段逐项核；child MF 三成员、RESULT、LOADED_EPOCH、candidate 的 pin 接合与实际生产代码一致。
4. 观察器只有一次 constructor 返回，零 encode/forward。父/子两个 loaded epoch 要求 before/after 完整，files/modules/maps/内核可执行身份稳定，reader/cleanup 无错误。
5. 原观察器 Owner 的固定 argv/cwd、空 stdin、独立持久 receipt、全 stdout/stderr 与子摘要均接合。direct return、wait、ECHILD、进程组消失、双 EOF、subreaper 恢复及 natural completion 均保留。
6. candidate catalog 必须恰等于原 child before.files 去掉观察器 source 子树后的文件集合；原 model 七文件、CPU、Python/venv/site、版本、provider origins、critical paths、allowed_roots 与 aliases 都按原规则核。files + 26 的 2048 上限不放宽。

本次核对的生产端为 parent 9b6c2c246d053dd2f7c8a648d59a92bf329d554a、numeric 1b13f30caf35bbc17760828f7c5c6237f8d46083、runtime 012d7a51ae70c7d6150b6ec320cb19d6aba19a07；其 freeze 6cfe2556d11645e88351ea42b48604c5d0f52537 和 AUTH b9423afe6f0488f78c63a7182d06436a789debf0 均已全字核同。这里核的是生产/消费 schema 一致性，未重新取得其实际 H 或 11 个实际输出作为本次独立实际验收。

### 4.1 只有四个实际字段可以改变

run_minilm.py 323–332 对 JSON candidate 作深复制，仅赋值：

| 字段 | 唯一允许的新值 |
|---|---|
| actual | true |
| runtime.actual | true |
| observation_H | AUTH.accepted_observation.H |
| observation_record_pin | AUTH.accepted_observation.result |

随后要求 whole decoded object 与 Root 的 NUMERIC_BINDING.actual.json 完全相等。其余所有字段、目录、版本、文件 catalog、模型身份、线程/CPU 与 allowed_roots 都不能借实际填槽改变。原 candidate 自身继续保留 actual=false；这是新文件的明确投影。

原 JSON decoder 拒绝重复键和非有限常量。NUMERIC_BINDING_PROJECTION.json 与上述代码、AUTH、MAP、REQUESTS 同字义接合。

### 4.2 观察器成功没有代替数值资格

integration 先 accepted_build，再 observer_snapshot，再原 numeric child。原 MiniLmEpoch 仍在第三方 import 前逐件 preflight，并在真实构造/forward 的 use-site 核 loaded modules/maps/full files 前后。只构造得到的 catalog 不保证未来 lazy load 都已包含；遇到额外未批准文件必须由原 gate 拒绝，不能自动补 catalog、重试或宣布通过。

新入口没有调用额外构造或 forward。integration 末尾完整重读观察器和 actual binding，要求完整 before==after（含各文件 pin/metadata）；发生中途/晚期错误时，不能仅凭先写出的 RESULT.passed 判断成功。

## 5. 原 build 与 integration 科学操作不变

build_stage 的原正文、PURE/REAL 名称、integration 在绑定之后的原操作保持原字。原 Cargo 编译完整 codex-hepta-infer-worker-host lib/default features，继续 --locked、--offline、--no-run、ci-test、固定 target、-j1、JSON receipt，没有 shim 或缩减依赖闭包。

| 阶段 | 原 Owner 数 | 原科学操作 |
|---|---:|---|
| build | 11 | 1 Cargo、完整 list、完整 ignored list、8 个非 ignored exact Rust |
| integration | 2 | 1 numeric child 内 4 次真实 ORT forward；1 ignored exact real Cell 测试 |
| 合计 | 13 | 8 纯 Rust + 4 forward + 1 Cell 的固定资格范围 |

十三个科学项目和十三个 Owner 数恰好都为 13，但不是十三个独立数值实验。构造器一次、四次 forward 的尝试/返回与两份真实 packet 均有原计数门；失败前缀不补造未返回调用。

原 encoder 真实 tokenizer、固定 128 token、batch 1、masked-mean/L2、384 F64 输出和完整 384-word Q24 路径保留。numeric checks 的两段文本按 legacy/observed 各一次，共 768 word 比较，再由原 Cell 接收两份完整 packet。没有随机/hash embedding、384→64 假投影或额外 warm-up。

原 Cell 用 fixture head/driver，入口显式要求 trained_head=false、semantic_decoder=false；该实验可验证真实 MiniLM packet 的传输、作用域与一次完成，不证明训练出的语义头、生产 CLI 部署、一般多输出 recursive NDU 或任务质量收益。原历史训练报告只是接口来源，未在本轮重审/执行。

accepted_build 仍要求同一新 source_freeze、原 11 closed command 与 8 exact 名单、Root 选定独立 retained lib-test，并在 integration 前后 whole bytes/SHA/metadata 核验。旧不同 freeze 的成功记录不能直接替代新 build。

## 6. Compiler profile 与 cache 的准确复用条件

原 build_profile.py 6e6b62e24ac1bb67b50f9476056031d6167c3007 未变。其 TOOL_PLAN 声明 97 个路径、5 个 manifest、7 个 fixed 输入；完整解析允许范围内的工具路径，读取每个唯一 resolved 对象的全 bytes/SHA/metadata，核 alias 首末 stamp 和 resolved target。快照本身不运行 compiler。

每个 stage 在当前执行时读取 Root 选择的 COMPILER_PROFILE.actual.json 完整 pin，再要求新 snapshot 与之整个对象相等；收尾再 snapshot，要求等于本次 before。历史 profile 的文件大小/字节预算只能作为已知参考，不能单凭旧版本名或某个 cargo SHA 继承资格。若当前元数据或实际对象改变，原门拒绝。超出 TOOL_PLAN 的整个操作系统并未被声明为 hermetic。

CACHE_PLAN 的 2268 行中，1283 行已有长度，总和 159400052；另外 985 行 bytes=null。这个已知部分和不是完整总额。原 minilm_guards.py 159–163 明确在 bytes=null 时仍要求完整 SHA，并对全部实际返回长度累计，最后严格要求 2268 行 / 343508292 B。初始独立 nlink1、不得有额外文件、固定十 pair 的后续例外均保留。作者关于“部分长度和导致必然失败”的短暂怀疑已撤回；源码不支持该失败结论。本报告不替新 copy 材料化器补这些未知长度，也不声称当前 cache 已存在。

新 source/output 的 create-only 要求仍在；若旧 qualification-v2 路径已有冲突，必须拒绝，不能为满足 observer.allowed_roots 去覆盖旧目录。

## 7. 读取预算与失败收尾

新增观察器两遍完整读取的确定上界独立复算：

- 每遍 64 MiB 输出 + 65536 MF + 2539 freeze + 12526 AUTH + 4 MiB actual binding = 71383769 B。
- 两遍 142767538 B；30 次完整文件 open。
- 正常整块读取最多 192 read 调用（包括 EOF）。任意短读仍受原全局调用帽约束，不能把正常计数当 OS 物理 I/O 保证。
- 原 nested reservation 为 4606787589 B；从原 8 GiB returned-byte 帽扣除它、两个 Owner 各 1 MiB 返回保留和上述新读取后，还剩 3838282313 B 给其它保护读取。该数不是实测余量，也不保证所有宿主实际对象必然在预算内。

原 build H1800/work1680/final1760、integration H600/work540/final580、8 GiB memory/CPU200、Writer 1 GiB、numeric 32 MiB 保留均未扩充。compiler/cache/tree/retained artifact 和原 Owner streams 的费用仍存在；动态 loader/OS 隐式读取没有被计数器冒称全量计入。

caller 的首错、已发生 command 前缀、observer 部分记录、原 source/Owner/compiler/tree/cache/selected packet/retained executable/TMPDIR 收尾均保留。byte reader 及 writer 的晚期 close/fsync 错误继续进入失败路径；RESULT/MF 最后写失败会置内存 passed=false 并尝试 FINALIZATION_FAILED。已写 RESULT 并不使外层 H 自动为 0。最终接受必须同时看原 H0/完整终态双 EOF和完整最终 MF，不以 RESULT.passed 一字段代替。

## 8. 剩余实际门与明确不在范围内的事项

本次没有确定要求改源的 defect。下一实际步骤仍由 Root 原授权调度：

1. 独立接受观察器原 H 和 11 输出，填入真实 pins；四字段之外不改 candidate。
2. 当前 create-only 物化和完整 compiler/cache/tree/source 准入必须真的通过。
3. 新 source 下完整原 build 与后续四 forward/Cell 仍须实际闭合，所有失败保留。
4. 后续 prepared-copy 工程、新 observer 实际结果、任何新的模型质量或任务收益均不由此报告预先通过。

原十三项完成、数值全字一致、实际峰值/时延、当前容量、trained 384 head 和物理成本全部保持待实际证据。本次未读取 PEN/UJI/test/训练数据，也未复跑上一轮诊断。
