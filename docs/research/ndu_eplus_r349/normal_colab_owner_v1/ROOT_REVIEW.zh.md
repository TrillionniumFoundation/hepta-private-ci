# E+ 正常 Colab 路径：Root 源码复核与固定运行边界

源包 7fc69950bfe7217c92850b7c60d1af842a7edb69（3,567,761 字节，SHA256 037b053814eeb3592e29699f136c559f9af22f3cc4a34868ffc5129d062cfb2c）。Root 全文复核 launch、owner、process、archive、child、绑定接口与契约，69 个成员逐字校验；153 项来源/保留性检查通过。20 个原科学模块、37 个固定输入及 3 个原元数据逐字保留。这里记录源码准入，尚无本轮科学执行结果。

## 科学问题与固定菜单

本轮检验 E+ = E0 ∩ EI 下两棵根、三个动作的配对界能否收紧。四批为 seed 39001/39002 × n 64/4096，共 8,320 个原样本；24 个预先固定 indicator 行与旧 288 行联合，双侧失效界为 624 exp(-10) < 624/20449 < 1/32。前提是各批条件于冻结 critic 的行内 iid，且共享同一未知 p。该结论不从旧 E0 单独推出，也不把 n=64 当成新独立大样本。

仅复用 12 个 terminal hull / 24 个已保存 extremum，不回放旧 88 个求解。菜单固定 32 个根 backup/inverse/point-root，每个 56 步，总计 1,792 步；全部 8 个根与负对照保留。V4 传播上限 64，isqrt 单次步上限 128；统一 Work 上限 2,000,000，整数位数上限 4,096。界全部冻结后才读取真实律诊断；不依据结果修改菜单，不自动采用策略。

## 正常执行与资源

新任务 ndu-r349-eplus-colab-282018-v1 绑定 Colab qiqian；不触碰 tomas 原 R353 状态未知任务。采用现有 private-ml-cpu600-as16g-art96m-v1 正常 profile，沿 plan → execute → inspect/collect 流程。新 runtime 实际 CPython 至少 3.11，解释器映像在入口与出口读回；不声称与旧本地 Python 版本一致。

外层正常 LAUNCH 加一个显式同解释器 -I -S -B child，child 与父同进程组，不再创建子任务。自共同启动点计 science 90 秒、finalize 110 秒、alarm 118 秒。每进程 AS 1 GiB、CPU soft/hard 110/115 秒，不能把两个进程合称总共 1 GiB 或 110 秒。正常云 wrapper 保持 CPU600 / AS16GiB profile。父子显式读预算 160 MiB、写 32 MiB；每个子日志 1 MiB；archive 小于 4 MiB、展开上限 32 MiB，成功应有 119 个固定成员。真实执行后的全量收集需独立验证 gzip、成员名称/内容、至少 1,024 字节零 tar 结束块，以及 archive 外最终 ARCHIVE_RESULT。

## 传输与发布边界

ROG 上仅 stage 三个文件到独占 /home/qian-qi/ndu-r349-eplus-colab-282018-v1，create-only、O_NOFOLLOW、每个文件 fsync 与整文件原字回读，目录 fsync。stdin 是完整声明的 gzip/base64 传输，不执行 payload；解压上限 4 MiB，先核对压缩体与声明 pin。原声明 2,961,485 字节 / 213e6fadb4283133e64ecfa80414492691d8ac7661539f3a3c23bcebe29d57dc。stager 5,811 字节 / 81edfa52a44e7a8bcb2f5bbb06fd591d24e01bdda8fd23f2b226bf090a979118。H 请求 60 秒、CPUQuota 100%、MemoryMax 512 MiB、nice 15，stdin 903,987 字节，未超过 1 MiB。

stage 完成后再读取三文件不可变版本及 SHA，核对完整回读与 manifest；normal plan 必须绑定精确 launcher、manifest、私有输入和 profile，才允许单次 execute。退出码 0 只证明该层命令完成；必须分别保留 provider 状态、科学结果、完整原始日志和文件回读。源码作者的静态检查以及 Root 153 项检查均不计作实验。所有结果包括失败/负值均保留。
