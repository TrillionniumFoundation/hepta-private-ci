# full885 v3：训练入口与首次资格原件的独立核查

## 已确认结论

冻结版本 d8fcb268b3808063ef5a65f6ea039cef2dcfe999 的训练入口、17 个初值数组与成功资格准入保持一致。本次没有修改源、没有启动训练、没有重算模型图。随后按根代理单独授权执行了一次原件只读核验，实际 job 1a2b0d5e6b9-d253-2c99b 为 exit 0、durable complete，stdout 384 字节、stderr 0。

原 verify_outer 已实际通过，包括整个资格 ZIP SHA/长度/CRC/成员集合，以及完整目录 manifest/source/closure/终态/计数门。36 条原 FD event 已逐字单独保全；按保存的 analytic/numeric 标量独立复算 scaled_error，全部 F64 结果同字，最大 6.812649792578172e-12，全部满足原 2e-7 阈值。额外 Fraction 比值只作为保存 F64 标量的实数算术读回，不改变原验收门。

原 fg_return_reader.read_capture 已完整读取首次 forward、全部三次 reverse、末 RESULT。读回只构建类型快照与检查原 NPY 字节，没有实例化模型类；候选内仅导入 fg_success_gate、fg_stage_io、fg_return_reader、fg_return_pack 四个保全模块。NumPy仅用于原reader的dtype/NPY头校验。

## 精确身份

| 对象 | 身份 |
|---|---|
| science manifest | 8ce46c060c7be0b053b8b3d2fd88993b930eb6e9a715219b33dc0de08f05ba84 |
| executor manifest | 841dfb2abe63e1ebcfdc3f337582e0e75c84085b984c85729dba60a8be72a558 |
| 环境 lock | b2203081279e78393cbad8d3da11ecc168ffdf92992bb8850cca144a3e387354 |
| 实际资格 job | 1a2b0d143fc-d253-2c8fe |
| 资格外层 manifest | b2b6e7b69d08201345372ea436f6ff5cec7bc09613733ecd8d423289a27cbcfa |
| 资格外层 receipt | bd0d844462e9050df6c7df773b00aeb957fc674079a668d837becdfbae893fb2 |
| 原完整资格 ZIP | 73,106,951 B；631b6768a9c5b7d39109c11fa8e1d6f3311ddbc9b755519a87af2762df8c41f2 |
| 本次只读 reader 原文 | blob a196185218e64fdbb2e78c18550ded8fcc8e8082 |
| 本次只读完整 ZIP | 616,211 B；ca6211a30ae46e42890d695f74fc628456aa4e60db4c101e6d5b07fe50a098b5 |

资格根为 /home/qian-qi/work/ndu-full885-bridge-29c21622-20261225-v3/first_qualification_v3。本次新读回根为同 task 下 first_qualification_readonly_v1；它的完整原 ZIP 是该目录旁 first_qualification_readonly_v1.original.zip。原资格、源和 archive 均未修改。

只读 PROCESS 记录 wall 6.071584755089134 秒、CPU 5.22591916 秒，均在本次 manifest/ZIP收尾之前测得。它们是原件校验费用，不是新的科学 forward 费用。verify_outer 自身 wall 为 1.8930870271287858 秒。

## 训练唯一入口和绑定

准确调用数据见 OPERATOR_REQUEST_TEMPLATE.json；全部路径/commit/hash已绑定，是否启动仍由根代理的单独授权决定。执行入口是 /usr/bin/python3.14 -I -S -B 加 source/execution/execute_stage.py --role train。正常 h 限720秒、100%CPU、4GiB、nice15，四线程变量为1，不覆写 HEPTA_RUNTIME_JOB_ID。

--qualification-root 必须指完整外层根，不是 science 子目录；--qualification-manifest 是该根 FILE_MANIFEST.json 的 hash。receipt和ZIP为根旁同名兄弟文件。

outer先按原verify_outer核全部资格，再复制完整资格原件到新训练目录 qualification_snapshot，并再次verify_inner。子进程以 -I -B 加 run_bridge_stage.py --role train；它在加载physics闭包前第三次核复制的inner材料，再调用 fg_scientific_stage.run。它不调用旧 fg_step.fit，也不重跑 fg_qualification.qualify。

ROOT_BINDING_AND_GATE_SCHEMA.json列出publication回执建议字段和实际程序门。建议schema不是新权限机制：程序不读取root的Git发布回执，CLI commit与JSON只能核一致性，Git发布和正常h终态仍由根直接观察。环境lock中的旧metadata capture job是来源记录，不能拿它覆盖新作业身份。

## 17 初始数组原字

qualify 在 Engine建立和单次优化资格之前保存COHORT。因此训练恢复原始初值，不是资格试探之后选中的参数。

