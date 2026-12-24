# Pure-interior 端点新 epoch 门：独立源码审阅

## 结论

本包三个运行核及所核父子调用接口未见新的确定本体缺陷；发现一项必须由最终装配闭合的旧机械映射冲突 F1。仅替换本包三源及新 RUNTIME、同时逐字继承旧机械表，会在 metadata 的 upstream 门拒绝。当前包本就声明 source-only／最终装配未就绪，本报告不把它或未来装配记成可执行通过。

F1 已即时同步作者和 Root。作者确认最终方案将保留24历史 origin／旧两来源检查、22项当前逐字复用，恰两项单独接新 epoch；新 upstream 另列审阅，旧115复用范围62→61。这是作者已报告的待冻结计划，非本审已取得或验证的修复源码。

## 范围和精确身份

完整读取 /home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/endpoint_epoch_review_v1 的11件60,622 B；另读旧三个父核、gate／legacy_gate／contract／bootstrap，旧 run_once／prelaunch／collect_once／upstream、旧 freeze／机械表及 D3/C4/C3 对应生产源码身份，共29件184,922 B。所有首末全文、SHA、文件版本相同，逐件列于 READ_IDENTITIES.json。没有读取未来 D3/C4 实际结果、当前运行库 payload、训练数组或任何活动输出。

SOURCE_MANIFEST.json：1,239 B，SHA256 2734d73cbf7d84bdc36284f38d3fdb3bcc315b9f8479b53b2b78e12db8f1d08a。三个 patch 从固定父全文逐字重构，总4 hunks、+233/−194：

| 新核 | bytes | SHA256 | 差分 |
|---|---:|---|---|
| recovered_runtime.py | 11678 | 93abf140d802ba69e19d37690175f7b171811b0acb3b37582ec8f97004bf4ef6 | 1 hunk，+178/−129 |
| runtime_extra.py | 2989 | 6d8e3f0a258973410982161796dd95cc266934e473061ef33d77ebde9f2d604c | 1 hunk，+50/−60 |
| prepare_identity.py | 6548 | 8980d7332dcd23430c322c9a217c4ef61ca544b1609d1eb13eadf3ec9adb1225 | 2 hunks，+5/−5 |

旧 freeze 21,551 B／f9baab2837d3ae193e2c28f5116bc35c54bf7f056c1f2d736114a4843c6776ed 中所读旧消费者的 bytes／SHA 全相同。D3 source MF987 B／4463d4d1…、C4 MF1532 B／1c2af379…、C3 MF1213 B／52d065a9…也与刚完成的独审源相同。本次只有源读取、人工检查与 JavaScript 文本重建；0 import／AST／parser／数值／H／安装／模型／AD／LP／Git 写入。

## F1：不能逐字继承旧机械表

旧 MECHANICAL_REFERENCES.json 的完整身份为5,829 B／fc956e8af02d4d6d7a8f355d62d1336ad904b5b93ac6ff475241ec68f9c9b3aa。它固定下列两个本地目标：

| 旧机械目标 | 原固定身份 | 新方案 |
|---|---|---|
| execution/RUNTIME.json | 7555 B／af63a277d4a8650bd5cf16424602a457dcde21d3c2797ecb021d4224814ac343 | D3 RUNTIME_EPOCH 原文、新 schema |
| execution/runtime_extra.py | 3633 B／7c233862337678bf0aa2d456da3ade3d40718e5e8e710a6fab1d90d56154f01c | 本包2989 B／6d8e3f0a… |

旧 upstream.py 的循环要求原 parent pin、原 origin 当前 identity、本地 root/name identity 三者相同。新 prepare_identity 在通过 runtime_check 后即调用 gate.upstream。因此未经显式适配，至少 runtime_extra.py 的已知 bytes 不等就足以确定拒绝；RUNTIME 原 profile 也不能称作旧字节副本。这是源码推导的装配阻断，不是发生过的新 H 失败。

修复须保留原24来源身份能力、当前22未改源核验和两项新 epoch 的严格新绑定，并准确更新来源／资格复用范围。不能删去 upstream、放宽 hash 比较、把新源填进旧 pin，或把尚未审阅的 adapter 视为已通过。最终装配的完整库存、请求和同 freeze 十项资格仍待审。

## 实际 epoch 证据门

epoch_facts 从当前冻结树的 EPOCH_BINDINGS 读取实际标志、固定 epoch_v3 路径、D3/C4/C3源 MF；actual=false 和空 H／pin 模板不能放行。D3 H 要求8键、整数 exit0、完整持久终态／双 EOF，五原件恰为 RESULT、MANIFEST、RUNTIME_EPOCH、RUNTIME_EXTRA、LOADED_MODULES，逐件 SHA／bytes 与 MF 精确接合。

