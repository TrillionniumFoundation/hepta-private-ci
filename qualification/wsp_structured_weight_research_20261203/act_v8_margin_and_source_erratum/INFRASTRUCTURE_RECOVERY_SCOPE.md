# ACT 既存字审计：一次明确的基础设施恢复 v2

原 v1 科学程序确已启动，随后 `/tmp` tmpfs 满盘。七个被观察到的输出文件都是0字节，没有 RESULT、完整child成本或owner成本。可观察的原exec返回为exit1，tool等待wall0.17797158秒；这个wall不是完整owner/child成本，未知CPU保持null，不能补0，不能把v1追认PASS。

原冻结源/输入在失败之前已持久，失败七个0字节文件和可观察tool返回转录另已完整保存。原失败协议、源、输入、0字节文件均不改。v2是明示的第二次基础设施恢复尝试，数学程序逐字相同，不把它当成新增科学发现，也不是秘密续跑原id。

v2改变仅限：新的独立工作盘目录/输出路径、数据字节的等值复制、owner存储预检与失败收据reserve、绑定原失败。全部五表示210行、两组RAW84规则谓词、候选身份、T、labels、source数学程序、数值预算与无新forward/softmax/fit条件不变。原每个科学输入的bytes/SHA都相同。

owner要求新输出目录实际解析到 `/workspace/scratch/20a6b66edb68/research_storage/` 下，实际st_dev与已观察工作盘及冻结值65040一致。用`statvfs.f_bavail*f_frsize`核当前可用空间≥2GiB；创建、写满、fsync并回读自己的1MiB非稀疏regular reserve，还检查`st_blocks*512>=1MiB`以及reserve后剩余空间仍≥2GiB。任一不满足则不启动科学child。

reserve保持到所有可能较大的输出验证、归档及哈希步骤之后。随后只删除这个owner本次创建的reserve，在计费快照前释放，为最终小成功/失败收据留出空间。reserve不是科学证据；不会删除或改写任何科学文件、他人文件或原失败输出。它不证明全系统以后绝不耗尽磁盘，也不能保护任意未知后代。

原child3CPU/10wall、combined5CPU/owner15wall保持；20wall紧急watchdog及3wall仅自己child清理保持。存储预检、reserve实际写入/回读/释放、完整输出验证及归档均计入新owner成本。若v2失败，完整保留且不继续自动重试。

这里的源码准备、文件迁移和打包是基础设施/准备工作；v2尚待静态审阅，不能称已执行或成功。
