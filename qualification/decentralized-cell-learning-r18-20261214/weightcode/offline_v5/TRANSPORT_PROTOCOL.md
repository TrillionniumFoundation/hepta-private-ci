# WeightCode V4：固定公开输入的离线运输修订

原科学协议 PROTOCOL.md 不变。V1/V2 在 Colab plan 时因选项/时长被拒绝，没有执行；
V3 Kaggle 原请求已经 COLLECTED，实际任务在下载源码时 DNS 失败，模型执行数为 0。
不把 provider COMPLETE 当作复现通过。原错误和完整收据保存于 ../cloud_history/v3/。

本修订只替换输入运输，并在原 replay.py 上加入一个可选缓存复制步骤。原程序、
源提交、数据修订、拆分、参数哈希、五组消融、2568/1000 条命令、所有判断和
300 秒原程序限制保持不变。不根据测试结果选参数或改变评分条件。

ROG 预先验证 242 个源码 Git blob，原作者固定 SHA256SUMS 下 12 个输入文件、
7 个 SCAN 源文件、NumPy 2.3.5 的 cp313 manylinux x86_64 wheel，以及 SCAN BSD 许可证。
第一次预备的 AST-only MappingProxyType 读取拒绝记录保留；修订仅解包明确的
MappingProxyType 字面量，没有导入模型或进行数组运算。缓存重新逐文件验证。

冻结输入 ZIP：0f431599fdcdac95d58e2230892694c7cc5368c6d46a4f4f3c77dd1fb5871bad，21662163 bytes。
内部 INPUTS.json：0500241a9debc61bbda5ce576e1fb8b553c71bd0784cc9a6bf18ce7e96f3b78f，264 个声明文件。
创建 task-owned private input manifest，经 HeptaRuntime 原生路径上传和验证完整挂载。
只有已验证 HEPTA_PRIVATE_INPUT_ROOT 下的固定 ZIP 被使用；任务再次核对 ZIP、清单、
每个文件的大小与 SHA256。拒绝重复/不安全路径和非声明成员。不调用网络来补输入。

新请求 cell-r18-weightcode-scan-f14e-20261214-v4，Kaggle/sunfo CPU，
Python 3.13 Linux x86_64，NumPy 2.3.5 wheel，4 个计算线程；900 秒 provider 预算，
875 秒任务准备+重放预算，剩余用于封装。依赖安装、缓存复制、输入核对和完整诊断
都记录。预先下载、上传与任务内费用分别保留，不能只报编辑行写入时间。
预备耗时也不称为模型训练。没有 BP 同质量对照，因此不作整体提速或取代 BP 结论。

任务保留失败，即使没有数值结果。相同 V3 请求不重放；V4 有独立源哈希和原身份。
全部 3 预定输出仍为 weightcode_artifacts.zip、weightcode_execution.json、
weightcode_receipt.json。原 replay 源保留，离线修订文件为 replay_cached.py。

## 子进程监督与输出保留的执行前修订

原 upstream run_program 会创建独立 session；只杀 replay 进程组不足以确认其子进程终止。
V1/V2 的失败控制和原源码保留。此前将缺少 proc children 文件解释成 PID namespace
不一致没有观察依据；实际 CaaS self 观测的 getpid/Pid/NSpid 一致。该推断已撤回。

本次嵌入固定 supervise_command_v3.py，SHA256
3ed07a0d5e998e2f550f055b79ada7f86917a762a4ad5b67352bd9e8ae9df4b1。
它先核验单线程、subreaper 和 proc 映射，只处理专属监督进程的直接/收养子进程，
以 waitpid ECHILD 确认没有剩余子进程。正常、exit7、新 session 超时、正常退出遗留
子进程四控制各一次通过；后两种仍按任务失败记录，不因成功清理变成任务成功。
完整协议与限制见 SUPERVISOR_V3_PROTOCOL.md；这不是对任意 OS 故障的清理保证。

每个外层命令在既有总预算内至少预留六秒，监督器清理上限五秒；外层超时会先记
清理未确认，再尝试终止自己创建的监督进程组，不能据此宣称跨 session 后代已回收。
固定输入校验、venv/pip 和 replay 的费用全数记账；各级 CHILDREN 计数为嵌套，不能叠加。

即使 example.run 在正常复制输出之前失败，也归档 result/upstream/runs 的原文件。
输出上限 128 MiB，其中 1 MiB 为最终元数据预留；任何遗漏列出路径、大小和原因，
并令 complete=false。预训练底座、公开下载缓存、venv 不重复打入结果 ZIP。
模型、评分、五组消融和原程序的 300 秒/8 GiB 限制均未改变。

## V5：实际远端展开后的显式运输修订

上文保留 V4 历史。V4 输入上传后，原生 ListDatasetFiles 的三页实际返回 265 个
远端成员，其名称及整数大小逐项等于原 ZIP 内部成员，外层 ZIP 文件不存在。
原门正确保持 INPUT_REMOTE_MANIFEST_MISMATCH / RECONCILIATION_REQUIRED；没有
submit 事件，执行源仍 pending private inputs。没有改原状态，也没有重发 V4。
独立只读诊断 REMOTE_FILES.json SHA256 为
43494c985622abde54495c5e8c6c98c9c12806bf79c346df333b8175fbdde140。

最终新请求为 cell-r18-weightcode-scan-f14e-20261214-v5，仍用 Kaggle/sunfo CPU、
900 秒 provider / 875 秒包装预算和同一私有输入校验门。它使用一个有明确新内容
身份的 weightcode_inputs.bin：ASCII 头 HEPTA-OPAQUE-INPUT-V1 加换行，再接原 ZIP
的标准 base64。容器为 28882906 字节，SHA256
60e160de2e5ff86f35a9f984aa3d7a97a867a40984675b21a1e19be3de7a9bbe。
任务先验证容器的完整大小与 SHA，再验证头、严格 base64 解码；所得 ZIP 的
21,662,163 字节、原 SHA、INPUTS.json 和全部 264 文件身份保持与 V4 完全相同。
不依赖仅更改扩展名是否仍会被服务器按内容识别成 archive。

封装已逐字节 roundtrip 及落盘回读通过；CPU 102375814 ns、wall 124354636 ns，
另计上传、云端容器读取/解码与原输入验证费用。任务内上述费用同属
offline_input_verify_unpack 阶段。额外运输不是模型学习或速度优势证据。
原模型、作者程序、checkpoint、数据划分、五消融、实际预测评分、原程序
300 秒/8 GiB、监督 V3 及输出保留规则全部不变。旧私有数据集保持原身份，
本次既不是旧执行成功的补写，也不创建新的 owner / 风险预算。
