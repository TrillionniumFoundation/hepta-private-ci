# ORT v3 分段取得：独立源码审阅
审阅者：ndu_theory_v2。范围：固定 Git 原文、父差分、已保存 v2 失败原件及静态整数核对。未执行候选 Python／AST、取得 HTTP、模型、宿主命令或 H；未改任何 ref。

## 结论
在本限定范围内未发现正常路径的确定实现阻断。无需修改已冻结三份 Python。此结论不是 wheel 已取得、部署已成功或数值运行时已准入；新实际仍须 Root 独立核收。

审阅对象为 DELIVERY_INDEX `bc9c8f2300378c443d4c6aa0899ccb205ea6d40e`，12,209 B，SHA256 `e4a9bec957b57dacc7569dcb22f212d11ebea1e6c5d162ba13477fa10c53702d`；MF `199c923cf9547d07bf8606a54d80a097606f00f8`。21 payload 共 228,688 B，9 native 件共 87,870 B。三 Python 共 997 行已全文审阅；索引、MF及三 Python 末次全文回读均与首份相同。

## 1. 精确源码和元数据差分
- run_ort_acquire.py：父 `627ecf53ef490a100603ed4ac5c77f8a6f19e056` → `dbf18aa49fd139970d5b0e8ec09d79f8bc1c7818`，12 hunks，+140/−29。
- ort_response.py：父 `d01e827c11b791d54166919a74e6de62abbcf19a` → `c65e2b218a79f76f07685cd430cf23fe84244c7a`，7 hunks，+127/−65。
- byte_inputs.py：父 `ea9747ec3e3ff622de8a9d3858be53cd26a96798` → `54aa87db10eb60522591f54bc2aa42e4a6a31070`，仅固定 root 的 1 hunk，+1/−1。
三源合计 20 hunks +268/−95；独立严格消费原统一差分的行位置、原行和换行，正向恢复候选及反向恢复父原字节均相等。七 metadata 的 14 hunks +514/−226 同样双向逐字相等。没有执行这些候选。
原 Owner `f63107c6786ada223029e7ea0a572b5ed796f783`、support `09681d786905044ec15979d0fd9b8fc7912f4b08` 和 15 文件运行库清单保持原字；复用既有独审，不扩称当前宿主库已经重新实测。

## 2. 真实 v2 失败及前缀准入
从正常提交 `571968ddaee8d1c770d7763d241e10a7e7ed0ab0` 全文读取 12 件原始文本共 60,162 B，全部与 SOURCE_BINDINGS 的 blob／大小／SHA 相同。原 H 为 `1a2b2848821-d253-2fa6f`，exit 1、complete/durable/terminal、双 EOF；原 Owner return 1、wait/ECHILD/group absence/subreaper restore 全闭合。

原 stdout 明确是有效 206 后的 ConnectionResetError：首次种子 1,572,864 B，加成功返回网络体 3,407,872 B，形成 4,980,736 B 前缀；该前缀 SHA 为 `d8a12c6efe22f07437964a2383e9f2ed9d3e548bed24b6ed105911c105824e3c`。它仍不是已通过 wheel。未通过 Git 读取二进制前缀；这里核的是 Root 保存的完整 SHA／metadata 观察和原 stdout／RESULT／MF 的接合。新 H 仍须按源码重新完整读取二进制。

main L198–291 将上述失败、原 URL、两次源 freeze、九成员 MF、原 receipt 和两段前缀分别锁定；失败 parent.response 为 null 不妨碍读取已保存 raw stdout。所有大于 2^53 的 JSON 整数在本独审的比较中保留十进制原 token，未把纳秒 stamp 经 Number 舍入后当逐字证据。source/original/runtime 首末、raw receipt 与 RESULT、child source 与 RESULT 的关联均相等。首次原失败 0638a45… 的既有独审保持，不把它改成成功。

## 3. 24 段覆盖和网络拒绝路径
child L61–66、145–234 的固定闭区间从 [4,980,736, 5,505,023] 起，最后为 [17,039,360, 17,097,530]；前 23 段各 524,288 B，末段 58,171 B，无缝覆盖 12,116,795 B。正常完整 64 KiB 读取加各段 EOF 共 209 次，在 512 次帽内。

