# MiniLM staged create-only 准备器：独立源码审阅

审阅对象：DELIVERY_INDEX `d42ce9f6761445d2289b533c63bf609382cb8d79`；脚本 `73715cb94b17af0f07d998dfd78f150f7020c660`，16,318 B，SHA256 `9b426487f4fe7bc08fb811e13676fdd9e6f6f5f715597bc3e1da45826715f745`。本报告不改源，不批准或启动 H。

## 结论及范围

在本次固定准备器及配套配置范围内，未发现确定的正常路径源码阻断。新脚本 355 行、旧 UJI 父 193 行均已全文审读；相对父的 1 hunk、+321/−159 已正反逐字重构。配置、map、request、plan、manifest 和固定嵌入内容已核，28 个唯一 Git 对象共 445,826 B 完整取回及重新计算 byte/SHA。

16 件拟部署原文件共 148,370 B，分别从正常 commit `d53c5c004ca264c8bfbb430912f2db272bf0f404` 的准确路径完整读取，均与 CONFIG 嵌入字节、SOURCE_MAP、既有 staged index 和 freeze 逐项相等。对这 16 件的本轮检查是传输身份检查，未把它扩称为重新语义审完 acquisition、Owner、轮子安装或模型代码。

本报告仅为源码/静态检查。没有 Python 导入、AST/编译、准备器调用、H、宿主操作、网络取得、模型或 ref mutation。实际 approved CONFIG/AUTH、主机目录状态、解释器首末身份、材料化 H 和 receipt 仍未在本轮取得，不填成功。

## 1. 来源与请求闭合

- 固定旧父：`ba36a7010234e2efea041bba66efa06269f624ef` 下 UJI data materialization 的 `materialize.py`，blob `8df140351edd477292c5737d50a5e7f77ea6249a`，9,915 B / `5d5b8614d71d0e79e6fb2767b36f2b3c0d76374c25f1ac3920dc73c563112a6f`。
- 差分 `04ade6ad802ed13c794eec40962f829bb68718a7` 的全文正向得到新脚本，反向得到旧父；没有换行规范化或未表达的 EOF 修正。
- 16 行均为固定扁平 `source_v2` 成员，唯一 basename。固定 freeze 2,290 B / `40d80d4c3295ddd19fc399b5b36853b5b6c3f960b110d392fd9e5e3e2cc3192b` 覆盖其余 15 件。
- AUTH 模板原 blob `72d4651ba45201022e8f87c5554e1d5c57996bf4`，6,292 B / `457d51886b8d0ed04b11308dc49437748406fc940d88208f1f217b543f66dece`，与 CONFIG 原文完全相等。
- REQUEST 的 `args[4]` 就是完整新脚本；前四项为 `-I -S -B -c`。后两项留给完整 approved CONFIG 的十进制 byte length 和 lowercase SHA256，stdin 是同一原字节；Python 中 `sys.argv` 长度 3 与此一致。
- 模板维持 `materialization_approved=false`、approval publication 和实际 AUTH 字节/pin 为空；直接执行该模板会在 filesystem 写入前拒绝。没有把 source-only 状态写成可派状态。

## 2. 写前门与确切修改域

脚本 L184–249 先核 isolated/no-site/no-bytecode、argv、完整 stdin 长度/SHA、重复键与非有限 JSON、固定 root/publication、16 件每件 byte/SHA、总 148,370 B、完整 freeze、固定 AUTH 模板、approved AUTH 和已接受 ORT 的声明性绑定。L253 只有该函数成功返回才开始打开固定目录链。

L254–270 以目录 fd 和 O_NOFOLLOW 逐个打开 `/`、`home`、`qian-qi`、`.cache`；专属 root 只允许新建，或使用普通且归当前 uid 的既存目录。既存 root 顶层最多 61 件，均须普通文件/目录；`source_v2`、`transport_v2`、receipt 与五个后续 runner 输出名必须不存在，随后才创建两个 payload 目录。

明确的范围澄清：不能把“全部门在任何写前”扩大成“任何准入失败绝无写入”。所有配置/内容门确实先于 filesystem mutation；但新 root 在 L262 创建后才观察其库存，而且一旦 root fd 已取得，L328–342 在 filesystem 准入失败后仍可 create-only 写失败 receipt。例如既存 root 含 `acquire_v2`、而 receipt 不存在，会在 L269 拒绝 payload，随后只尝试写失败 receipt。这个路径不覆盖旧项、不写 payload，也不能 H0；它是本源声明的失败留痕，而不是零写承诺。若下游要求严格零写拒绝，须另改此诊断策略；当前没有将它算作正常路径阻断。

写域是专属 root（仅缺失时）、新 `source_v2`、新 `transport_v2`、16 个原源文件、1 个 AUTH 和固定 receipt。脚本没有 unlink/rmdir/rename/replace、主动清空、旧文件写打开、payload import、eval/exec、subprocess、shell 或网络调用。Owner 源是被复制的文本，本 H 不运行 Owner。

