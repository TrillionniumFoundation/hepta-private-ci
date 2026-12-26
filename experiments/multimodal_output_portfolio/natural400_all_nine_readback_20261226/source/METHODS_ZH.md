# All-nine 真实训练报告的只读身份接线

## 状态和信任边界

本片为 source-only：未导入或运行，未读取原 CHOICE 内容、六 NPZ、joint RESULT 或 eval。它把原 ac41 的纯 all-nine 选择器接到实际成功 joint v2 的训练原件；已有八组纯资格不等于本片新 NPZ 读取器的资格通过。

固定原作业为 rog job 1a2b1a81fc4-d253-2e1af、commit dbb8b5f09485f418a54ef21cbf6ee6f6b41898de。原 v1 job 1a2b17e8166-d253-2de63 保持完整 FAILED。存在 CHOICE 不能独立证明成功。源内 ORIGINAL_SUCCESS_HANDOFF.json 原样来自根不可变 blob189e1fb9e537959f82d0cfbe36709ddc93d17f95，只有完成性/身份，无 eval 值。读取器核其实际 h status/log 的 job、nonce、exit0、durable/complete、632/0 字节日志、无截断/超时，以及 stdout 返回归档与根原 outer receipt 的一致性。调用时仍须根固定 ALL_NINE_INPUT_BINDING.root.json 的完整 bytes/SHA。

这个信任链沿用经过审查、实际执行和原 outer 全检查的 payload/评分正确性。它不是普通 JSON 自签成功，也不是本片再次产生了硬输出。原 normal 工具原件与 root publication 的真实性由授权工具/根发布边界提供。

## 读取面

只读原 publication、source/executor 两 manifest 及完整源文本；原 OUTER_ADMISSION、EXECUTION、science ADMISSION/PROCESS/science.RECEIPT、两层 FILE_MANIFEST；成功准入后才读 CHOICE_BEFORE_EVAL.json 和六个训练 checkpoint NPZ。完成性元数据可包含计数/文件名，不用于质量排序。

禁止读取 RESULT.json、CHILD_READBACK_BEFORE_ASSERT.json、任何 eval 原值/目标/payload、bank、RETURNS.frames 和整个原 ZIP；不调用 Recovery 或模型模块。原 n4_return_reader 会先全文件扫描，故本片不用它。读取两层 manifest 只是路径→摘要元数据，不会调用 checked_manifest(science) 扫描全部数据。完整原归档的 CRC/SHA 通过取自根固定的真实原 outer receipt；不冒称本片重验了整份归档。

## 六 NPZ 的字节身份

只允许原 np.savez 的十九个未压缩、无 pickle 成员：十七参数块共825327个F64及固定kernel32个F64。每份≤8MiB；逐成员核NPY版本、shape、<f8、C-order、字数、CRC、有限值与原±4/控制±16盒。所有 signed zero 保留。不 forward、不 clip、不重造 Owner 对象。

独立按原名称/顺序/tuple shape repr/C-order bytes 重算 input四块、head八块、core五控制块、全部十七参数的seal。kernel原前缀后无额外NUL。原 input/head/core 参数布局与源逐字对照；不使用可被一并篡改的报告字段代替真实原字。

九报告的 B/incumbent modes 对应 initial NPZ；三 trial mode pairs 分别对应三个 trial NPZ。六份 kernel 必须逐字相同。accepted_training_checkpoint 与 deployment_checkpoint 必须逐字等于原菜单索引对应的完整候选。另核参数摘要、owner、字数，并逐字重算十七块 changed counts、总数和 parameter_updates。

## C/B、旧菜单和新结论

FROZEN_C_BINDING.json 必须原SHA5516586b…，绑定successful47源2f9a4740…和训练前冻结基线。原成功 joint 的 immutable Recovery/outer 已检查此来源；本片不重新读旧C的eval或目标。历史B的CE字另固定为0.7343182470373938。NDU与payload正确性继承原成功执行，不额外假设CE/NDU位级相同。

每行必须满足原train8、eta4、cap52、固定bank、实际硬输出、reported_binary64 point合同；static8/dynamic168 emission数和原N2/N8批次必须一致。包装器调用原select_all_nine一次，核六原mode gates、原training优先规则与原final子菜单，所有accepted/feasible/gate/old-selection字段都须重现CHOICE。

令S_old为原B+incumbent+training-final modes中同时过mode gate且CE≥B的集合；S_9为全部九行的同样集合。通过绑定后S_old⊆S_9且B∈S_old，所以新NDU≥旧NDU且新CE≥B。并列仍取原序最早者。这里比较保存F64点的精确Fraction；不宣称人口质量、全局连续最优或机器outward误差界。不能把S_9说成“全部CE可行九行”，因为mode gate仍适用。

输出新候选对应的现存checkpoint名字/身份，不写原参数，不改training checkpoint或原选择，不执行新部署。如选原未部署的非final owner，本片没有它的新eval结果，绝不挪用旧部署owner的eval。

## 四个新纯读取器组

本片先运行四个固定组，全部为新构造的原件/元数据，绝不读取银行或原 NPZ：P01 验证标准库手工写入的完整十九成员、825327+32 字，以及 fusion_b 的 signed-zero 逐字保留；R01 拒绝错误 shape；R02 拒绝非有限参数字；R03 对原 normal handoff 的独立副本把 exit 改为1，必须拒绝。四次 parser 尝试、两次返回、两次预期拒绝，另一次 normal validator 的预期拒绝；总四组、三拒绝。它不代替实际六份 NPZ 对原 owner 的匹配。原八个 all-nine 资格不重跑。

每个新原始 fixture、请求、返回、预期异常和结论，在后续断言前完整保存；按内容寻址仅共用完全相同 bytes，每个事件仍独立保留。临时构造仅 metadata/NPY 读取资格，不是模型或新的训练。合格后才进入实际输入准入与六份 NPZ 读取，然后调用一次既有 selector。

## 预算与执行边界

源调用 read_authenticated_nine(binding_path,binding_record,retain=...)。只接受新 joint v2 父目录的 ALL_NINE_INPUT_BINDING.root.json。调用端正常 durable h 进程必须固定根绑定的 bytes/SHA，以及本片实际发布 commit/source/executor manifest。禁止自动重试；unknown 只恢复原 job/key。

实际输入总读取≤96MiB，单NPZ≤8MiB、元数据≤2MiB，源成员≤256KiB。新记录≤512事件、单元数据≤2MiB、单原字块≤8MiB、总物理记录≤48MiB。原 NPZ 不复制到新证据目录；其原件已经持久保存在原成功作业，本片保存完整身份、每数组字节摘要和读回结论。新的人工 fixture 原字则必须保留。

固定协作60s、child CPU45/50s、AS512MiB，Popen后等待90s；outer deadline120s、normal h timeout150s、nice15、CPUQuota100、内存1GiB。child archive64MiB、outer archive128MiB是完成后的传输门；实际FSIZE分别128/256MiB。不保证I/O硬实时。测量/保存/读取均计入预算。失败时不改阈值、不缩减读取对象、不借原v1失败重新解释为成功。

两层实际监督器保存源快照、命令、原始 stdout/stderr、实际limits、所有返回前缀、失败、PROCESS、manifest与ZIP。任何晚期归档、receipt或stdout失败均使实际退出非零。完整成功须同时有原 joint v2 的成功准入和本次新只读工作的真实 normal exit0/完整durable日志；单独RESULT.passed不足。
