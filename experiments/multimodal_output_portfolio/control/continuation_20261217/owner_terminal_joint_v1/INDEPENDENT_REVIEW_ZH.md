# Owner terminal → joint CE 独立静态审阅

结论：PASS_STATIC_WITH_ACTUAL_COMPILE_TEST_REQUIRED。实际读取范围内无剩余阻断；没有执行、AST/compile/test/fmt、H或ref更新。
审阅者control_theory。只读Git原文与纯文本逆差/hash，不把源码审核写成测试成功。

## 冻结对象

| 角色 | Git blob |
|---|---|
| core 272行 | 090af9af66f2bafd7bcc068251923d952a8b5457 |
| tests 290行 | e98ecd47068b900aa2ed1c273d9bab3b306e4f95 |
| parent 231行 | ba9f09c6c5a6b16a460dd8121b98676b81263343 |
| lib 344行 | 7f71245e6812f12273ef1d89b966dcf936b627ae |
| 合同71行 | 2cb509d4a8d608c5d0564a1a0c16a8dda9cff742 |
| manifest47行 | e434e6858065171ff8584ee5815403ed41e81806 |

core/tests/parent/合同/manifest全文已读；lib核新增导出与全文文本逆差。
四Rust的实际bytes/SHA256均独立重算匹配manifest。
parent删9行精确恢复66563aa4ca9758d6f1d9491ece8eaef6d07f75c4；lib删6行精确恢复4a7b7ba298f01667cc3d513586511687410c0940；两项True。
额外实读joint模型a4b7e67d330c5b0c62de3119c84c524de6514177、WorkControl e5d070ea8162e98353961aa133636c5d965bbfdc、
count/N c674248f084d67d5691dde8d0e8f4042ca377ee7及原durable fixture ca00208afec224039dc1d0c7ce18024ca63c2db7全文。
production9b45e099134fb06df367fd13eac87f06f26f4980只读read_dataset_records/相邻freeze/commit范围，未冒领整ledger/信任协议重审。
manifest列出的其它作者读取范围不是本review自身全文范围。

## 来源与借用

私有FrozenOwnerTerminalJointV1只从真实FrozenTerminalCellV1及owner构造；inspection不能回灌为可信candidate。
子模块访问父私有字段合法；旧freeze的terminal/unit/run/objective/action/time准入保持。
Decision按episode、Outcome按record ID，再由outcome.episode_id配对，不靠记录次序。
逐sample复核value/evidence/action/sensor；输出保留两record ID、两个原event digest，pair摘要是派生身份。
最低样本数逐action检查；raw仍在[-2^32,2^32]，不静默缩放。
joint只合并相同next-boundary与exact outcome，count/N、source membership保持；CE不先用Q32概率投影。
读取疑点已解除：真实read_dataset_records返回Vec<&LedgerRecord>，into_iter移出owner内借用，非临时owned Record，故无需clone修复。
fit读取/尾部及evaluate前后使用原owner revalidation；新无关记录不进旧cut，correction使旧cut拒绝。
不重证底层签名、并发、host clock或owner权限；now的语义沿原owner合同。

## 目标、资源与权限

新scheme只评价已完成观测的原unit terminal值，0 continuation/内部boundary不声称执行STOP、decoder完成或budget reset。
复用旧NET数值原语不等于证明该观测值已含全局净费用；外层独立target/contract/scheme准确标记此区别。
constant sensor/profile不证明历史充分、物理Markov性或因果action效果；原签名不推出IID/泛化/策略收益。
来源与estimate的DENY_ALL、numerical/population None均保持；未接共享caller或artifact adoption。
F+2N+A及F+4N为声明的整次结构准入，不计量每次owner I/O/全部hash/CPU指令，不是跨调用自动扣额。
同WorkControl保留deadline/cancellation；内层completed从0起但外层容量预检和终检未丢。
opaque freeze给有限原source/sample/action域，相关usize/u64和式在该域不溢出；不把逻辑门称硬实时OS保证。

## 四个测试的静态检查

1. 真实签名durable owner先写Decision，再逆序Outcome，独立预期向量使用原AppendReceipt.event_digest。
   read(-1,1,1)均值>0，eta1 partition=(e+2/e)/3>1（e>2），故CE<0；abstain0的CE=0，符号有严格解析余量。
2. 新append不进入旧cut，旧结果逐对象同；真实correction拒绝旧freeze拟合与candidate使用。
3. 逐action minimum及原unit raw上界错误路径保持。
4. 原freeze unit/action set、fit/use时间、NaN eta、预算/取消、unknown action路径均对应实际API。
fixture与既有ca002的trust/signature/durable调用对照一致；尚未实际编译，后续ROOT真实just gate仍必要。
不新增病例、不重跑旧求值器/科学，也不据此宣称全局动态NDU接口已闭合。
