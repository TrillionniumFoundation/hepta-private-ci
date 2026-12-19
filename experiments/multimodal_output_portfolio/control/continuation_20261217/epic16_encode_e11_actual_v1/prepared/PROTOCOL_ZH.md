# v11 P 之后 E64：实际绑定与完整接收静审

## 来源与前置状态
E 07ba1c6ca18c173835879fe355edb44ce5f7bd21（359行）、support596b（172行）已完整静读；P d803 的 run/finally 与 shim158行接口也复核。E 计算代码不改，采用新 closure eb64b5551820aa2f75b2cd2e0e02f98cc16d02e2 / SHA5801486f0a43fc245ce9667ff7bb04eba383a4e953e2df38dea0f0ef1cd887b5 与 shim f6d21fb5fef8b0213dd7828c26c5f120c57f41dd。
v3安装真实成功：START b67ad7d586a78a28877645c55c41030b231b1cbb、STATUS ac69f0d6a2663d01be6fbb2192a3686da6b83d4b、receipt4ae898899957351b8d1c5a7c6bc6327284893d27。39版本与2971B锁身份已固定，未来E仍要核当前版本/十份Transformers源和完整模型输入，不把过去成功当租约。
P10失败原件完整保留；ROOT报告新P11作业1a28cbe464c-774e-773b已正常启动。本包尚无新P成功终态、完整152原件或新manifest/result SHA，所以E binding仍不可派发。

## 正常绑定步骤
ROOT先按TOOL_BINDING_PLAN中精确desktop/P11 ID收正常terminal与完整双流；普通exec_intent不是终态。固定result与MEDIA_MANIFEST通过file_info取得size/SHA/version，再binary_read每页<=65536绑定同原version，完整拼接核SHA。
P成功须complete/exit0/source_unchanged/originals_unchanged、decoded_contexts16、encoder_forwards0，完整152路径/<=4MiB及所有manifest链接核同；来源SHA必须是新7102B closure。
E_BINDING_TEMPLATE已固定ROOT明确准入的memory_max_bytes=12884901888；未来只填实际P MEDIA_MANIFEST SHA与实际P result SHA。其余模型/源码/输出路径固定，metadata_input_budget=None。
最终binding只序列化一次并原字保存；PROCESS.stdin完全同字，args[6]为其SHA。PROCESS.memory_max_bytes与binding同整数；args[4]/[5]仍新v11 shim路径/SHA。生成真实新request后由ROOT唯一启动，不从模板null推导默认值。
E输出新v11/bank_01，输入同根media_01；完整模型仍assembly_model_02/model，不能误换ASM11或旧失败P输出。ROOT新E start/job/digest另以原工具回执绑定。

## 模型、资源和算法不变
固定revision f9972ac22e696a105c482202646979e33e4b5a1e；15资产1525810627B，前后全部SHA/LFS/Git及完整文件集合检查保持；不下载/不导出权重。
CPU3.12.3/torch2.14.1+cpu/Transformers5.19.0与c4c4605固定10源、local_files_only/trust_remote_code=False、float32/eager、线程和deterministic门全部不变。
16×4一次64forward，输入只有真实损坏媒体bytes与mode；原ID/split/clean target/reward不进入one_forward。正确模态tower、hidden有限、masked mean、L2及返回F32检查不变。
外层仍600s、same-PID共享remaining<=576、CPU100/nice5、一个已有allowed CPU；不借训练480/481合同，不提高RLIMIT。
ROOT现明确冻结MemoryMax=12884901888（12GiB）。该决定参考既往encoder实际成本；参数F32本体2977486048B不含allocator/activation等，不能证明64forward足够或物理预留。MemAvailable>=8GiB只是运行时观察，原RLIMIT不提高。
两次完整资产读取至少3051621254B，额外加载IO未假设为0；64forward是否在600秒内完成只能由实际结果证明，不自动增时重跑。

## 成功接收
正常H终态、完整stdout/stderr先保；再读取pinned result原字。成功结果应complete/exit0/64attempts=64completed/16packets/towers32,16,64/pending_forward=None/pending_output=None/source_unchanged/inputs_unchanged/bank_format_ready。
accepted=False、model_parameters_changed=False、training_executed=False是预期，不是格式失败；也不意味着自然语义质量或收益已验证。
完整成功目录恰295：5evidence＋144输入/target/provenance＋64向量＋64forward JSON＋16packet向量＋BANK_MANIFEST＋result；8MiB包含result本身。
result.completed_files只含294件且completed_file_bytes不含自身。接收器必须加result外部size/SHA；每件全字节核，JSON原文不重串，尤其version/stat宽整数。
64个6144B文件各为768raw+768unit F32LE；64原forward JSON<=32768B；16packet各12288B必须等四个unit尾段精确拼接。有限性、norm点检查、模态/输入/tower/record链按实际原件核。
P所列144个原路径只按既定相对路径规则读取，并核与E副本逐字同；严拒越界、symlink、缺失/多余条目。完整bank/result/modelAPI/lock/source_manifest的交叉SHA全部闭合。

## 工具、失败与范围
正常只读工具清单仅process_status、process_read（每流<=16384/独立offset）、file_info、binary_read（<=65536/version固定）、read_multiple_files（1..16/完整UTF8/序列化<=262144）。此作者只读工具schema，没有调用H。
二进制向量必须binary_read；小UTF8可以有界批读。批次失败不伪造部分成功；各file_info/version并非整个目录原子snapshot。H wrapper/日志独立保全，不计作科学目录8MiB已覆盖。
失败时保存真实prefix、pending_forward/pending_output、primary_error/publication_error及控制平面事实。硬取消可能没有完整result；不得把缺页/文件补全或再跑模型为接收服务。
ROOT报告原P11已启动后的status/read遇到SSH运输错误，尚无新终态；本包不把断连推为科学失败或允许重启。
本包没有新receiver代码、训练、科学执行或H mutation。检查为完整源/静态文件布局/绑定规则；未来ROOT仍实际接收全原件，再填训练新身份候选e514，而不是旧69f。