| 数组 | shape | dtype | 值数 |
|---|---|---|---:|
| parameter_encoder_w | 64×5 | <f8 | 320 |
| parameter_encoder_b | 5 | <f8 | 5 |
| parameter_body | 76 | <f8 | 76 |
| parameter_adapter | 8×6 | <f8 | 48 |
| parameter_driver_raw | 2×5 | <f8 | 10 |
| parameter_actor_w | 15×3 | <f8 | 45 |
| parameter_actor_b | 3 | <f8 | 3 |
| parameter_head_w | 8×42 | <f8 | 336 |
| parameter_head_b | 42 | <f8 | 42 |
| observed | 2×64 | <f8 | 128 |
| mean | 64 | <f8 | 64 |
| signal_weight | 15×2 | <f8 | 30 |
| signal_bias | 2 | <f8 | 2 |
| law_weight | 64×3 | <f8 | 192 |
| law_bias | 3 | <f8 | 3 |
| law_labels | 3 | <i8 | 3 |
| law_templates | 3×32 | <f8 | 96 |

九个参数块885词；17数组共1403个八字节值、11224值字节。NPY头另计，每文件上限65536B。

训练读取 qualification_snapshot/science/COHORT。INDEX格式名仍是v2，但它额外强制当前v3 source hash、原parameter/signal/provider身份、精确17文件和2context/new_contexts=false/517reads=0。先核字节长度/SHA/安全路径，再allow_pickle=False解码并核dtype、shape、有限性和连续布局。v3 pack变化没有改这17份独立NPY或读取路径；没有缺项时重造fixture的后备分支。

## 成功门与旧超时隔离

本次实际成功门确认43图/36FD/3反向，6参数拒绝、3纯控制/90 mock，以及10纯storage。named counts须为encoder44、initial44、qvi_step13760、reverse_segment60、initial_reverse3、actor903；attempted/completed相同，example计数为两倍。PROCESS必须PASSED/error=null/finalization_errors空；完整manifest无错误、无FAILURE，JOURNAL_CLOSE末事件qualification_passed且哈希/连续事件完整。

verify_outer逐目录成员核SHA、核完整ZIP SHA/CRC/成员名；其实现并不再逐个比较ZIP成员解压字节与目录。根提供的实际archive身份与直接终态观察仍是外部权威边界。本次不把一致性检查说成恶意篡改认证。

旧v2 job1a2b0b5f1b9-d253-2c623为exit1/timeout/-9，保留19图/16FD/2反向；原archive6cf9c9aa…保持原身份。它因错source、失败receipt、超时状态和缺完整成功终态/矩阵不能进入train。v3 source-only metadata最初exit1及随后metadata completion exit0同样不是科学资格。

## 本次五份完整返回读回

| 返回 | capture序号 | 可达原NPY内容数 | NPY字节 |
|---|---:|---:|---:|
| call00006_forward | 122 | 2708 | 2607976 |
| call00012_ndu_reverse | 128 | 10 | 9384 |
| call00019_external_reverse | 136 | 10 | 9384 |
| call00248_external_reverse | 416 | 10 | 9384 |
| RESULT | 450 | 0 | 0 |

第二次external_reverse与前次graph hash相同，独立增量pack只有8B且0新record；原reader仍完整恢复其10份原NPY内容。这是内容复用，不是丢弃该次返回。完整返回graph/pack/RETURN/predecessor hash、typed value及每个NPY SHA均保留在新读回目录。未声称把其余42个forward都展开成数值对象；末reader扫描并核验此前完整pack链，而本次显式展开范围是上表五项。

## 固定训练解释

训练实际重算原独立Emit3，要求baseline CE的float.hex与已过资格完全相同。885初值作为独立baseline不变；driver_raw为QVI输入执行器，C0状态系数映射固定。160个masked encoder_w词的结构梯度0仍须如实报告。

每迭代2个current图+3个真实proposal+1reverse；最多16迭代、80图、48trial、16reverse，首次无接受即停。原PhaseI外部CE恢复/PhaseII真实NDU改善及完整收费不变。资格通过并不保证训练接受，也不保证最后选择优于Emit3。

正常h720秒；child CPU550/560、AS3GiB、FSIZE64MiB、nofile64、单affinity、wait600秒；parent660秒是入场/wait accounting，复制资格也消耗该余额，父I/O非硬实时；Store cooperative570秒。需要8GiB空闲，科学raw2GiB、资格copy1GiB+16MiB、全ZIP4GiB。以上是已冻结资源门，不是预测吞吐保证。

固定菜单复用同次保存的Emit3/initial_dynamic/final_dynamic，CE eligibility + NDU/index，无额外forward。只有两条已暴露合成development context，0新held-out、0自然codec、0foundation、0确认517、0HIA、0旧16/32模型重跑。这一资格和可调用训练入口仍不等于自然四模态训练闭环。
