# 纯内点 endpoint 最终装配 v1 独立静态审阅

## 结论与范围

本次在完整读取最终装配包、严格反构四份差分、核对来源映射及相邻调用链后，未发现新增确定源码阻断。先前 endpoint epoch 审阅的 F1——旧 mechanical 规则要求新 RUNTIME.json/runtime_extra.py 冒充旧字节——在当前两层显式适配中已闭合：24 项历史 origin 全部保留，当前 22 项仍逐字等于旧来源，恰 2 项用新 epoch 固定身份核验；原 helper 全文未改。此结论只覆盖源码，不表示任何新装配、metadata、状态资格、prelaunch 或物理端点已经成功。

被审包根：/home/qian-qi/.cache/ndu-e96-pure-interior-source-282018167c22-v1/endpoint_assembly_review_v1。SOURCE_MANIFEST.json 为 2411 B / 3e1a7e74442f9002c9ec1131ba9897c7e3218fde9946d5172a448b83bd2ca1fc；全部 21 件、143402 B 完整读取并逐项核对 manifest。另复用本会话已全文审阅的固定父源及依赖，并补读相邻入口；纳入本次首末记录共 57 文件、421183 B，末次全文件回读与已读原文/SHA 完全一致。

没有执行候选 import、AST、parser、Fraction、模型、AD、LP、H、安装或 Git。JSON/整数清单相加、文本差分反构及 SHA 核验是审阅操作；不是运行候选函数。没有打开工具控制侧件、原数组或新的科学结果。

## 1. 最小差分与真实来源

| 目标 | 精确父源 | 差分 | 独立核对 |
|---|---|---:|---|
| upstream.py | 原实际 robust frozen_v2 的 execution/upstream.py，3002 B / 19b035abca877f224dacfbf089b8296613e7b60dd653507b54efd58a84647f74 | 2 hunk，+26/−4 | 精确反构为 4432 B / 88de75f43c757397ea9320fde1fee16c4b029e1ca2694ca41d5536ec9afc3533 |
| contract.py | 同原冻结根，5742 B / 1f5e922f9ea374ce6fe4b374b0a22656b7bcec5530351e46cd8fd1d4e48aa533 | 3 hunk，+4/−4 | 精确反构为 5837 B / 502edca411e1956eee3ecd9d82aba89b00f74b7097ab746d33a9820ea07ecb29 |
| assemble_pure_interior.py | numeric_endpoint_assembly_review_v2/assemble_robust96.py，9787 B / bde36d294aaad4263dc3a3a662bfedd888c0a2ad44d9bb117993bcb7658c99ef | 6 hunk，+30/−14 | 精确反构为 10966 B / 5095d34c46d134512fe3fe633c1ee7bf4060bd46eb923b7765003cf438a4380f |
| mechanical_contract | 原 helper 同名完整函数片段 | 3 hunk，+24/−11 | 精确反构为新 epoch_materialization.py 中该函数；不是修改原 helper |

当前与父包的 assemble_strict_endpoint.py 均为 18768 B / 9016d360fd32af2620b795b42aceee111e195e08a1633d382cb0a8068f0c98c8，全文相同。装配器先读核 helper 完整字节，再以该已核字节 compile/exec；新 adapter 同样取自已核 review source 字节。审阅未执行这些语句。

MATERIALIZATION_MAP 的 99 个 external 中，92 个逐项等于原 SOURCE_FREEZE 的对应 pin，7 个分别来自已审 admission revision_02 的 4 件和 epoch gate v1 的 3 件。原 freeze 为 21551 B / f9baab2837d3ae193e2c28f5116bc35c54bf7f056c1f2d736114a4843c6776ed；来源发表为 19d2aa765540ce92cd06c66f525884e97acc7973。这里证明映射相等，不声称本轮重新读取全部 92 件原文件；实际装配仍逐文件读核所有 99 external。

## 2. 原机械门的 F1 闭合

assembly adapter 与运行时 upstream 采用相同的窄边界。全部 24 个历史 row 仍核原 schema、parent commit、parent freeze 及原 bytes/SHA，运行时还核完整原 source tree 和原 SOURCE_BINDINGS；没有删掉旧 RUNTIME 原件或把其记录改为新文件。

| 项目 | 旧来源 | 当前准入 |
|---|---|---|
| execution/RUNTIME.json | 7555 B / af63a277d4a8650bd5cf16424602a457dcde21d3c2797ecb021d4224814ac343 | 必须等于实际 D3 RUNTIME_EPOCH.json 的完整 pin；不接受旧 profile 作为替代 |
| execution/runtime_extra.py | 3633 B / 7c233862337678bf0aa2d456da3ade3d40718e5e8e710a6fab1d90d56154f01c | 必须为 2989 B / 6d8e3f0a258973410982161796dd95cc266934e473061ef33d77ebde9f2d604c |
| 其余 22 项 | 原 MECHANICAL_REFERENCES 各自 pin | 当前文件仍须逐字相等 |
| 独立 strict 8 项 | 原 STRICT_MECHANICAL_REFERENCES 的固定 origin/publication | 当前及 origin pin 都保留，全部 8 个映射与原 freeze 相等 |