## 3. 17 文件完整性、持久化和目录保留

L143–170 对文件使用 O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW，0600；逐次 write 记 byte/call，文件 fsync 后 close。每个尝试先加入 WRITE_PREFIX，短写继续按实际 bytes 记账，零写/超帽拒绝；没有失败重试、删除或回滚。

L110–141 完整读取时核 regular、nlink=1、uid、0600、长度、fd/path metadata 一致，完整 SHA 和额外 EOF；每次读取前预约请求字节。L279–295 对全部 17 件各做即时读回及末次读回，第二次要求与第一次 metadata 相等，最终 `FINAL==WRITES`。source/transport 库存各须精确相等；新目录的 device/inode/mode/uid/gid 保持。

原 root 顶层名字/metadata 在初始、17 件结束、receipt 之后接合；末次 root fd 与固定 parent fd 下的 root 名相等。旧子树内容没有递归读取，顶层 metadata 相等不能推出旧普通文件内容或子树逐字不变，也不能证明没有其他 writer。路径检查使用固定已打开父目录链，不提供 concurrent rename 的 CAS/全局互斥保证。source/transport/root/parent 依次 fsync，不声称单个系统调用延迟有硬界。

## 4. 首错与晚期错误

L51–54 只保留第一异常。read/write 内 close 失败写入 CLEANUP，调用者随后拒绝；原 read/write 异常不会被 cleanup 改写。L303–313 将收尾 deadline 延至起始后 50 秒，只为保存失败前缀，H 仍是外部 60 秒帽。

receipt 在最终关闭 root/parent 前写入，所以 receipt 的 complete=true 只能是中间证据。L332–339 还须 O_EXCL 写 receipt、全读回、SHA、root fsync 及最终库存；L343–348 关闭全部剩余 fd，任何 late close 错误使 FIRST/CLEANUP 阻止 ok。最终 stdout summary 和 exit code 由这个 ok 控制。因此 late close / receipt / path 错误不能因早先 receipt.complete=true 变成 H0。stdout 写出自身若失败也不形成正常成功返回。

接受必须同时核：原 H exit0、complete/durable/terminal、双 EOF；完整 final stdout complete=true 且 error/cleanup 空；receipt 原字节 pin；17 项 WRITES/FINAL 和 freeze。未知 H、单独的 receipt 或单次文件存在均不足。H 超时/强制终止可能来不及写 receipt，原工具状态及已留前缀必须保留。

## 5. 独立预算复算

以下为源码算术与 full-return 正常路径，不是观测运行费或物理 I/O：

| 项目 | 复算值 | 硬帽 |
|---|---:|---:|
| 配置请求 | 至多 393,216 + 1 EOF B | 配置 393,216 B |
| 17 payload 两遍读取，加各自 EOF | 2 × (148,370 + 65,536 + 17) B | 合并读取帽内 |
| receipt 读取，加 EOF | 至多 65,536 + 1 B | receipt 65,536 B |
| 合计 requested read | 886,600 B | 1,048,576 B |
| full-return read calls | 71 | 4,096 |
| 新文件写字节（17 payload + receipt） | 279,442 B | 524,288 B |
| 正常 os.open attempts | 60 | 128 |
| 正常 fsync calls | 23 | 128 |
| metadata calls，61 个旧顶层项时 | 334 | 1,024 |
| 枚举 entry，61 个旧顶层项时 | 205 | 512 |
| 同时追踪 fd 上界 | 8 | 累计 opens 另有帽 |

16 源都小于 64 KiB，AUTH/receipt 各最多 64 KiB，因此 71 是该 full-return 条件下的调用数。短读取会重新预约请求，并可能耗尽 byte/call 帽后拒绝；不能把 886,600 声称为任意短读下的请求上界。write loop 按实际成功写入收费且有 call cap。fd/stat/scandir/close、哈希、解释器 bootstrap 和 stdout 不能由这些文件字节计数换算成零物理成本。

时间/资源仍只是新运行上限：H60/work30/final50 秒、256 MiB、CPU100。单个 stdin/fsync/filesystem call 不由 Python tick 中断；实际足够性本审未执行验证。

## 6. AUTH 与后续准入边界

材料化器消费 Root 已核的 approved CONFIG；只允许模板的 approved 和 ort_acquisition 被替换，其他已有字段保持相等，可有不覆盖字段的 Root 注释。ORT 绑定门核 accepted、publication 形状、Root_review 为对象、H 非空 ID/digest/exit0/三终态布尔和 result/manifest pin 形状；它没有重新读取原 ORT 文件、独立证明 EOF/Root review 的内容或远端 publication。完整原件接受仍由 Root 和后续 staged runner 负责。不能把此材料化 review 扩成实际 ORT/ABI/数值资格通过。

没有确定问题要求改变冻结脚本。建议只在下游引用本结论时保留上述失败 receipt、顶层 metadata、实际 AUTH 尚未绑定和最终 H 收尾四个范围限制。无需为本报告重跑科学或旧安装流程。
