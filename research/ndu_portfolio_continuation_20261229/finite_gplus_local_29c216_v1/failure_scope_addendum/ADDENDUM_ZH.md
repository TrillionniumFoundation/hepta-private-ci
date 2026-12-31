# 497e 已成功八图实际的失败路径与元数据类型范围勘误

## 结论

旧八图实际及其原始成功结果保持不变。本补充只收紧冻结源中三个过宽的普适声明：总写入帽对失败残片的覆盖、saved 元数据严格类型、构造失败路径是否保持原关闭截止。未修改旧源、旧输入、旧实际、旧 peer，未重跑数学或 reader。

固定源为 finite_local_497e/source_final，SOURCE_MANIFEST.json 为 3430 B，SHA256 497e901fd84d8e88e6b33de6b37735aa7038870c77b8efe90df324f9cc3186e3。本次逐字读取的 affected files：

| 文件 | 字节 | SHA256 |
|---|---:|---|
| bounded_runtime.py | 12766 | b90aedf3596d82ed11f2a747e2c29106fa1238d09504a278e7ed17f4a833ea80 |
| READ_SAVED.py | 15343 | 00154967a2ed73b32fd5517c793888ea4fa7feebe41a741049243857696ce878 |
| EXECUTION_CONTRACT.json | 9833 | d823e3369ef650d82f8c56c92743b53b67b78ac7639ae2b0225ce6476dfa046d |
| LOCAL_PROFILE_ZH.md | 6207 | cc7973164f145e5e3c1ac2eaed6c94fae82edd8efb346915f8a487ff2fa0897b |

这些是原父件，不是根据 Q4 草稿反推的副本。Q4 继承了相同控制模式；其新的修改必须在新身份内完成，不能覆盖父件。

## P497-L01：80 MiB 是成功累计门，不是完整失败残片的不可退款总帽

bounded_runtime.py::Runtime.emit 第170行检查 self.total+len(raw)，第172—181行创建、写入、fsync、回读，直到第182—183行才登记成功文件和累计字节。若文件已写入而 fsync 或回读失败，目录中完整或部分原件仍占空间，却没有计入 self.total/self.written。Runtime.fail 第237—243行仍可尝试写两份关闭原件。

所以 EXECUTION_CONTRACT 的 total_written_bytes_cap=83886080 与 LOCAL_PROFILE §4 的“总写<=80MiB”，不能理解成涵盖一切失败写入的严格非退款上界。一个静态路径例是：成功累计为 cap−3MiB，下一份3MiB原件已写满但回读失败；计数尚未增加，关闭错误文件还会按旧计数准入。无需发生删文件、重试或数学错误，就已存在计费遗漏。

这不否定成功路径对每个文件3MiB及最终输出总量的核验。后继须在 O_EXCL/首字节前保留不可退款的字节和文件槽，成功 manifest 统计与保留额度分账；不能因回读失败退回额度。新 Q4 的512MiB帽也不能继承这个旧模式的完整失败上界。

## P497-L02：部分保存关系使用普通 Python ==，未排除 bool/int 同值替换

READ_SAVED.py 的具体位置：

- 第99行 before==after；第100—105行只严格检查 before 的 token。把 after 某一 token[5] 的整数1换成 true，普通相等仍可通过，after 未再次作整数类型核。
- 第129行 pin(raw)==evidence['pin']；空 stderr 的 bytes=0 可被 false 同值替换。
- 第133行 parsed(stdout)==receipt；stdout 的 passed 或 external_exit_and_full_logs_required 可从 true 换成整数1，普通 dict 相等仍通过。

这些都是 verifier 对畸形保存输入的严格类型缺口。它们不是数学 q/值/区间的计算错误，也不是已发生的伪造或实际失败。精确 SHA 与 root 真实来源仍是重要门，但不能把它们等同于每一个 JSON 字段的严格类型验证。后继应使用已有递归类型相等或显式 pin/token schema，并让两侧 source snapshots 都经过类型检查。

## P497-L03：构造失败的一秒 fallback 不等于原截止不延长

bounded_runtime.py::dispatch 第252行只有 Runtime 构造成功后才赋值；构造异常时 runtime 仍为 None。第259—265行安装硬退出并无条件 setitimer(1.0)，没有保留原 Clock 的绝对截止。

一般异常很早发生时，一秒是更紧的限制；但若 work alarm 已先启动 close，构造的异常展开或文件关闭耗掉接近整个保全时间，重新设置一秒可能晚于原本不足一秒的剩余期限。因此不能普遍声称该构造失败分支也“绝不延长首次 close / 内部180秒”。

正常 Runtime.finish/fail 使用现有 Clock.begin_close 的 min 截止链，此处没有发现同样的续时；真实外部 timeout210s/kill-after5s 也是另一层限制，不应冒充内部原180秒精确不续时。新后继应由 dispatch 持有同一 Clock，构造失败继续沿该截止关闭；到期即退出，不能重新开始一秒。

## 既有成功实际为何保留

本次只读核对原 producer_v1/reader_v1 的现存元数据，没有导入或调用任何数学/项目函数：

| 角色 | 完整目录文件数 | 实际文件字节和 | PROCESS.elapsed_ns |
|---|---:|---:|---:|
| producer_v1 | 62 | 2602677 | 1577885768 |
| reader_v1 | 43 | 570584 | 1799780559 |

两者实际目录均低于原80MiB，PROCESS为COMPLETE、preservation_errors为空、RECEIPT.passed是真正bool true，没有 ERROR.original.txt/FAILURE_PROCESS.json。完整 source before/after 在独立按类型比较下相同，所有 token 成员都是整数。原 reader root review 的 stderr bytes 是整数0，原完整 stdout receipt 与 producer receipt 按类型完全相同。这些检查只确认现存成功原件没有上述类型替换，也没有走失败保存路径。

故保留原实际的八图、81个完整 own 策略、16个具体非 no-op 拒绝，以及原 root/peer 的相应有限数学结论。**不把旧成功改成失败；也不把这次成功当作全部失败路径或对任意畸形元数据的资格。**

## 对后继审阅的限制

本勘误给出必须与旧成功结论一起传播的范围。Q4 或其他新载体若复用原控制，应显式修复，重新冻结源及元数据并独立审查；不能靠父 actual 继承这三个未具备的性质。本文没有批准运行新任务，没有制作旧实际的替代源或替代结果。

完整父源、两份资源文稿、只读工具原件与本次 metadata-only 检查输出均随包保存。Git API 正限流，本包只在本地保存，没有 Git create/fetch/tree/ref 动作。