D3 RESULT 必须 passed、无首错／cleanup、正确source、models/AD/LP为整数0、9有限例、scientific_endpoint_completed=false。C4 verification_H 核H0，C3 prior_install_H 核H1，C2 creation_H 核H0，源 MF 分开。两份 profile 与 RESULT 内完整对象及三个输出pin相同；54 API attempted/returned 精确字典和9个 passed 标志同时要求。真实固定 D3 source 自身负责更细的 C3 job/pip0/原错误绑定，本门未把旧失败重新分类。

LOADED_MODULES 是完整来源原件的一部分，依实际 D3 pin保存读取；本门不声称重新执行 D3 import 或54 API。D3 producer 源与本门消费字段逐项相容，本轮未伪造实际结果。

## 当前运行库身份范围

runtime_check 要求调用者 RUNTIME 与实际 D3 RUNTIME_EPOCH 完整相同、新 schema／新解释器／prefix／版本／14成员正确，并禁止声称重造旧hardlink或继承旧libc10恢复收据。14项每次完整SHA，前后 fd／path 的自然metadata及显式软链链一致。

整 VENV 当前检查明确为 files／links／entries／bytes 的 metadata 与 D3 全库SHA epoch相等；不冒称每次门都重新读取全安装库。唯一 lib64→lib 为显式例外，其余普通文件单硬链接；目录数／字节和错误传播有界。14项以外的全库内容证据仍依 D3 完整SHA与当前稳定metadata这一明示范围。

runtime_extra 每次全SHA核原703项：692系统文件及固定新 SITE 下11个 RNG 成员。stdlib .py/.so 集合、无未声明 python314.zip、无目录软链、RNG精确名单及每行 key/path 保持；row 自然身份包含 uid/gid、inode、mode、nlink和纳秒整数，均由 Python JSON 整数读取。

metadata 保存原 D3 extra 对象，不再强塞旧 extra schema。extra.check 返回的 startup_sys_path 是固定原三项，实际 sys.path 则按 science_loaded 分支另查；调用前后的观测不含时钟或随机数，计数只依相同固定文件字节，保持原 before==after 可比较性。

## 父子调用和未变科学边界

所读 gate.py 直接导入 recovered_runtime.runtime_check，没有调用 legacy_gate.runtime_check 或猴子补丁旧 RUNTIME_NLINK。metadata、prelaunch、collector 和 child run_once 均经新 gate；run_once 的 SITE 取 runtime_extra.SITE，再核实际 NumPy/Torch入口、原RNG模块路径、版本、线程与舍入模式。新 profile 无需假扮旧 packages 结构满足这些调用。

父 collect_once 的真实 wait／ECHILD、同源前后、保存数组／角色复核、first-error 和最终精确输出集合仍原字节。旧机械表 F1 之外，所读这些接口未发现新的 schema 必拒绝。尚未冻结的工作计划／新 upstream／请求／装配不能据此自动通过；完整科学模块本轮未扩展重审。

本包没有改变 pure-interior 真实96字、精确 p/4、三种子、512 ID、24槽、首个五门通过即停、未启动／未决状态或缓存 origin 规则；也没有用运行库资格替代实际 pixel/MAC/CE 改进证明。已审 word/admission 与未来最终树仍须各按真实来源接入。

## 资源和失败传播

每个 Reader：1024 opens、8192 reads、2 GiB预约，文档≤32 MiB、runtime文件≤512 MiB；读前预约、返回字节另计，末片及EOF探针≤filebytes+2。normal epoch_facts 7次打开，critical门21、extra门710，均为分别新 Reader 的账本，未合并冒称一次总额。打开/读/内容校验主错与 close 错误分列，外层将完整账加到异常note后继续失败传播。

metadata 仍0科学导入／0数组解码；RUNTIME_EXTRA写入帽明确改为1 MiB以容纳703项新自然metadata，整体source8 MiB／当前计划110件／metadata输出4 MiB不变。最终装配需按实际生成对象核这些数，不能在未知D3体积时认定通过。

Reader 不额外创建通用owner或新的时限逻辑；原阶段checkpoint和H监督继续承担时间终态。原科学 child2400／owner2640／final2990／H3000、2 GiB／CPU200、4 GiB输出保持。新增身份读取成本可见，不把它写成模型forward费用或已实测耗时。所有未来 binding、装配、资格和物理结果仍待 Root 实际闭合。
