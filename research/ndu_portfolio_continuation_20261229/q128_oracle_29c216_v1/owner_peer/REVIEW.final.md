# Q128 local owner 最终限定复核

结论：ADMIT_CONDITIONAL_SOURCE_ONLY。最终 owner.py 为 16,492 B / SHA256 01376d5b916d430ee3a279d2e3403454514c9264af818353a27eb1ce580a7885。QO-B01 在此源码范围关闭；范围内未见剩余必须修正项。没有运行任何 owner 或数学函数，没有 H/Git 调用。

原 2c2d9df（15,943 B）全文审阅保留在 REVIEW.initial.md；其 HOLD 不回写为通过。中间 7a36（16,488 B）与最终01376各自完整保留，两个精确差分另附。

最终差分闭合：
1. Clock.setup 用 started+120秒减去arm前新取的 monotonic_ns 计算工作剩余量；非正即close并拒绝工作，不重新给120秒。
2. Path(__file__).resolve 与完整 owner read 均在 clock.setup 之后、受保护try内部。
3. close 每次保持已给deadline、started+150和now+30中的最早值，再无条件设置hard handlers与剩余计时；没有先置bool造成重入漏arm。
4. Output新目录的父目录均fsync；每件完整file fsync与原字readback后，对其父目录fsync才登记完成。文件/目录失败均走失败关闭，未声称不受不可捕获OS故障影响。

原数学72cf三模块、原13点/6segment、预算144MiB数学/160MiB owner、3MiB数学单件、两独立进程导入接口、所有source和parent原件准入关系未变。CPU90/120、AS768MiB、work120/close30/absolute150仍原字。源码行为与独立scope沿用初审，其余原件由root完整保存。

本peer只审root owner外层。我是原72cf数学代码作者，不将其说成该数学包的第三方代码peer。新owner可进入root独立实际审定；本文件本身不提供scheduler证明、不填root批准或actual。

