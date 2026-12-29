# 可见 F64 风险端点：32 组唯一纯资格执行器

本包只补实际运行/保全闭包。原 source_v1 的 11 个文件逐字复制，来源为 Git commit 3faad96b66aab8e4218662f07e3ac7f6f78f2690、manifest 5560aa6acc709481645ee7dd4ef59403336152104d723e8e7e6d384fd3cc50fd。没有修改风险公式、夹具、阈值、顺序或旧 HIA 50/28。仅在 root 完整发布本执行器、核原件并明确授权后才能启动一次。当前没有资格/模型/exp/SMT/native或银行/eval读取。

## 固定实际请求

owned work 为 /home/qian-qi/work/ndu-visible-f64-risk-endpoint-29c21622-20261226-v1。source_v1 是原 11 源；execution_v1 是本执行器。normal 入口 /usr/bin/python3.14 -I -S -B execution_v1/execute_once.py。实际 --commit 是 root 后续发布执行器的 commit，不是已有数学源的 commit。--executor-manifest 必须等于本包实际清单SHA。ROOT_ACTUAL_PUBLICATION.json的严格schema见模板；root写实际 commit/source/executor身份，并明确 all_source_bytes_verified=true 和 execution_authorized=true。模板中false和占位值不能启动。

唯一输出 first_qualification_v1、唯一normal key均已固定。输出已存在即拒绝；不得换名、换key、重试或重跑旧资格。保留HEPTA_RUNTIME_JOB_ID原值，拒绝其他HEPTA_*；不清理环境身份，不改owner/服务。实际CPython 3.14.4和可执行文件SHA从已成功元数据作业观察得到，每次入口仍重新核验，绝不把过去观察代替当次准入。

## 时限与资源

原协议不变：协作工作30s，child wait35s，outer自入口计45s，normal h60s；child CPU25/30s、AS256MiB、单CPU/nice15，normal512MiB。child文件RLIMIT_FSIZE64MiB限制单文件，不取代记录上限。每记录4MiB、记录总32MiB、最多1024，实际计划325；完整ZIP64MiB。初始free512MiB足够这一有界纯任务的源副本、32MiB记录、控制及64MiB归档并留余量，但不承诺任意外部并发下的剩余空间。

outer在复制/日志之后、Popen紧前重算绝对期限；只有一个新进程组，超时只终止自己的组并保留原状态。父进程I/O和OS调度并非硬实时可中断，45s是准入/等待accounting，不是任意文件系统停顿的绝对上界。child真实setrlimit后逐项getrlimit，实际affinity/nice、原job及前后身份保存在ADMISSION/EXECUTION。

## 原件与成功门

qualification_cases.run仅导入一次。外层先验证完整科学/执行器源清单并create-only复制，child再核同字节，环境/资源准入后才导入科学模块。每个原始记录都有固定全局sequence、完整typed Fraction/int/tuple结构；未用float代替有理数，没有pickle。每份先完整write-all、fsync、读回，然后才确认retention完成。完成值保全前不检查deadline；配额、序列化、磁盘错误会锁死保全并保留实际partial及预期长度/hash，不能称为完整保存。

正常完成325份records/000000.json至000324.json。记录323保存完整qualification结果，先于源内正确性断言；记录324保存最终计数和error=null。RESULT.json是这个完整原值的可读投影和SHA链接，不删除原值。独立成功门逐条解析/重编码、核sequence、全32组顺序、所有60调用/40返回/20异常、125 producer和14 reference记录及全量计数。源码中的两retainer故障是保存后注入的预期异常，不是物理I/O故障；真实I/O失败不得作为预期异常通过。

RETENTION_STATE、JOURNAL_CLOSE、PROCESS和FILE_MANIFEST分别尝试封存；前一步失败不能跳过其余。PROCESS内PASSED也不证明actual exit0：outer等待真实child终态后完整复核全部记录/清单和无FAILURE/无封口错误，再保存完整原prefix ZIP、读全CRC及逐成员SHA。最后receipt须同时记录child exit0、inner门与完整archive。根另核normal h实际terminal、streams和receipt；RESULT单独存在不构成通过。

ZIP在OUTER_RECEIPT之前建立，含全源快照、child原件、原stdout/stderr、EXECUTION及FILE_MANIFEST；receipt和正常h终态是外部原件。任何一步失败都尽力独立归档现有prefix并报告失败；无权声称磁盘失效/硬杀时仍保证所有内存内容已落盘。

## 计划计数

32组、60包装调用、40正常返回、20预期异常，12完整prepare、14独立257点参考（3598点），19 producer final，14位词解码、52量化除法、13端点/门、2已保存后的retainer故障，325完整记录。所有数字仍是固定计划，只有随后真实执行才能称实际通过。此纯任务不认证真实概率来源，不运行新native，也不把p_safe用于采样、Bayes或C0。

两层参考的重复读回属于保全/验收成本，会记录总wall与CPU，不能当成额外科学算子或免费工作。准入和异常归档属于本执行器；原 source-only 数学文档保持原字，不回写为已执行状态。
