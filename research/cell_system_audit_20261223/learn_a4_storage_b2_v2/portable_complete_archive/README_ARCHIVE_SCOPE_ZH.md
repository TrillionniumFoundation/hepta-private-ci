# Portable B2 原件完整范围封存

本包只封存已经完成的研究原件，不导入候选模块、不加载或执行 A2 ELF、不运行七案例、Reader、HIA、模型或正式数据。

明确范围：portable V2 清单 439f768a54c896725949f8ae176aa1fe21d2e1826d6977facf9b14193a004959 所列 83 个成员及该清单；原 portable 七案例资格目录下全部独立普通文件，包括 INPUT/BEGIN/OUTCOME、四个外门变异原件、错误 parent 原件、原 root receipt、GO 和结果；原 job 1a2a64d579b-d253-181e0 的 request.json、launch.json、started.json、child.json、exit.json；原 V9 parent 105,558 B / 660c74f40c422d3d75dcbe6a9eab03925880da22fdcbb72e919e3e3f8a58f6ad 的 ROG 同字节副本。

只读 collection 会核全部原始 bytes/SHA/Git blob/设备、inode、mode、nlink、size、mtime、ctime，拒绝符号链接、特殊文件或多硬链接；整棵 qualification 目录前后比对。每个压缩成员重新打开并逐字节比较，压缩归档不得超过 4 MiB。原件中的 Pocket/ROG 路径原样保留；仅归档 member name 使用明确前缀，不改内嵌原始路径。

完整性仅针对上述声明范围，不代表整台主机、整个 runtime 目录或原依赖图的文件系统快照；没有声称掉电原子快照。原始 ELF 以及被原 metadata 引用的其他未列字节不在本包，不能由其路径引用推断已收入归档。本包会包括收档脚本、输入、解释器身份原观测和原 job 权威状态原观测，收档自身终态在独立 h 回执中保留。

原实际七案例记录为 1 RETURN + 6 ValueError，来源为原 job；收档只核现有原件，新增资格与科学执行次数均为 0。各旧失败与历史成本字段保留原值。收档观察计时是工程留存费用，不覆盖或改写原科学/资格时间。