新返回值区分 historical_legacy_count、unchanged_legacy_count、new_epoch_count；运行时也明确 mechanical_sources 只含 22 项，并另存 24 项历史与 2 项新身份。完整原 gate/metadata/collector 不把这个新返回值与旧成功快照混比；它们在本次自己的前后快照之间比较。未见旧 24 个“当前相同”数量被下游继续硬编码消费。

新的 upstream.py 从旧 115 资格复用名单移除，62→61，且列入 not_covered_by_baseline115。61 项逐个与旧 candidate_v1/MANIFEST.json 的原资格 bytes/SHA 相等；其他 policy 变化仅新增诚实的 historical_mechanical_runtime_boundary。原两个 runtime 模块早已在前一修订被移出；这里没有扩大旧资格范围。

## 3. D3、C4、C3 与实际 word 证据分别闭合

EPOCH_BINDINGS.template.json 的 actual=false 和所有未来 H/pin 的 null 仍在；按现有代码不能准入。实际装配要求精确九键 binding、固定 epoch_v3 根、固定 D3/C4/C3 源清单、八键实际 H0 完整终态与双 EOF，以及五个输出 pin。

装配只读 D3 源清单、输出 MANIFEST、RUNTIME_EPOCH；三者首末再次核对，输出 MF 与全部五个 pin 完整 join。其报告明确 full RESULT/LOADED_MODULES/EXTRA 未在装配中消费。随后 metadata 的已审 recovered_runtime.epoch_facts 才全文读五个 D3 原件，核九案例/54 API、完整 source/profile、C4 verification H0、C3 prior-install H1 与 C2 creation H0；不能用装配的小元数据 join 替代此门。

D3 来源固定 987 B / 4463d4d1b3f53ac05c7b71fb767b550d0c371b78cd1a0a5417ca96d9ae82bf1b，C4 为 1532 B / 1c2af379bf2f8c072080b5afac9d6afc8211b3730d523f629d0e34310cc5df03，C3 为 1213 B / 52d065a9d8daf74bf5ad8a8e4cda64f50ce1dc6e28051ffb9ca9f803ec446208。Root 告知 C4 实际 H0 属额外事实；本次未读取其实际大 RESULT，也未读取任何 D3 实际输出，故不把它们列为本审的实际验证通过。

运行时 14 个关键文件及 703 个 extra 逐字核 SHA/当前自然 metadata；全 VENV 逐文件自然 metadata 与 D3 完整 SHA epoch 的 installed_metadata 对比。文档如实区分当前 gate 的这一范围与 C4/D3 的全安装树 SHA 核验；没有恢复旧 nlink 门、双版本许可或 monkeypatch。

已完成 stdlib word 阶段继续固定 H 1a2a9ce605a-d253-20178、digest d6b59ac160ba2333af52f7194dfe1f2ff87839714f15e3784634ff355d85574d，RESULT 883879 B / c05a5a07d44b3a359b715b3e67e9d1a6d2df27b2cc28d95ce463157f0ec99d22，MF 7513 B / 917f072ee9535c90b90438bdaf08c4abc7a3e3b9f6197eef37dc9ebf8abea0f7。来源与实际发表 5ce481e112538616f902918f9b67fbc2bdc95f70、0d5c595db30fe56c47ff292777046b4fe6baed00 分开。此处沿用已有实际独审与固定 pins，不重算大 form。

admission 的 66 件完整原件加 7 个旧 checkpoint/role 来源为 73 件。6 matrix prepare、3 新 alpha=0 独立检查、24 form、24 independent check 恰 57 API；其完整 observation、output identity、两端原 64+32 bias、21 roles、同 STEP600、512 IDs 以及 direction==新见证 point 均保留。所有原件两遍读取、首错保留、最后 source pin 再读；没有从 compact success 推导完整成功。

旧 12-case/19-API 只覆盖未变 word 数学，源码明确 new_caller_qualification_claimed=false。实际新 stdlib caller、原 ENOENT/H127 历史、物理 D3 runtime 身份分别陈述，未混成同一个运行库。

## 4. 真实参数与五门、顺序、父子闭合

完整 slot 继续采用原 robust word-slot/packet schema 供未变 Search 与 parent 消费。child 和 parent 都读取实际 root_reference_prediction，要求正数并独立验证 armijo_reference_threshold=p/4；read_record 位帽仍 32768，不能用参考 κ 或 α=0 代替该实际 stored displacement 的斜率。

旧五门仍是：root net CE 严格增、mean quality 不降、mean pixel error 不增、actual gain lower≥p/4、mean selected path MAC 不增。cheap 三门必须完成全部 512 行后才能拒绝；跳过 CE 的两门和值是 None/not_evaluated。真实接受仍须全部五门为 true、参数/observer 恢复、evidence_closed。

24 槽按 k-major/seed 次序全部登记，每 seed 的首个实际五门通过后标 not_run_after_first_accept；原 word rejected、bounds_unresolved、物理 rejected 和 incomplete 分开。零启动、延迟首次合格及失败后停止仍由未变 Search/cache/parent 处理。baseline 仅首个完整关闭 trial 可建立 origin，origin 数按实际 started seed；历史缓存读、候选 forward、双参数 copy 和 CE 费用分账。最大参考工作仍 14064 次尝试、8938960896 forward MAC、9216 已发生上游 reverse，新增 reverse=0；这些是上界，不是本次 actual。

