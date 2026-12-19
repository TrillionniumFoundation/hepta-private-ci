# HIA affine 135 与修正后 512 workload：独立静态终审

结论：原两个漏参用例已最小修正，本声明范围未见剩余静态阻断。本审未执行 HIA/VM/native、Core、候选、AST、模型、codec、Rust、CI 或 H，没有修改源码/tree/ref。
这是 ROOT 报告 emit/encoding 成功及旧 reference baseline exit1 后的补充静态审查，不能标成执行前通过；静态 512 预期核对不等于 512 native cases 已运行。

## 固定对象与原失败

Core 43bb6ff5b2cb49fa4f6348d141b04a8a8c694b95（135 行 / 10,119 B）原字不变。
新 workload 4a80267d6dc0bb921206f5a71798ec9a4bb87bd8：65,220 B，SHA256 9c163b7d6db2aeeff68c1c4124440bf06295dd9cac332b2ee3cdaad82e84a119。
新 oracle a032a63ace9b61f3491a0500db0bb2354d053776：386,676 B，SHA256 838b65e507dd022e8848c3a61bc5faf35e0b6ea688463f033a9c3084b0fb2954。
两件均正常 Git 全字独取；仅旧零基 case452/453 的 xp_below，在 upper 前补 profile=0。每文件恰两唯一替换，正向全部字节同新原件，反向全部字节恢复旧705465/c021。
全部 expected、次序、512样本、repetitions=1、warmup=0 不变，不删失败用例，不增资源。
原负peer e52ed010cac33c8b4a2a37d09e06c0fd2530c7f0 与5,284核 c070dd65a0eee05d9a7d47fccb0ae0372b4c291b 保留：原2项arity为假，不是已执行成功的bounds trap。
作者修正合同7e3c135abefc58428134552dc68f268a155197c6全文及精确delta4fe2bfb65b15e6d0bcce06789d926754ffcb57c5全文已读、正反独核；其113,186B新检查仅完整身份取得，不替代本审。

## 源码、语法与数值

全文读 Core135、原合同75、修正合同30、来源账；issued grammar057c完整原字与正常读回执b4d8相等，completed/next_cursor=null。本次语义细读1–229、562–758行；不冒称其它正文重新语义审。
纯JSON局部名称/类型/显式边参数检查为2exports、6blocks、68ops，guard在checked算术前；U为24+32ops，Z为9+3。这不是官方verify_core，也没有解释执行Core。
四组权重/分母为(1,1,2)、(31,33,64)、(32,32,65)、(31,33,65)。同右费先减再加权/折现，左费在结果后扣，Z=4(xp−xm)；不重复扣起始费。
trunc0 div/rem 的负余数减1、正余数加1给floor/ceil；U用lo/lo与hi/hi，Z用hi/lo与lo/hi，创新分支顺序保持。
域 |xm|,|xp|≤2^40、fees≤2^32、profile0..3 下，中间 |N|<2^47、|Uraw|<2^41、|Zraw|≤2^43，有i64余量；输入extrema先signed guard，未做abs。
仅覆盖固定Δ=1/64、W=±1/8的两原子条件generation步。STOP、起始费用或随机不同duration的外层混合不能由单个该步代替。

## 全512数据核与来源

全部512重新核严格字段、原字整数token、六/二参数、真正bool、i64域、expected。大i64只按原decimal和BigInt检查，不经Number重写。
修正后472returned、40bounds trap（U280、Z232）；两修正例为合法六参调用，xp=−2^40−1被guard拒绝。
预先固定96实际H2 generation行、384原端点按次序、原行SHA、费用与映射全部相同；另核保存xi分数的U/Z恒等式及原区间包含。整trace4795行只作完整身份与所选行核，不重算整树。
独核 c965212e1437b0763004c990f2ce7605a44d7c85：439532 B / SHA256 d0b0e45229c537cfda3ceff09c6b958a8c454cdd4140d521f8ffd4deed1663a5，5302项自有数据谓词全真。作者全512表不替代该结果。
自有reader初次键序假警的原文/前后身份及旧真实两例负记录均保留；修正读者不改候选。
当时原Core同字emit/encoding成功、reference baseline exit1/no report/0native cases由ROOT报告；VM完成case数未知。本审未独取实际stderr，不断言漏参是唯一实测根因。

## 限定结论

未见修正后Core/输入/数学声明范围静态阻断。新实际admission、VM/native结果仍须ROOT正常回执，本peer不预填成功。
整数界及有限expected不证明continuation真实覆盖、critic/连续误差、一般backend refinement、性能或生产owner权限；unsigned单函数refinement不适用于本signed双函数。
原Q3训练/接受门、原Rust、所有旧失败不改；无新执行请求、resource调整、adopt或权限。
