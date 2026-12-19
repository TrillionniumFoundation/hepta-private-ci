# EPIC 四配置 1 MiB 恢复核心：独立静态审阅

结论：PASS_STATIC_WITH_EXPLICIT_SCOPE。以下冻结源码、四配置及真实旧证据未发现本范围静态阻断；执行和最终媒体准入不由本审阅给出。
审阅者：control_theory。只做 Git 原文读取、JSON/整数/文本/hash 核对；没有候选 AST、import、函数执行、HTTP、H、模型、科学任务或 ref 操作。

## 1. 精确绑定与实读范围

- 核心 fc27b10df397aba2643c424a0d1f2f08b0f0a535：518 行，37,767 B，SHA256 96dcdefa0db25a603e89bc5d9095bc35805fd26e29e9dfad82ab7d89cd1b47f3。
- 完整交付 16d4e7aca71eb5a6af7392425c0b7b4ed768e973；协议 a64a2e9437c4f8a82536e8cd05a7f2bff457833f，66 行全文；差分 ab4db8873c0f231f310b1f3f465bb05dbb7b9e36。
- 四绑定依次为 249b403b0464c70b24798d2e265d0adb94a21ca9、3cec5585891919b3f1ff4d6fd4a55db521ba134c、312f6337f19e289527bdd38bf3f988cbb48b9cf5、cb87fa7df8d667fc3aee8ffa61e941616fd7720a。
- 四 PROCESS 依次为 fabcf78be6581ecaec8266fc69ca79fd9040d030、a31207f46324574e18f1f28b34a4ebadb3e4afc8、030521549cbb50aa3aeef5c89fb1ba1f39b2d495、36ea77e9b85bcb131b00c6fba93f6af1dc0c8a40。
- 来源表 5e8161e2dd6a093b58a8aa40e9979069dd608022；独立核对原件 4e84cd13d47a082ad5b924fdc34253341ff72f90（14,053 B，SHA256 c18420529d488ad48fc2cd04da7ac881d0f0e76af81e9dae7019b3b7b80b7077）。
独立核对原件保留 33 块正逆文本重放、四计划、四请求、五父回执/终态、39 个记录、八个历史原文的逐项身份；没有以作者的 241 检查摘要代替这些独立核对。

## 2. 固定范围与完整覆盖

| repair_id | canonical IDs | GET 数 | 正文 B | 新 part+canonical 存储 B |
|---|---|---:|---:|---:|
| epic11_03 | e150/e151/e155/e160/e164 | 40 | 41,943,040 | 83,886,080 |
| epic14_01 | e200/e201 | 14 | 14,558,986 | 29,117,972 |
| epic15_02 | e224 | 8 | 8,388,608 | 16,777,216 |
| epic17_01 | e248/e252/e260 | 24 | 25,165,824 | 50,331,648 |

上述范围由原完整计划 8e79b282d38ca272c06632b23b1fc5e020213cd4 独立重建，URL、对象、索引、长度、ETag、Last-Modified、相邻偏移全部相同。每片不超过 1,048,576 B；唯一短尾 e200_q5 为 927,498 B。
四配置合计 86 个 GET、90,056,458 B 正文、180,112,916 B 新存储，是四个独立 ROOT 请求的加总，不是一次执行或共享一个 900 秒配额。
绑定最大原始 stdin 为 57,094 B，小于 65,536 B；PROCESS 的转义 JSON 外壳 68,590 B 不等于 stdin 字节数。四请求分别绑定唯一 identity、同一源码 SHA 与对应原始 stdin。

## 3. 源码与网络/落盘逻辑

