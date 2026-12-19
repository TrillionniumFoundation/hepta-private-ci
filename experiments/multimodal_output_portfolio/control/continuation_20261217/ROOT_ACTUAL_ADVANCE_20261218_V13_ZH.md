# ROOT 实际推进 V13：连续分配器云端结果、39 包恢复与真实媒体前置

本次继续执行同一研究任务，实际修改和原件沿研究分支发布。旧失败、未观测成本与尚未证明的范围保留；本页不是全仓语义审计完成或所有 blocker 闭合声明。

## 1. 已实际完成的连续分配器

固定源码 2c5f31352cd41f81212be0cc01a1e033bdf4736b、SHA256 32381b505aeacc36776ce318f1747bfea8d311e80bc78a17fd10e4a273bad0af，经普通 hepta-compute 的 qiqian/Colab CPU plan→execute→collect 运行。
业务请求 ndu-continuous-signed-inner-colab-20261218-v2；intent 81111662201e1c81de5b5e0ff4c917d21f15e5cf5504598fca8120aa3090df58。实际云端任务 4314fa21-d513-4ebf-b732-1251b6509d78，源码和保留 core 全字与冻结输入一致。

已正常 COLLECTED，并确认释放本次拥有的 kernel/runtime。24 科学文件和 2 日志共 80,184 B 全部通过正常 H 原字接收、逐件 SHA 核对并保存 Git；完整接收索引见 continuous_signed_colab_v2/actual/ROOT_RECEPTION.json。
8 个预固定解析案例全部得到有效全局区间并达到 tol=1/256；第 9 个预到期案例保留可行 q=(1,0,0,0)、[L,U]=[0,8] 和 shared_deadline，明确 tolerance_met=false。12 个非法域输入均拒绝。
实际 worker 报告 898 项检查、132 次迭代、17 个节点尝试、417 次平方根、144 次独立高精度参考根和 5236 工作计数。该报告不是对全部可输入参数的实验穷举。
pre-final-report 快照 CPU 为 0.17124699999999998 秒、wall 为 0.21095128100000693 秒、RSS 为 109461504 B；它不包括云端分配、SSH、取件、最终报告或其它历史任务成本，也不是与训练/其它算法同任务的性能比较。
本结果只支持四维以内的冻结有理内层问题；没有据此宣布真实 critic、全局 NDU、梯度、HIA 或全模态模型已验收。

v1 的 argv 包装失败保留。v2 第一收件管理身份 1a28c9fd5c2-774e-75e3 曾 launch_unknown 且原目录未可观察；正常 process_retire_unobserved 在原 launch lock 下确认 future_original_launch_fenced=true，其历史执行与成本仍 unknown。
随后普通 inspect 同一科学请求确认 REMOTE_TERMINAL，再用同一 collect argv/预算通过已冻结的新管理身份 1a28ca40209-774e-7616 完成收件。没有再次执行科学 payload；旧原件未回写。

## 2. 39 包科学环境实际恢复

新 normal job 1a28ca1ecf6-774e-75fe，digest 70e70716be0e8275d75c5f0da57d2836ba68387f85cf365d0d2b6bce6d3a60c7，实际 succeeded/exit0、timed_out=false、完整 durable stdout 39511 B，stderr 0。
完整 receipt Git 4ae898899957351b8d1c5a7c6bc6327284893d27，SHA256 fd1e36104ecefa9db590f818dea6e46dd0d4d2ea16f0100551c64ece14fa59c6；正常终态 ac69f0d6a2663d01be6fbb2192a3686da6b83d4b。

原 62 片、第二次 24 范围和 19 whole 副本在新 GET 前经过实际全量校验；新 10 请求写入 59,617,985 B。最终 39 wheel 共 289,775,794 B，全文件 SHA、元数据、离线安装、pip check、解释器布局、安装 RECORD 和冻结 runtime_lock 均由原冻结门检查。
6 个子命令全部 exit0、无 timeout、group_absent=true；下载 112.16646700678393 秒，父 wall 162.96171820303425 秒，aggregate CPU 49.111935 秒。原两次超时仍独立记账，未落记录的历史网络成本仍 null。
原安装检查报告核了 21139 个 RECORD 文件、1050840137 B。ROOT 已完整收到安装摘要、两份 pip install 原报告、39 whole 组装账、runtime_lock、六个命令记录与关键日志，并独立对齐全部 39 版本、file URL、whole SHA。
源于 pip URL 的 +→%2B 导致 ROOT 初次纯数据比较拒绝；现按冻结 filename 的精确 URI 编码校验，版本与文件哈希没有放宽，未因此运行任何新安装。

当前 evidence 清单共 218 项、5,983,886 B（不含最终 receipt）；本提交的实际接收集合与清单分开保存。尚未把完整 installed_files.jsonl 及所有 RECORD 原文收齐，因此不把 manifest 行数冒称 ROOT 已收齐所有文件。未测试模型导入/ABI 的事实保留。

## 3. 已启动的下一真实阶段

P 的 11 份冻结源码/元数据已通过正常 create-only 放置及完整读回。P 源、shim 和 binding 未修改；新环境准入见 epic16_p_staging_v4/actual/NEW_ENVIRONMENT_ADMISSION.json。
普通 H 已实际启动 P job 1a28cab7734-774e-765c，digest cf9de1a1e075f64362033d69d373ebd3d628fb662b75a5ffe0890e84bc633000，600 秒、4 GiB、CPU100/nice5。
它将验证并转换 16 个真实自然媒体 packet；本页制作时尚未收取 P 终态。E64 和训练仍以实际 P/E 产物为前置，不填成功。

## 4. 工程门与证明

Fleet fixture 修复已在 5fb0eb7c 推送，生产逻辑未改变。新完整三 crate 工程门在 4fc5685d 推送并产生 run 50445407677/job 155651204264；最近观察为 queued，未声明测试通过。
新门绑定修复源 5fb0eb7c、42 必要叶及完整 Neuron/NDU/Agentd suites，保留旧 814 项中 26 失败和 nextest 的另外 6 skip。
全局残差组合正文与接口已完成独立数学审阅，后续单独发布其最终原件。实际数值区间、统一残差、模型偏差、STOP/失败边界与策略类差距是不同义务；局部 passed 不补齐缺失量。

HIA 正常原 artifact 身份仍没有可用的成功产物；本提交未重放未知 artifact、编译或声称 native 完成。持续下一步为 P→E→有限树联合 NDU 训练和新三库实际结果核验。
