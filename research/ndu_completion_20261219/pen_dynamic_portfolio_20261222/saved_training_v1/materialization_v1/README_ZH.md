# Dynamic saved-only 源码物化器

## 固定内容

本包只为正常发表 a86cd1270670708f8e2bcec50a0f4518cccfa32d、原 INDEX736be524ac0c51b17a0a9cb9b647625c0cffa861 的入口布置文件。22 件科学源共232409B、freeze cbf90b0437f49d683102614d6c08e59581e83590 原字不变；三个 ridge、拆分、HEADS、门、旧H1与QUALITY=false都不改。

父物化器73715cb94b17af0f07d998dfd78f150f7020c660已从normal c0cfaf9826bd5c74912ef6215fda3932e95581e6全文读回核同。本适配8hunk +82/−60，正反逐字一致；18个基础IO/错误函数原字。没有新Owner或训练框架。当前只有源码和静态字节检查，所有新H、编译及材料化结果仍null。

## 路径

已有根：/home/qian-qi/.cache/ndu-pen-pair-task-critic-282018167c22-v1，必须存在且普通、当前用户拥有。固定新成员：

| 对象 | 名称 | 门 |
|---|---|---|
| 源码目录 | dynamic_saved_source_v1 | 不存在；新建0700 |
| AUTH | AUTH_dynamic_saved_v1.json | 根下；O_EXCL/NOFOLLOW/0600 |
| 回执 | MATERIALIZATION_DYNAMIC_SAVED_v1.json | 根下；O_EXCL/NOFOLLOW/0600 |
| 科学输出 | dynamic_saved_run_v1 | 必须一直不存在；本程序不创建 |

旧根即时成员最多61个，首末核名称及完整metadata。只新增前三名称；不清空旧根、不递归读取旧子树、不碰数据/runtime/HEADS/UJI，不主张外部writer排他性。

## 先编译，后创建

原7cc4d86e L252仅一个尾U+0029，闭合all，need仍在后续行闭合。此前过早确认“双括号”的说法已撤回，Root按原字节独立确认。STATIC_REVIEW保留精确行/ASCII/更正；没有制造科学源修订。括号扫描不是Python语法证明。

真正编译准入由Root执行本程序时发生：先校验stdin全长/SHA、22原件、freeze、原AUTH模板与approved AUTH，然后按固定顺序逐件内置compile(raw,name,"exec",dont_inherit=True,optimize=0)。15份共188356B；逐件记录started/returned，finally释放module code引用。全部15返回后才打开根并mkdir/write。

只编译不exec、不import候选、不写pyc，模块顶层和函数体不运行；科学8例/训练/模型皆0。编译错误或超时保留首错和前缀，首次创建前失败；root fd尚未打开时没有失败文件，原stdout保留报告。此编译门不替代科学或数值资格。

## 已绑定的单次请求

CONFIG.json 已嵌入22全原件、原AUTH模板及Root真正批准的3850B AUTH。批准源为e831a47684876688d7758e595902b78f3a0ef390，AUTH blob66d52f6104a48aa9a635025b6cf53e032431e3ee，SHA401db7f9dff76c5788213d2fa2662411a3799bb0485d3620f2e3fd5a1df29a15。已正常全文读取，并独立确认只改变approved/source_publication两个语义字段。

CONFIG.source_publication固定a86cd1270670708f8e2bcec50a0f4518cccfa32d，approval_publication固定上述e831提交。CONFIG中的materialization_approved=true是供Root最终审定后派发的请求值，不是声称Root已审本包或材料化已经发生。REQUEST.json已嵌入完整源码、完整stdin、十进制长度260035和SHA600d153e3b72e142f595850ab5e0d034d1061c0b3265d8241a80a9a49912a8a2；不需要再替换占位参数。只有Root可以实际派发。

直接/usr/bin/python3.14 -I -S -B -c，无shell/stdin文件/transport目录。解释器期待pin继承原请求，Root绑定实际使用身份。唯一key：ndu-pen-dynamic-saved-source-materialize-282018167c22-v1；未知或部分完成不能自动重试/换key复写。科学AUTH其他键和值逐规范JSON精确比较，数值1不能冒true。

## 读写和失败

持有逐级NOFOLLOW dirfd、固定单级名称。23 payload逐件write→fsync→close→全读pin/metadata；核源码名称集合和目录fsync；再全读23件，与首次pin/metadata相等。核旧即时根成员不变及根路径绑定，fsync root/parent，再关闭源码/祖先。

之后create-only写receipt、全读、fsync、最终根库存核查并关闭剩余fd。最早异常不会被收尾覆盖，保留WRITE_PREFIX每次opened/written_bytes/synced/complete和完整cleanup列表。无删除/覆盖/rollback。

receipt后仍有末次库存与close门。早先receipt.complete=true不能替代最终summary、H0/complete/durable/terminal与双EOF；晚期错误必须失败。硬终止仅有已实际送达/持久化前缀，不能保证完整末尾报告。

## 预算

| 项目 | 限额或完整返回读正常上界 |
|---|---:|
| H / 工作检查 / 收尾检查 | 60 / 30 / 50秒 |
| H MemoryMax / CPUQuota | 256MiB / 100% |
| CONFIG / AUTH / receipt | 384 / 16 / 64KiB |
| 显式读请求 / read calls | 1MiB /4096 |
| 文件写 / write calls | 512KiB /4096 |
| 显式open / metadata / fsync | 128 /1024 /128 |
| 目录返回项 | 512 |
| 正常完整返回读取 | ≤956386B /95calls |
| 正常文件写入 | ≤314329B /24calls |
| 正常显式open / fsync | 77 /28 |

本固定CONFIG为260035B、AUTH3850B，receipt≤65536B时，请求读取≤798137B、文件写≤301795B。上述956386/314329仍保留为所有允许格式的通用上界。

C/A/R为实际CONFIG/AUTH/receipt长度，读请求=C+1+2(232409+A)+46+R+1；文件写=232409+A+R。任意短读仍逐请求计费，达到共享帽停止；AUTH由父64KiB收紧16KiB，其他原帽不扩。

77只是显式os.open，另有4个scandir上下文；Python启动/编译器和内核内部IO不是已计物理总价。MemoryMax是请求上限而非已测RSS；逐件释放code引用也不证明分配器峰值。30/50是检查deadline，不中断单个阻塞调用；原H60是外部终止边界。详见BUDGET。

材料化成功仅许可Root随后独立启动原saved runner，不表示8例、训练或calibration通过，不表示动态策略收益。全部新实际结果仍待一次执行。
