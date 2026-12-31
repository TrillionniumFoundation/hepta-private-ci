# R8 单次 ROG 派发：完整 v3 输入，不改变科学源

本次只做传输和外层执行环境绑定。科学四文件及 manifest 保持 d728e466bc771a35de8da0e86398b5d7458e696b；runner 三文件保持 769660241db8c4fc19fcfb671104bb91f375f299，run_isolated.py 的 SHA256 为 dce750628364c1f627bc677ec2e1e77a892fc284b578760e5b8a9129444bffe0。八文件 Git blob 与 SHA/长度在 ROG 前后读取一致，只有 AST，没有导入科学模块。

完整输入为独立 v3 的 7,788,518 B 原始 JSON，SHA256 4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612，UUID e1e31f18-0265-4134-aec4-204203ba2d3a；1252节点不裁剪。原输入 acceptance=false 不等于损坏，R8 使用原全部节点并独立判断六门。

## 正式 provider 合同与授权

源准备时重新哈希现行 SDK 的四个模块，均与已发布合同审阅相同。公共 Colab profile 不接收外部数据引用，source 最大256KiB；private CPU600 的单件输入上限4MiB，完整 raw 超过该上限。不给原件拆件、压缩、隐藏下载或用 URL 绕过该合同。

Kaggle 的历史正式计划 NO_READY_ACCOUNT/401 原件单列引用，不将它说成当前凭据的新观察。根代理据上述输入合同及历史证据明确授权本次 ROG 回退；没有新的云科学提交。派发计划没有隐去这个依据差异。

## 实际准备与最小外层差异

源准备 H job 1a2cd368116-13a23-534c 已权威 succeeded/exit0。准备时实际观察 ext4、可用空间30,094,913,536 B，CPU0、AS128MiB、CPU15/20秒，耗时0.138490545秒；这是源/文件/合同哈希与AST成本，0科学调用。源目录：

/home/qian-qi/work/hcsn-audit-3c210f35677b/ctmc_signed_r8_source_v1

唯一科学输出目录由原 runner 独占创建，准备阶段尚未创建：

/home/qian-qi/work/hcsn-audit-3c210f35677b/hcsn-ctmc-signed-time-r8-20261231-v1

LAUNCH_WRAPPER.py 仅设置并读回CPU0、打印实际argv，再 exec 原Python解释器运行冻结wrapper。它不创建子科学进程、不导入/修改原科学源、不改变原预算。原wrapper启动时重新验证容量、路径、完整输入/源码身份，并在其原有资源/父亡/握手条件下创建唯一科学child。

H调用固定260秒外部监督、CPUQuota100%、MemoryMax1GiB、nice10。原wrapper的父AS软256MiB/硬640MiB、子AS软硬384MiB保持不变；父子软限之和640MiB，硬限之和1GiB。这些AS之和与H实际内存/cgroup限制不同，外部服务监督不算进两进程之和。科学180秒、包装240秒、6门和768通道中心均不变。

完整 argv、source/manifest SHA、原件引用与资源条件见 EXECUTION_PLAN.json。当前冻结记录仍是0科学；最后根审通过后才派发。任何 UNKNOWN 只恢复原请求身份，失败和未执行也归档；不能用退出0代替科学 acceptance。