33 块差分正向精确得到最终源码、逆向逐字恢复 bc8b79af30fd5d7dabfb4dfc3235d10939535b02。need/failure/encode/frozen_producer 保持原字；transfer_part 的唯一原位变动是固定 ID/长度门改为 q0..q7 与真整数 0<bytes<=1 MiB。
完整新代码仍仅接受四个固定 repair_id。每个输出目录 create-only；原 producer c34e5632a15202da95986d1bd7819b5e8caa1271 与 helper fab5d10da45bc458e50031f3ff1cdae2b91c3bee 先按原字身份校验，未来运行时私有 namespace 绑定新 START/DEADLINE/OUT/计账状态。
正常代理与 TLS 行为沿原 urllib；EPIC 主机/URL 限定、禁止 redirect、单片一次 GET、无 HEAD/自动重试/替代 URL。206、Content-Range、Content-Length、encoding、强 ETag、Last-Modified 必须完全符合冻结片段。
最多两线程；socket 至多 20 秒且服从剩余期限。写入用 O_EXCL/O_NOFOLLOW，只按实际 write 数累加并 hash；fsync、rename、完整新文件独立盘 hash/stat 成功后才置 complete。
canonical 汇总要求所有新片完整且连续覆盖，先重验每片盘身份，再按 FD 拷贝复核 hash/前后 stat，最后对新 canonical 完整盘 hash。该路径不读或复用任何旧失败 payload。
部分写入保留路径和已写前缀 hash，不能把该 hash 自动叫独立完整盘验证；元数据保存失败会令 complete=false。硬杀、磁盘/输出上限或最终出版失败可能使末回执缺失，本 peer 不承诺无条件完整失败报告。

## 4. 旧失败与未知历史均保留

独立取得并核五份完整旧回执及对应正常 H 终态：phase11 6db949f3e41393301a8749d7cae2425b139c2f29；phase14 13e12c27769794be8da3b87a91f30119f0e1af70；phase15 21b0371f7d991d7a0499868dcfc412d3fa37b6d2；recovery15 0de2126077814c2a552f72fd703565c2e50e7aae；phase17 e372d60345a5b093936f159a109ebe793e7a6bfa。
五个失败集合、对应 job/source、实际写入数和 39 个独立记录原文均与绑定相同；全部原始 record 的字节长度/SHA 和所在 receipt 整行内容独立相等。超 2^53 的 JSON 整数没有经 JS Number 丢精度后冒充原文。
phase11 的 legacy transfers 与后续 fragmented canonical/parts 不混用。phase15 两次失败分别保留 e224_p1 的 0 B 和 1,048,576 B 历史，不把较新失败覆盖较旧记录。
五父回执 reported written_body_bytes 合计 504,084,170 B，含其历史成功部分；这不等于本轮新下载，也不包含未知旧执行的可确认成本。
R11 的八个原始 history 文本均从各自 Git pin 实取并逐字与 binding 相等；原请求与旧 20×2 MiB binding 互相对应，不强行等同新 40×1 MiB plan。
原 job 1a28b3267c8-774e-66af 保留 historical_execution_outcome=unknown、original_cost=null、current_process_quiescence_verified=false；服务/目录不存在只是已注明的有限观察。旧 _02 准备件不因此被执行，新输出固定为 recovery_epic11_mib_03。

## 5. 资源、CREATE 修正及未覆盖事项

每个请求仍为正常 desktop、outer 900 秒、共享检查点 840 秒、1 GiB、CPU 100、nice 5；两网络线程和 socket20 不变。最终外层资源约束须由 ROOT 的真实运行回执判断，源码检查点不是独立硬实时保证。
元数据总 1 MiB、单件/最终 receipt 256 KiB、源码 65,536 B、stdin 65,536 B 的既有门未扩大。预检查空闲盘是观察值，不是存储预留；源/原元数据前后相同也不是独占 lease。
CREATE 原件 0c92efebafaab0de51b8655831b917aae0eec970 确实包含工具不支持的 mode 字段，不能直接称其全部字段已准入。ROOT 报告首次 INVALID_ARGUMENT 后仅删除 mode，使用 host/path/data_base64/expected_version 四字段正常 create-only 成功，实际 mode384；源码字节和 SHA 未变。本 peer 直接核原 CREATE 解码等于源码，未另行调用 H 或独立领取此次写入回执。
ROOT 后续 19/20 拆成四阶段、总 outer 上限改为 3,600 秒的另一个方案不在这四配置核心范围；不得从本 peer 推成该方案总预算不变或已审。
当前既有 assembler595653/P4d09 尚不能把本新 schema 自动当成完整输入；后续 typed 接线及真实成功原件应另核。保留 all_epic16_verified/model_loaded/encoder_accepted/science_executed=false。
没有读取大媒体、验证完整视频 publisher MD5、运行恢复器、执行编解码或模型。本结论仅覆盖冻结源的静态逻辑与所列原件的文本/身份对应。
