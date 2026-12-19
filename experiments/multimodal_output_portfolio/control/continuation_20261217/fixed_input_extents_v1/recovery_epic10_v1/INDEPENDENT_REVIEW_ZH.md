# EPIC phase10 五缺块恢复：独立静态审阅
结论：PASS_STATIC_WITH_ACTUAL_TRANSFER_REQUIRED；本范围未见静态阻断。旧 phase10 failed/exit 2 保留；本审阅不宣称新传输或完整视频成功。

## 1. 精确审阅对象
| 对象 | Git blob |
|---|---|
| 新恢复源，363 行 / 21,336 B | 12935499b94fdf83827c6196e7e2815d94253340 |
| 协议，64 行 | 0d05f3886bb93416581dfa7a7c12d70fe3a29c0f |
| 20 个固定分段计划 | b5bdc2f8279db2f649438e2c456ebf21a959f8ad |
| 原失败绑定 | 7507321ab6a520e95bd3ea197593f92968a80a7f |
| 正常 PROCESS 请求 | 6cafd87fdb0c0c4eec075aca53547b11fec4e94c |
| create-only 源载荷 | 134f034a458394cf71f9e35541680a0ab136a7bf |
| 作者完整交付清单 | 018a3f9865e09befb1b0e4323f021d6dc0890e8c |

新源 SHA256 为 b2f96300fc7a1dc96757ce5228b533b83fcd57eff01b1a4ffb6155d13fa3c54f。以上完整正文已读；没有导入、解析 AST 或执行候选。
另全文读原 producer c34e5632a15202da95986d1bd7819b5e8caa1271、prefix helper fab5d10da45bc458e50031f3ff1cdae2b91c3bee；实际读取旧 e052 恢复源 1bf7fc3aad9ee72195bfeea95262d04b06e2fed4 的 frozen_producer 函数并作逐字比较。
原 canonical plan 8e79b282d38ca272c06632b23b1fc5e020213cd4 本次重算精确五 extent / 二十 part 关系；不冒领本次全文重审其全部 6,635 行。

## 2. 已实读失败原件与独立身份核对
原 H status 206dbfe97007a10abe9f249620fa8a09cc4f190f 记录 job 1a28ad9a753-774e-64e0 failed、exit 2、非 timeout / cancelled，日志完整耐久且终态确认。
原 receipt ba71174f5998b42da7199b86f83d64fc85a3249f 的 16 行 transfer 中 11 完整、5 失败；完整 receipt SHA256 独立核为 8368a32a946cf4935eaae998f7b6c33bc8e8b06093f0efadc18d449ca60446c9。
五个单独原 record 已完整读取并各自重算 SHA256，与 receipt 的 record_original_identity 及删除该自指字段后的全部 JSON 值相等：
| extent | 原 record Git | 原未核 partial 字节 |
|---|---|---:|
| e136 | 296a6e3b800bb34c5587e755d1c021699f8196cd | 5,242,880 |
| e139 | ebac247f8de7575f4a1fade4ab9fe61e9827615e | 4,194,304 |
| e140 | 6ef8367a61217db041d8bcc72e7b2ff6cc788d60 | 6,291,456 |
| e145 | 22a054e6d7ce7e00e90066a66d6f863e58b05ec9 | 4,194,304 |
| e146 | 9df47a1bcb1a6ba98319346a4d28b80ae7a54d1c | 7,340,032 |

旧 partial 合计 27,262,976 B，仅作为原失败事实记录；候选不打开、复用或更改这五个 payload。
每个新 part 的 URL、对象序号/长度、ETag、Last-Modified 与原 canonical extent 相同；四段依序无重叠无缺口，精确覆盖原 8 MiB extent。共 20 次各 2,097,152 B，HTTP 正文上界 41,943,040 B；同时保留小段和重组件新增 payload 上界 83,886,080 B。

## 3. 真实代码与失败保留
frozen_producer 的函数内容与旧 e052 版本逐字相同（仅函数后分隔空行数不同）。模块 main 不在加载时执行；新 START / DEADLINE / TASK / OUT / R / CREATED / metadata lock 与计数明确重绑，原函数全局仍指向被更新的 namespace。
继承 helper 只暴露原只读五函数；其 checkpoint 也使用本次统一期限。新 transfer_part / assemble_extent 是本次实际全文审阅内容，未冒称沿用原 transfer 实现。
HTTP 使用原正常默认代理、TLS 与 data.bris.ac.uk 固定来源限制；不重试、不改 URL、不重定向。严格 206、完整 Content-Range / Content-Length、identity 编码、无 Transfer-Encoding、强 ETag 和原 Last-Modified 后才写新 part。
每段 create-only 写入、完整流长度和 SHA、fsync、只读最终名、独立磁盘全 hash/stat；四段组装再次逐段核原磁盘身份与复制前后 stat/SHA，最后核新 8 MiB 全盘 SHA。没有伪造 publisher extent SHA；完整视频 publisher MD5 仍待后续。
普通异常保留本次 partial、已写字节、流 hash 和原因；record 出版失败使该行 complete=false。成功 rename 后立即改 retained_path，后续 chmod/hash 失败仍准确指向已留最终文件。
OUT 必须全新；旧 source/helper/plan/prefix/failed receipt/五记录在结束时逐字复核。最终成功还要求五新 extent 全部完整、资源成员未变与末 checkpoint。
硬终止、阻塞 I/O 或最终出版失败仍可能没有完整最终 receipt；源码并未提供超出正常 H 外部生命周期的耐久完成保证。旧 partial / 原失败终态不因此被改写。

## 4. 请求与资源机械闭合
独立 base64 解码 create 载荷等于新源全部原字；expected_version=absent。PROCESS stdin 逐字等于绑定 11,517 B，两个 argv SHA 分别等于新源与绑定原字 SHA。
正常 desktop、既有 CPython 3.12.3 解释器、既有 cwd、固定 flat source；请求 900 秒 / 1 GiB cgroup / CPU quota 100% / nice 5，内部共享 840 秒与最多两网络线程、单 socket 上限 20 秒不变。
这不是 aggregate CPU 100 秒门。旧 resource_state 要求原完整计划的磁盘余量；本次再加 80 MiB，且未改 RLIMIT_AS / CPU / FSIZE。metadata 共 1 MiB、单件及最终 stdout receipt 256 KiB 门保留。
上述截止是合作式 checkpoint 加外部 H 总时限；不能仅由 socket timeout 推断必在 840 秒结束。当前未运行，不能承诺速度、成功率或文件系统持久性。
独立纯文本/JSON/base64/SHA 检查已完成；没有 HTTP、H、科学、媒体解码、模型、候选 import / AST / 执行、Git ref 变更。

## 5. 下游边界
新 receipt schema 是 hepta.fixed-inputs.epic-subrange-recovery.v1；原 phase10 的 11 完整加五新重组件须由另一个经审适配器选择。当前 assembler / P 未自动接受此 schema；不能把本次恢复源静审当全视频、自然 bank 或 encoder 准入。
原失败保留、新恢复是否成功以及下游全部真实视频 MD5/SHA，均须等待各自正常实际原件。H 的来源可信性由 ROOT 已认证的正式原件和固定 pins 提供，单靠 JSON / hash 本身不授予权限。