每个区间仅一次请求；精确原 URL、TLS 校验、禁代理／重定向／重试、identity 编码均保留。仅允许 206；Content-Range 必须唯一并逐字等于当前区间和总长 17,097,531；可选 Content-Length 必须唯一且等于当前段长。200 不能被当成替代全量下载。每段必须长度全、EOF、response close 后才开始下一段；首错阻断余段。

只向新目标 create-only 写一次已验证种子，随后顺序追加当前段。返回体上限含每段一字节探针为 12,116,819 B；写入上限仍 17,097,531 B。完整验收还要求原 whole SHA `557753ec345efa227c6a65139f3d29c76330fcbd54cc10dd1b64232ebb939c13`，不能由各段长度或前缀 SHA 替代。

## 4. 输入、预算和收尾
main L105–120／198–291／395–443 核定 39 个旧对象、15 个原运行库文件、8 个新源码和 AUTH／freeze，共 64 个读取角色。39 个旧对象唯一字节为
1,738,609 + 1,503（v2 MF）+ 6,600,392 + 75,008 = 8,415,512；
它比原 8 MiB 多 26,904 B，因此旧输入集合帽改 16 MiB 有实际必要，parent 总读帽仍 256 MiB。child 两遍约 5 MB 前缀加源码／JOB 的返回字节亦按独立 16 MiB 结构界记，不借旧 8 MiB。

读账须区分：该 child 界是成功返回的应用字节界，不是 read(n) 参数累计。按正常两遍八文件和两遍前缀、JOB 65,536 B 上界，返回量上界 10,200,172 B；高层请求参数累计为 26,804,243 B。parent 原计量也按实际返回字节累积并预留每次请求；物理页故障、TLS、失败 socket 内部缓冲／wire 字节仍未知。原 BUDGET 的各命名应用读上界合计 299,492,179 B、写上界 34,988,859 B 算术一致，不能将其改称完整物理 I/O。

main L369–383 从磁盘重新读取原 Owner receipt；正常采纳要求 return0／wait／ECHILD／group absence／双 EOF／subreaper restore。失败不会重放同段或另启 Owner。原始失败首件、已完成段数组和当前段错误保留；若 child 被硬终止，不能保证仍在内存的逐段 JSON 已输出，原 Owner 日志和关闭后 target 的完整观察另行保留。没有 group absence 时不哈希可能仍有写者的目标。

main L414–471 对 copy、原对象、运行库和源码收尾；RESULT 和 MF 的写／读回／close 错误使最终 summary 和 exit 拒绝。RESULT 中较早写入的 passed 独立不足，必须同时核新 H0、完整最终 stdout、MF 及其成员。旧输入不写、不删、不覆盖；新失败前缀留存。源码未作全局无外部写者保证。

## 5. 时间限定
child L117–120／168／188–203 的 60 s 每段和 900 s 总网络期限是调用前后的 monotonic 检查。timeout≤10 s 不能证明整个 urllib.open 或 HTTPResponse.read 高层调用至多额外耗时 10 s；DNS、连接阶段及一次高层读取内的底层操作不受本源码逐步检查。故本独审不认证每段≤70 s，也不承诺网络速度。

原 Owner 的 930 s deadline 与后续关闭链、H 的 1080 s 外层约束保留；Owner 自身的失败清理／系统调度并非精确墙钟等式。Root 已同意按此范围解释，不因本条修改冻结源码。内存 256 MiB 是 H 请求的 MemoryMax，不是实测 RSS。

## 6. 准入和剩余范围
AUTH 中本次 approved、两次失败原件 accepted_by_Root 保持 false；新 H、wheel、deployment、numeric epoch 均未填。map／freeze／request／PLAN／BUDGET 的 source root、8 源 pin 和数值帽完全相接。Root 后续批准实际槽，不以本审替代原件接收。

本包仅取得固定 wheel，不解包、不安装、不导入 ORT、不运行旧 13 科学资格，也不证明模型输出或成本改善。Root 报告已正常发布 source 52936cd68bb10f6278a9ea2c5f978aedbb61a0e6；本审的直接身份依据仍是上述逐件全文 immutable blob，未额外声称对该 commit 做完整宿主验证。

完整审阅来源和精确静态对照见同包 READS_AND_CHECKS.json。结论保持：限定源级范围无确定正常路径阻断，新的实际成功尚未发生于本审。
