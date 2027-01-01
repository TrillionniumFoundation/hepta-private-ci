# Dec9 current-source 数值对照：实际 Colab 环境，单次正常公共合同

## 1. 目标与来源

本任务复用 FabSchmeiss/FromDiagnosisToRepair 固定提交 76a4b00513e4d1abb55794efd6617ce3dbd22168 的原计算函数 AST，比较三个 seed（1001、2002、3003）各自 BASE、BIAS、US1 的固定直接修复与 Adam 菜单。缺失的 review_followup/panel.py、config.json、selfcheck.py 没有重建。本包是明确的新 current-source adapter，不是作者历史 panel 的逐位复现，不训练原 BASE/US1 checkpoint，不宣称 Hepta、交易或 NDU 改进。

原 ROG900秒方案完整保留且未执行。本包另立唯一 key wsp-bd719729-dec9-current-source-colab-once-v1，使用正常 hepta-compute、qiqian、Colab CPU、显式 public-ml-600s-work1g-art32m-v1。此前环境-only metadata 的 legacy 默认合同不复用为科学合同。

## 2. 已观察的新环境与实际再次核验

唯一前置 Colab metadata 原件 CLOUD_METADATA.json 为 34,803B/SHA256 6cdabee6282e3f96eae5f573032fcd38ce4ac8dd400ff3919fee7bbe9187a332。它观察 Python3.13.18、/usr/bin/python3、Torch2.14.1+cpu、NumPy2.4.6、SciPy1.16.3、Torchvision0.29.1+cpu，2个可见CPU，原数值模块未导入。该 owned allocation 已正常 COLLECTED/released，不能认为后续 allocation 自动等价。

新任务在任何模型调用前实读并核同一解释器 ELF 与12份 METADATA/RECORD/WHEEL原字、版本、平台和可见CPU[0,1]。由固定 Torch/NumPy RECORD 的明确规则导出所有对应包及 .libs 中 .py 和 .so/.so.* 项，并逐个核 SHA/长度；记录被排除的其他 RECORD 项。另冻结当前父进程已加载标准库文件。它不是完整系统或每个间接依赖的全域认证；不用旧92个ROG库身份冒充新环境。任何已绑定身份不符即失败，不安装、更换或降级库。

原 tensor/数值方法不变；节点装配器只改为新Torch版本及新模块namespace。诊断/解析生成使用原2线程，Adam与指标使用原4线程；在2个可见CPU上有明确的线程超额调度，不把它写成4个真实CPU。子进程固定CPU亲和[0,1]。物理cgroup CPU/内存上限在前置metadata中未读到，因此不声称物理2GiB硬限制；使用8GiB进程虚拟地址硬限、CPU限和实际RSS≤2GiB成功门。父进程512MiB AS，CPU20/21秒（fork前保留子进程所需硬限）。这不修改 provider 的正式资源profile。

## 3. 公共输入与下载边界

29个官方 Git 文件（11份源码/说明、9个checkpoint、9份训练元数据）均固定到原提交和原SHA。4份官方 MNIST gzip 从固定 ossci S3 HTTPS URL各请求一次，禁止redirect/自动retry/其他URL；只以预注册原始IDX的完整bytes/SHA接受。压缩传输本身的SHA在本次记录，不冒称先前归档SHA。33请求总传输上限20,000,000B，逐次intent/return fsync。所有源与数据均公共，未包含Pocket权重、业务行、凭据或Library私有内容。

raw IDX共54,950,048B；只有byte-level解压与散列允许在前置阶段执行。repair200、validation5979、未使用train53821、test10000，沿原split manifest与原uint8→float()/255表达式，不normalize/augment。作者原prepare.train已用同validation选最佳epoch，所以validation不是新留出集。

## 4. 固定算法、调用与测试隔离

每case 36槽：原state1、bias1、all/localized解析各8、all/localized Adam各9。共324槽，不自适应去重。margin3、ridge_factor1、pinv_rtol1e-5、strengths .25/.5/.75/1，localized row只由repair recall诊断，不读fault row作选择。原有效写集和baseline满强度字节等价门保留。

