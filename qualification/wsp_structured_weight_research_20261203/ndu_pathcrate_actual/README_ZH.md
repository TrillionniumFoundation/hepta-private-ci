# NDU 类型化证书 pathcrate：实际原生集成通过

这次闭合的是库接入与固定算术回归：原 `certificate.rs` c6c1cc94…、原八方法案例 ee30de9b… 的字节保持不变，加入 std-only `hepta-ndu-q32-certificate` pathcrate，并由 native 库重导出四个接口。基底是已固定的 171c983f / PR304、313 源栈，不把它称为当前 main 或完整 Runtime 合并资格。

## 唯一实际执行

AI395 原 job `1a23b1ea199-e37d-38b1` 完整成功；无重试、无失败后换版本。最终 owner SHA b30b58b4added6170e0307d52aa63ee1701c0e0f01abc248e1eacc6e25e73181；协议 aadf50279cb1f12d0a3038ba5b111d6d0cb51787d222577ebcd860183a7dff27。RESULT 的完整原 SHA 为 c53c8ff208c56a784d934965ecf7e77e4a3c7dbf49998c3dac0fb00a3af8e5cd。

两条命令严格按预注册执行。第一条 pathcrate 单元测试包含原八方法、25 次 verifier 调用、11 个结构有效报告（部分数学证书本身为失败结果）和 14 次类型化拒绝；7 次 Q32 helper 与3次溢出 helper 也包含在原案例中。新实际日志的完整153,948字节 trace 与原合格 trace 的 SHA b68c00be107ec15534ef051f99273c4d5eceb56b0caa1dc3ae54a10b5d65e42b 逐字一致。第二条 native API 测试只做四个函数指针的类型/路径编译检查，0 次 verifier 调用。两条命令各1个测试，均无跳过或过滤。

第一条等待完整命令族 CPU1.282527秒、第二条38.573001秒。owner末尾持久化之后的观察为总CPU40.131447秒、入口墙钟42.6195455859秒，均在60/100门内；实际完整 owner+已等待子进程计费，不使用RUSAGE_CHILDREN绝对0作门。无遗留后代、无未等待成本、无部分输出。最终 RESULT=PASS、stdout=PASS、外层 exit0 三者均核对。源码、工具链完整字节前后核验及ZIP关闭/fsync/逐成员读回都在该计费中；最后观测之后的极小stdout/退出尾部不伪称被自包含计量。

完整实际153成员包含原输入、协议、源码、完整日志与两份ELF，大小1,360,584字节，SHA848235880c481e2c4c9e7a38dd54f846a2fa27379d1aeb69b502c70c28fc3643。这里的安全发布子集保留实际源、协议、原RESULT、完整测试日志和依赖身份，省略ELF；完整包另行保存。

## 依赖与基础设施记录

历史共享cache实际缺21个archive，因此本次没有沿用“历史成功即当前完整”的假定。另一个已批准恢复任务从官方registry按原lock checksum恢复21包，加既有已验itoa，共22/22；该独立准备耗CPU0.162874秒、墙钟26.906519184秒、21个GET/2,171,806字节。该成本单列、未在本次重复下载。构建开始时将45个已验archive/index文件复制进新的私有Cargo home，逐字核验后正常离线extract；共享snapshot前后未变，不写其他owner的target。

源码恢复、缓存差异准备、最终冻结是独立metadata工作，分别保留0.125009、0.028990、0.056136 CPU秒的原收据范围；它们不是第二次资格执行。两次环境/传输中断没有被解释成“未执行”：先按原job核终态，再继续。数据包下载的一次只读transport错误保留了前18块，随后按同一immutable version读完剩余3块；未重跑测试。

## 明确的适用范围

报告仍仅为 `Unbound` 或 `OwnerSuppliedIdentitiesOnly`，这些名字不认证模型或外部law。四种类型化数值profile保持区别，不能将Q32证书和旧stored-F64研究图直接互换。本轮没有真实checkpoint、神经前向、Q147求解、训练或新的policy DP；没有MCP/CLI权限扩展或生产部署。也没有运行整个native测试集合或完整Runtime。它证明固定源、固定工具链与这两个集成测试下的真实接入，不证明收益泛化或已连接ACT经济目标。
