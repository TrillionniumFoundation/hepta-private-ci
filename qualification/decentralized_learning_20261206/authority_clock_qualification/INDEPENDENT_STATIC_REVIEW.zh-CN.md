# 宿主 authority clock：独立静态复核

本复核针对 root 冻结的 clock overlay，基线 `9c0dd24a40723fb1b4529530eb35d4c2bf11928f`，复用已完成原生资格的 FileAuthorityFrontierStore。实现是可信 OS/operator 条件下的时钟投影与持久下界，不是远程时间证明。

| 文件 | 冻结 SHA256 |
| --- | --- |
| authority_clock_host.rs | `61c74f7e011dcc2211dd08a6dfca1f498ee943781f0f48b1efb4b30242d9c7bf` |
| authority_clock_host_tests.rs | `46f78a9948ab81d1881a0a7e02a09b8e236493397cdb0c0fe48506b7d5bf7075` |
| lib.rs | `5ada70ec134642c8d70ef62d5f36af1257e27aee83088f7c12e32afaf412b68d` |

## 具体发现及修正

初稿只在持久 CAS 前取样。CAS 或 fsync 可能耗时较长，因此提交前新鲜的时刻不必仍能作为返回时的有效时间。第一次修订增加 finish，但只比较当前 wall 与已确认的旧值，仍会漏掉“长延迟恰被 wall 回拨抵消”的情况。

精确反例是：anchor=1,000,000 ms、skew=2,000 ms；先 observe(elapsed=1, wall=1,000,001)，再 finish(elapsed=3,002, wall=1,000,001)。旧 finish 会成功，虽然单调时间已经经过 3,001 ms，当前 wall 相对当前投影也已偏离 3,001 ms。最终冻结版加入了三项独立比较：本次持久化前后 elapsed 差、当前 wall 对重新计算的当前 projection、当前 wall 对真正返回的 acknowledged 值。连同年龄、elapsed 倒退和 checked overflow，三个反例现已纳入同一 delayed-ack 测试；我尚未用测试结果替代此静态结论。

## 在声明假设下可确认的性质

同一 mutex 保护取样与 CAS 顺序。observe 先置 unavailable，只有通过全部校验且 CAS 成功才更新下界；finish 也先置 unavailable，错误后没有恢复或重试路径。相同毫秒仍调用 CAS，能使用底层 store 检测其文件身份/历史变化或 expected 冲突。未知 CAS 结果可能已经前推持久下界，但原 clock 随即永久拒绝，保守保留这次前推。

每个成功返回值至少等于此前已确认下界，且返回值已由独立 frontier 持久确认；重新构造只从真实 host clocks 采样并加载原下界，不能从公开序列化 timestamp 构造对象。只要外部下界未回滚，重新打开不会返回低于它的值。最终 host 取样点还检验年龄、新鲜度和两项 wall skew；该检验不是任意未来执行时刻的保证，使用者仍需按原 FinalUse 边界重新核对。

单 writer 是部署要求，不是 u64 CAS 能识别一切写者身份的证明。两个调用者在同一值上做同一 no-op 不会仅凭数值暴露身份差异；真实部署必须保持专用 owner 与一个活动 clock。底层 FileFrontier 的独占文件锁和 live snapshot 检查也不能取代外部 custody。

## 明确的容量与成本边界

现有 FileFrontier 上限是 16 MiB。每个不同的 projected 毫秒值会新增一帧，帧大小是 `4 + serialized_record_bytes + 32`；文件还有初始 magic 和 genesis 帧。同毫秒的 no-op 不新增帧，仍会校验全历史。每次 load/CAS 的检查成本随已有历史增长，连续追加时不能把累计成本当常数。

因此应该按真实 distinct-ms 提交数、实际帧字节和调用频率预先给容量预算；这次实现不能据此宣称可连续 20 小时运行高频 daemon。满容量、过期 anchor 或未知持久性时 fail closed，不丢历史、不重置 floor、不临时压缩绕过。未来若要有限空间 checkpoint，需要独立受保护的代际/恢复协议，不属于本次修订。

## 范围

三项已发现的新鲜度问题在冻结版中得到修正，声明假设下未见新的阻断语义错误。九项 native 测试、编译成本、实际 host + file-floor reopen 和格式化后精确源码由独立执行 receipt 给出。本 review 本身不认证 UTC 初值、OS 单调时钟速率、管理员诚实或外部 frontier 防整机回滚能力，也不产生 lease、来源许可或 ModelUpdate 授权。