18个原Adam完整1000epoch轨迹，lr .001、batch50、原private generator种子20261118；每case adapter torch.manual_seed(42)。72,000次训练head forward/backward/optimizer step由已返回18,000原epoch yields与固定4batch控制流推定，不伪装每内部调用独立测量。失败的未返回epoch工作为UNKNOWN，不记零。9 checkpoint解码、18solve+18pinv同样分清直接计数与源推定；模型构造的额外初始化随机抽样数量未知，不能称RNG0。

每槽调用原metrics：324 repair、324 validation、324 test，总972；5508原指标batch、保存972个u1预测向量共5,241,996B。非修改性hook只增加5508有限值/argmax检查，不增加模型forward。原metrics输出与hook整数confusion比较，事后独立saved-data审计另行进行。

全部9case的324个head、validation结果与9份选择必须先fsync到 GLOBAL_SELECTION_SEAL，才解码test IDX及labels。test只报告固定全部提案和先前选择，不能据test选winner/调参/早停。BASE/BIAS/US1在同seed内并非独立样本，只有三个paired源seed。

## 5. 单次生命周期与600秒上限

provider正式wall600秒、公开产物32MiB、工作文件1GiB、源262144 UTF8字节。完整脚本成功590秒、最终硬清理594秒；前置下载/来源/环境核验合计成功90秒。之后同一父进程导入新supervisor（不另起owner进程），科学owner成功480秒、硬清理484秒。最多一个科学child，没有额外metadata子进程，没有自动重试。90+484+剩余final export在590/594总截止内，外部provider600秒覆盖Python启动与失控情况。

子进程CPU960/961秒、AS8GiB、两CPU亲和；父CPU20/21秒。RLIMIT_CPU为各进程绝对生命周期CPU，不是墙钟。成功必须完整324槽/72000步以及输入前后原字复核；到期不能缩短菜单冒完整成功。

SIGALRM/SIGXCPU异常处理；Popen与PID登记临界段屏蔽两信号，worker装好handler后解除继承mask。父保留WNOWAIT leader到PGID最终KILL后再direct wait回收；收尾受同一绝对截止。未知/失败保留旧目录与计数前缀，不重放任何旧UNKNOWN。仅清理本次owned进程组与正常router分配。

## 6. 审查与授权接口

源码包包括自身SOURCE_FREEZE的原字；独审必须用 schema hepta.diagnosis-repair.colab-current-source-review.v1，同时绑定source_freeze_sha256、fixed_inputs_sha256、cloud_metadata_sha256、execution_id，且review_pass/scientific_execution_admitted为true。Root单独 hepta.diagnosis-repair.colab-root-admission.v1 绑定同源和独审SHA、固定RESOURCE、9case、72000步、production false。

这份源交付只提供false模板，不自签许可。最终renderer只有拿到两份原字true文件才创建final_submission.py；它把原冻结入口加唯一submission_main调用，所有科学函数保持原字。正常router Plan再次冻结最终script SHA；Root独占plan/execute。动态INPUT_FREEZE是同次已授权前置实读记录，由独审的精确固定输入/已观察环境合同控制；它不是伪造的外部独审。

## 7. 耐久结果与成本口径

科学owner保存原结果、全部head/预测、逐阶段事件和输入前后hash；原完整科学ZIP带所有公共原raw输入与源。最终DEC9_CURRENT_SOURCE_COMPLETE.zip再包含owner终态、下载/前置/授权原件，并逐成员CRC/SHA读回。最终ZIP≤31MiB，另保留summary≤1MiB，两个正式产物合计≤32MiB；整task所有文件（包括最终日志/manifest/terminal、外置export ZIP与summary）≤1GiB，科学output树≤128MiB；log最终每份≤1MiB。失败保留已落原字；若有部分/未知科学工作，明确报告而不补跑。

独立DEC9_CLOUD_SUMMARY.json保存真实最终退出与prefix。任务从submission_main到最终summary fsync的连续区间有测量；provider启动、allocate/bind、collect/release须用外部normal route回执单列。历史70.48秒下载前缀、原metadata .95秒与本次重叠计时不相加成总成本。end_to_end_workflow_total_s保持null，coverage=reported_measurements_only，未测项明确列出。

本包制作阶段只有源编写/文本散列/compile-only；没有公共输入下载、checkpoint/IDX解码、NumPy/Torch导入、模型forward、训练或新的云派发。
