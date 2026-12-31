# Pocket4 输入准备：实际探针与冻结恢复程序

工具链探针使用固定 83ae2f4f 源码，原 job 1a2cd414a3f-13a23-53bf 正式 succeeded/exit 0，stdout 1,395 B、stderr 0、完整且耐久。实际 Linux x86_64 / Python 3.14.4；Rust 与 Cargo 均 1.95.0，cargo、rustc、rust-std、clippy、rustfmt 均已安装。affinity=[1]，执行时磁盘可用 861,011,587,072 B；耗时 5.266442121996079 s。没有安装工具链、编译或运行测试。nextest 的 pocket4 可执行兼容性尚待冻结资格入口的版本门，不能从存档 SHA alone 宣称实际执行已通过。

ROG 打包使用同一 83ae2f4f 中的 bundle_observer_source.py，原 job 1a2cd417c6a-13a23-53c2 正式 succeeded/exit 0。源码前后均为精确 922 普通文件、25,775,925 B，逐字身份相同。压缩包 3,964,926 B，SHA-256 1e5b0ea3f0e6e6dae272b3b9bda4c1ae5ab11af32f2d4e9a035e1cbd29d58243；耗时 0.6395047749974765 s。原失败 RAW6 收据保持 accepted=false，仅以其固定身份确定已保存源码，未把依赖下载失败改写为成功。

restore_observer_inputs.py 是新宿主的输入恢复器，尚未执行。它先核完整压缩字节、原 RAW6 收据及公开清单，然后只接受精确 923 个普通 tar 成员（清单加 922 源文件），拒绝重复、额外、链接和路径逃逸。逐成员大小/SHA/Git blob 与执行位全部对照历史固定身份；只创建新 raw6_snapshot，不覆盖既有目录。恢复后再次核完整集合、源字节、模式、qualifier 及 nextest 归档。主限 60 s、外限 70 s、512 MiB/1 CPU，不启动编译或测试。静态 AST 通过；实际恢复结果将另行保留。

源归档只包含已固定 Git 源码与无账户路径的身份表。RAW6 原件保留原私有路径，通过受授权文件接口直接迁移，不放进公开源码压缩包。本次 provider 变动单列为 pocket4，不能把 ROG 历史准备与失败成本删去。ROG 的原 nextest 上传已正常 commit，并经 file_info 全文件 SHA 独立确认；pocket4 若传输则单独记账。

唯一资格仍使用原 e2830d13… qualifier 和 85e5b8e9… launcher，未改变科学、源码或测试集合。保持初始 6 GiB 空间、4 GiB cgroup 总内存、1 CPU、1800 s 含归档、1860 s 外限与两种 feature 的 18×2 固定函数。此提交只冻结迁移与保存准备结果，ROG/pocket4 资格启动数均为 0，新的唯一资格 key 尚未分配。原 HIA、依赖下载及旧 Colab UNKNOWN 全部分开保留，未重放、未部署服务。