父端再次完整准入 73 件并比较非计时 observation、完整 CANDIDATE_PLAN/source/model bindings；原每行整数 law/NPY/payload、role/恢复、p/4、全部保存流及费用 registry 仍执行。e96_saved_outputs 的 robust work schema 与新 WORK_PLAN 保持相同，未重引入先前 mixed/robust schema 误拒。最后外层仍负责 child exit/超时/后代回收、独立 parent refold、完整输出库存和 deadline；新装配未绕开这些门。

epsilon=1/512、eta=5、半径1/16、原96列/8步与训练输入均固定。epsilon 物理鲁棒性仍属单独保存值诊断，未事后改成第六门；没有 USPS 重选或生产 adopt 声明。

## 5. 装配与五阶段许可

99 external + 5 local + 2 动态 epoch + prerequisite/review MF 两件 = 108。metadata 加 RUNTIME_EXTRA 和 SOURCE_FREEZE 后恰 110。所有目的路径安全、集合无重叠；新 owned root 必须不存在，九个 output/cache 路径各自唯一且位于该根。文件只用新建写入，fsync/即时和末次全文回读；失败不清理旧源，不重放旧 key。

五个请求与源码参数逐项相接：assembly 使用系统 Python -I -S -B；metadata/prelaunch/science 使用显式新 venv，全部 fresh cache；状态资格仍使用原固定158项 stdlib profile。Root 按各阶段真实 H 和原件停止或继续，request 中实际尚未给出的 SHA/commit/receipt 都是占位，不能原样派发为有效准入。

顺序保留：实际 C4/D3 → assembly → metadata → Root 正常 ref 完整发布110件 → 同 SOURCE_FREEZE 十项状态资格 → 实际资格 H0/RESULT 加入外部 publication receipt → prelaunch → science。state_check 强制完整 source_files、freeze SHA、原十个案例及真实 H0；没有向 frozen tree 回写未来资格结果形成循环。原 bootstrap 保持 3560 B / 246062992d310f8c30d344909de99c9d6244bca85f5e94c034d84d3f6e16227b。

十案例当前只提供源码，不能冒充本 freeze 已运行。reserved_then_failure 是 Search-only；其余指定 fixture 涉及 Search/Work/cache class 的有限方法或 parent/registry，合成 NPZ/TRACE 统计没有计为真实 IO。未变资格入口不导入 numpy/torch，末端 source/runtime/cache/FE_TONEAREST 与 stdout 后 deadline 门仍在。

## 6. 资源与收尾

| 范围 | 独立核对值 | 声明硬帽 |
|---|---:|---:|
| 固定 frozen payload | 754855 external + 29748 local = 784603 B | pre-metadata payload 7 MiB |
| 四个动态文档预留后的108件 | 1046747 B | 全 frozen 8 MiB |
| 装配读取预约 | 保守407次 / 12703898 B | 768次 / 32 MiB |
| 装配写入上界 | 1702107 B | 8 MiB |
| post-metadata payload 上界 | 2160859 B | 8 MiB |
| 每 child/parent word admission | 150次 / 32062078实际正文 B | 256次 / 42 MiB |
| assembly | H120s；程序105s；512MiB/CPU100 | 新建后每次 IO 检查deadline/空闲；stdout 后再检查 |
| metadata / state / prelaunch | H180s / H120s（程序100s）/ H30s；512MiB/CPU100 | 各独立 output/cache |
| science | H3000s；child2400/owner2640/final2990s；2GiB/CPU200 | 输出4GiB；start6GiB/keep256MiB |

预算表 407/12703898 的逐行求和独立相等；资格八元数据首末预约5035378 B、24+8 origin 预约211550 B、两个108件回读均已计入。固定73件正文合计16004773 B；两个计划各两遍后的总数32062078 B独立相等。这些是字节清单算术，没有运行保存数据代数。

RUNTIME_EXTRA 单文档从原256KiB显式改成1MiB；新上界已计入，不能声称所有 metadata 帽不变。原整体 frozen8MiB/metadata输出4MiB未变。runtime Reader 每实例2GiB/8192read/1024open、完整EOF和close首错记录沿前次已审实现；真实阶段是否在预算内仍须 actual H 和该次输出证明。

## 7. 限定结论

源码层面 F1 闭合，四差分/全21包/99源映射/61资格复用/24+8历史关系与五阶段衔接未见新增确定阻断。实际 D3 输出、实际 epoch binding、新装配源库存、状态资格、prelaunch 和物理五门尚不属于本次审阅结果；任何 null、缺件、H失败或 UNKNOWN 都不能由本报告补成成功。

所有读取范围和首末 SHA 在 READ_IDENTITIES.json。主分支刷新遵 Root 优先级暂停；其首次工具组在 dispatch 前取消，实际 Git 读取为0，本报告没有新 main HEAD 或仓库刷新结论。
