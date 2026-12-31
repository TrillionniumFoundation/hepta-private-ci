# 四批物理先验的完整运行时多重集修订 v3

本修订只改变科学 worker 的运行时身份校验；原 23 源清单中的其余 22 个文件逐字节保持 v2，owner 回执模块、监督器生命周期、原 B 和数学合同均未修改。四个原请求键仍未派发。新的 expected_runtime 是预声明的比较目标，不是下一次 allocation 的许可或观测事实。

## 实际发现及修复

已完成并正常采集的独立 Colab metadata-v2 返回 Python 3.13.18，完整版本串为 3.13.18 (main, Oct 26 2026, 15:28:15) [GCC 13.3.0]，实现 CPython。原始 RUNTIME_METADATA.json 为 47402 字节，SHA256 为 3b4d4693aa5e7d5edf2ec0d006f48cd104ed04b6d167504a84fe4401ac10f7bd。它包含 653 条 distribution 记录、642 个规范化名称、10 个重复名称组和 11 条额外记录。distro 的 1.9.0 出现两次；cryptography 的 41.0.7 出现两次，另有 51.0.1 一条。同名同版和同名异版都必须保留，不能用 dict 或 set 去重。

新 worker 把每条 name 按 [-_.]+ -> - 和小写规范化，按 (name,version) 排序，保留全部重复次数；同时验证完整列表、653 计数、规范 JSON SHA 和重复组。该列表 SHA256 为 095cfb8ca500a84386d7da402ed7ae915f247d2cb4008352705302542665c834。输入记录顺序不影响比较；每个 tuple 的重复次数影响比较。

Python patch、完整版本串及实现名称分别相等；numpy 和 threadpoolctl 的 metadata 版本单独核对，且要求其在完整列表中各恰好一条，版本分别为 2.4.6、3.8.0。随后真实科学 worker 导入两模块，并在读取 B 或调用数学函数前验证实际 __version__。已取得的 metadata 请求没有实际导入 NumPy；不能把元数据版本当作实际导入版本已合格。

原正常 producer 已在源前限制线程环境并设置 offline 变量，本修订不新增同义环境补丁。继承 NOFILE hard limit 64，监督器仍是 64，不尝试提高到 128。

## 一次有限资格及实际范围

qualify_runtime_multiset.py、run_runtime_once.py 和 4003 字节协议冻结后，在正常 HeptaRuntime ROG 运行一次：外层 wall 15 秒、MemoryMax 256 MiB、CPUQuota100、nice15；子进程 CPU5/6 秒、AS128 MiB、wall10 秒、1 核。复用已审 PDEATHSIG、受控进程组清理、唯一 reap、外部协议 SHA、源与输入前后身份，不重写生命周期。

12 个案例由 2 个正例和 10 个拒绝例组成：真实 653 条及同名同版/异版重复；规范名与记录顺序；少一个完全相同 tuple；多一个完全相同 tuple；库存版本改变；required metadata 改变；两种实际 import 值分别不符；Python full 和 patch 不符；库存摘要损坏；重复组计数损坏。10 次 metadata 比较及 3 次 import 值比较，24 条事件均 fsync。全部通过。

这里的 import 值是比较函数的固定输入，并没有真的导入 numpy/threadpoolctl。资格宿主 Python 为 3.14.4，Colab 3.13.18 是被检查的原始元数据 fixture。该有限资格不等于在未来 Colab 环境执行了数学库。

真实 job 为 1a2ce141359-13a23-5e20，正常 H 与 OS child 均 exit0、无超时、唯一 reap、输出 durable complete。RESULT.json 2737 字节，SHA256 77a9e795982d03712dfb747071169f46aa8a8ab3734af8fd66838e2c9f8272a5；ledger 8374 字节，SHA256 f771353be772ed786677b6de8054ffcc8c4e2f222b309e70b85333b70107585b。入口 CPU 0.032285773 秒、wall 0.068578525 秒，OS child CPU 0.083596 秒，监督器作用域 wall 0.130141834 秒。没有 Gram、SVD、模型、原 owner15 或原数学资格重跑。

完整 22 成员私有原档为 PFT_Complete_Runtime_Multiset_Qualification_20261231_R1.private.zip，52076 字节，SHA256 f39b750cdb9572acb888e5715fe95852d140756f73a8559a5997b1cff41b4251，已存 Library。

## 四批最终冻结和外部准入

冻结顺序保持 source archive -> protocol -> normal private manifest -> entry。protocol 不含自身 SHA 或未来 allocation 真值；entry 固定协议和 manifest 摘要；实际 input/resource owner 回执给出新 job/payload/kernel/session/PID 身份。原 owner 模块 SHA256 1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9 不变。

新源码归档 77229 字节，SHA256 443f7a2cb520a0853b655aba60382f7eedce64a6005f53d5a15be08d00995c24，仍为 23 源加 manifest。四协议约 41 KiB，每批 5 个平坦私有输入，合计 1548245、1544210、1548230、1544195 字节；每文件 <4 MiB、每批总量 <8 MiB。Task-Owned 是已完成正常请求原 manifest 的 license_name，未另造授权字段。

两父 512/256 行各一批，记录数 1680/840；每批完整 Work 为 114183056/57092680，四批 Gram 乘加总计 336774144，完整原 Work 总计 342551472。这是四个独立有限合同，不是单批 200M 已通过的标签。全部交叉块、原 N=1、原物理 prior 仅最后加入规则不变。

private manifest 的 B 字节身份来自原恢复 NPZ；准备包不重复携带 B，可从已经核对的原 ZIP 成员原样运输，禁止重新 SVD、量化或重建。正常 collector 必须取得 before link、完整 worker RESULT/cache/ledger、PROCESS_START/STATUS/日志，以及正常收尾后的 input/resource 回执和外部 terminal；内部 exit0 仍不足以宣告科学完成。旧两个 UNKNOWN 科学请求不重放。

physical_distributed_workers=0 仅表示没有多运营商分布式执行，不抹去本次真实资格子进程。实际科学批次执行、四 cache 合并、source/cache 残差与效率测量仍独立登记；本修订不主张训练或部署成功。
