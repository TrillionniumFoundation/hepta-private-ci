# Post-cutoff River 三臂实际重放：计算产物已保全，原运行资格失败

## 1. 结论与范围

本次只执行了一个冻结请求。发布程序重建的 A 臂、从 A 初始化的 Adam200 臂 B、同架构随机初始化 Adam200 臂 C，都留下了完整最终模型、测试预测与对应记录。两次训练均有正常返回事件，原调用计数完全符合冻结合同。最终测试指标与作者同任务、同 split0 的公开汇总一致。

**这不是一次通过全部运行资格的重放。** 子进程实际 exit2；原 RESULT 保持 REPLAY_FAILED_OR_INCOMPLETE。收尾检查发现三次被拒绝的 Python ZIP 路径读取，随后输出登记器另报 unindexed_output。后置字节核验只能确认原件及已保存计算，不能撤销拒绝、补造原 OUTPUT_INDEX 或追认原请求成功。保全后没有重新构建、训练或前向调用。[E1–E4]

来源固定为 lusob/wsp-automl 提交 e715f507416315e7fb7b8b4b0f06beec2a093b93。任务为 river_tomorrow、named 特征、seed0、32 个训练样本与 2,172 个测试样本；三臂都是 10→18→8→2、ReLU、368 个存储参数。A 执行发布的 build 程序一次，没有调用外部 LLM。作者没有发布该历史尝试的原 NPZ，故应称“发布程序重建”，不能称历史权重逐字重播。[E2,E5]

B、C 使用原作者 finetune 源，Adam 200 次更新，lr=0.003、betas=(0.9,0.999)、eps=1e−8、weight_decay=0。固定最终 epoch200，不按测试曲线挑选迭代。C 的 random_like(seed0) 在 B 训练前创建，与原 bench 顺序一致。

原训练 CSV 的 2,942 字节与作者 transcript 提取的原 CSV 完全相同，SHA256 为 de9ae3ce2e350bc748539bdd5d1fc379e6de06f74226a966274bd6b9793bffec。保存的 train/test 行号覆盖全部 2,204 行且无交叠；标签字与原 CSV 对应行一致。标准化按原训练数据 fit 的 Preprocessor；完整 TRAIN_Z、TEST_Z 与预处理状态均保留。[E3,E6]

此数据包含 precip_tomorrow_mm 等作者给定特征，采用随机分割。该固定表格比较不能直接解释为严格时间前推部署成绩。原 build 的 wet_season 电路在理想实数下是 clip(10−month,0,1)，不等于注释中较窄的月份描述。[E5]

## 2. 保存的测试结果

| 臂 | 正确数 / 2,172 | Accuracy | Balanced accuracy | 训练 |
| --- | ---: | ---: | ---: | --- |
| A：发布 WSP 程序重建 | 1,685 | 0.7757826887661142 | 0.6505813015398167 | 0 Adam 更新 |
| B：WSP 初始化 + 作者 Adam | 1,570 | 0.7228360957642725 | 0.5978531526777810 | 200 更新 |
| C：同架构随机初始化 + 作者 Adam | 1,529 | 0.7039594843462247 | 0.5236238242053438 | 200 更新 |

正确数来自后置读取已保存预测标签的整数计数，没有重新计算 logits。三臂保存的 accuracy / balanced accuracy 与官方 fresh、river_tomorrow、split0、n_test=2172 的三条结果完全相同。A 的 ROC AUC=0.7183549340857256，也与官方记录相同。[E3,E7]

B、C 原混淆矩阵分别为 [[1379,219],[383,191]]、[[1448,150],[493,81]]。A 保存预测的后置计数为 [[1464,134],[353,221]]。三臂用同一测试集和同一原最终评分路径。两个训练臂 epoch200 训练准确率均为 1.0，测试准确率却低于 A；该结果仅支持这个固定实例中的比较，不能推出 WSP 普遍优于训练。没有根据测试结果追加训练、换 seed、改超参或选择最佳 epoch。

## 3. 曲线一致性

两臂各保存 24 条、共 48 条曲线，epoch 为 0,1,2,5,10,20,…,200。56 条原 events 中的 48 条 AUTHOR_CURVE_RECORD 与最终两个 HISTORY 文件逐字段完全一致；两条 ADAM_ARM_RETURN 都位于对应最后曲线之后。[E3]

与作者历史曲线相比，所有 epoch、train_metric、val_metric 相同，但完整记录不是全等：

- B 有 42 个字段不等：21 个 train_loss、21 个 val_loss。
- C 有 16 个字段不等：11 个 train_loss、5 个 val_loss。

例如 B 的 epoch200 train_loss 为 0.006472962908446789，历史值为 0.0064734285697340965；val_loss 为 2.0078039169311523，历史值为 2.00775408744812。完整差异保存在 HISTORICAL_CURVE_COMPARISON.json。最终分类指标一致不能表述成历史模型字节或全部数值轨迹复现。[E7]

## 4. 原计算计数

| 计数 | 每训练臂 | 全次运行 |
| --- | ---: | ---: |
| 作者 PyTorch forward 调用 | 248 | 496 |
| PyTorch forward 累计行数 | 59,296 | 118,592 |
| backward / Adam.step | 各 200 | 各 400 |
| 作者曲线返回 | 24 | 48 |
| 完成 finetune 返回 | 1 | 2 |
| 最终 NumPy forward | 2 | 6，另含 A 的 2 次 |
| NumPy forward 累计行数 | 4,344 | 13,032 |

另有一次发布程序 build、一次 split、一次 random_like；LLM 调用为 0，旧 Actor/DP 为 0。call_intents 与 completed 不混用：本次有两次完成训练返回和完整模型产物，不能用 intent 单独代替返回证明。profile hook 观察 2,601,791 次事件；该值是监测事件量，不是神经网络调用数。[E2,E3]

后置验证没有导入 NumPy、PyTorch 或作者模块，没有产生新的 forward、backward、优化器、split 或 build。

## 5. 原件与模型字节闭合

原 OUTPUTS.zip 共 1,485,041 字节，SHA256：
60d23afa50c28e1ba4832dd78697fcac198c7bf0426df3f90e472c5539e95fed。

62 个成员包括 61 个 retained 文件（共 5,339,727 字节）与原 RETAINED_OUTPUTS 清单。每个成员已完整读回，其字节、大小及 SHA256 都与原清单相同；原清单 complete_scientific_run=false 保留。[E1,E3]

三 NPZ 按原 W0,b0,W1,b1,W2,b2 顺序纯字节解析，形状依次为 (18,10),(18,),(8,18),(8,),(2,8),(2,)。每臂拼接 2,944 字节，与保存 F64 参数流逐字一致；未加载模型或调用其运算。

| 模型 | NPZ 字节 | NPZ SHA256 | F64 参数 SHA256 |
| --- | ---: | --- | --- |
| A | 11,574 | 66cf56e03e51aece3c58726aef6c0ad500295b12b68cca0ac41832b740f000cb | 714ca062d35f826c557b1bcbebf074f2261c5948bb403f5c82b32a0079920aac |
| B | 11,574 | 5df4b67ee9ca317d344ecbdeb0c911c65e6a990bc789c37fa88b60ea749a1715 | 4698ab91aa6fe50e63a94f05864034ace1a870a6935538e3c57a80891b7ca0b5 |
| C | 4,758 | 9e8de93fea9013af93b21241570edb2ade75c857c9b05fb8c983824590145378 | 470d2574d4e26b3a2068e13a62c38e5e44b6a77c411912315df95c24784583e2 |

测试 logits、A 的概率、全部预测标签、train/test 标签、标准化 X、行号及 CSV 均保留。已有模型和参数流没有修改。[E3]

## 6. 原资格失败的事实与证据缺口

RESULT 的三个拒绝均为 read_outside_bound_roots:/usr/lib/python312.zip。冻结 runtime 允许 /usr/lib/python3.12 子树；相邻 ZIP 不在该目录内，故原 audit 按合同拒绝。数值流程继续运行，最后 Runtime.finish 汇总拒绝并抛出 audit_denials。[E2,E4]

worker 保存失败 RESULT 后，Evidence.finish 比较实际文件集合与已登记集合，又抛出 unindexed_output；没有写出 OUTPUT_INDEX。ENTRY 保存了第二层异常。其 ending_input_guard=true 只证明输入原字未变，不能代替输出集合门。

退出后收到 35 个 scientific 文件，均对应源中显式输出；没有 tmp 内文件，也没有 OUTPUT_INDEX。原 writer 没保存失败瞬间的集合差及内容，因此具体未登记路径、数量与字节仍缺证据，不能事后补造。[E3,E4]

绑定 PyTorch instantiator 源包含 TemporaryDirectory、生成 _remote_module_non_scriptable.py、加入 sys.path 和退出 cleanup；remote_module 模块顶层触发生成。父入口把 TMPDIR 指向 scientific/tmp。这提供具体的临时源码机制，但没有实际调用栈或瞬态集合，不能将其升级为本次所有未登记文件的完整归因。[E8]

绑定 CPython zipimport 源表明 _read_directory 把 open 的 OSError 转为 ZipImportError，可被上层导入逻辑处理；它解释一种“拒绝后继续”的可能链，不足以确定三个 open 的全部调用者。随后正常只读文件接口对该 ZIP 返回 FileNotFoundError，仅证明后置读取时不存在；原 audit 在读取前拒绝，既未证明历史存在，也没有读其内容。没有扩大权限。

## 7. 成本

| 计量 | 原保存值 | 范围 |
| --- | ---: | --- |
| child wait4 user | 6.761777 s | 独立子进程 |
| child wait4 system | 0.308169 s | 独立子进程 |
| child wait4 合计 | 7.069946 s | 后置加和两项 |
| child wall | 7.224447310902178 s | 父记录子进程区间 |
| parent CPU 增量，归档后 | 6.082158184 s | 完整依赖读回与保全 |
| parent 总 wall | 15.326064491877332 s | 原 collection |

每臂精确 CPU 没有落盘：它们位于 run 的局部返回对象，finish 抛错使该对象未返回。没有从总 CPU 估填。原 events 可后置相减得 B 2.907765181036666 s、C 0.15685857692733407 s；区间含优化器/惰性导入、训练、序列化和测试评分，尤其 B 先运行，不能当纯训练速度比较。[E9]

父前后各核验 22,590 个环境文件，每次读取 1,047,236,254 个成员字节，身份摘要相同。worker rusage 快照与 child wait4 重叠，不能相加。此前安装为独立准备，240.4053 s wall、8.448643 s parent+pip CPU，不属于训练，也不能从总研究成本隐去。后置全件核验另约 0.162 s process CPU，属于字节、JSON/NPY 和保存标签核对。[E3,E9]

## 8. 后继使用

A、TRAIN_Z、TRAIN_LABELS、row IDs、Preprocessor 已保存，可作独立新研究的绑定输入，但仍携带原 FAILED 来源。原合同没保存 train H1 或 train logits；后继若需要，必须新声明并计 forward，不能称已有。

当前没有运行 unused-unit LP，没有修改三臂模型，没有增加第二次重放。下一运行层修复应另行处理正常导入来源及有界临时登记，保留本次瞬态缺口，不回写旧状态。

## 证据索引

E1：原 RETAINED_OUTPUTS、PROCESS_RECEIPT、COLLECTION_RESULT；全部 pin 见 ALL_RETAINED_FILE_PINS。
E2：原冻结 PROTOCOL、worker、runtime、evidence、parent 源；唯一原请求。
E3：ACTUAL_SAVED_BYTES_REVIEW 与 verify_saved_outputs_after_only.py，完整 scientific 原件；after_only_passed 只指后置核对。
E4：原 RESULT 1,472 B/b0e9952c339120705b8217a13a6fc539fd3d91d855f00c08efce0bba46f6373a；ENTRY 5,037 B/a7958b56a0beba73c846dc6f44d2af7c2ccdbc44d41c5b1353085226b44c899e。
E5：固定官方源码与 SOURCE_BYTE_LEDGER，原 transcript 训练 CSV。
E6：SPLIT_ROW_IDENTITIES、PREPROCESSOR、TRAIN/TEST X/y、AUTHOR_TRAIN_BYTE_ALIGNMENT。
E7：固定官方 results.jsonl/curves、本次 HISTORICAL_CURVE_COMPARISON；仅结束后比较。
E8：绑定 zipimport.py、instantiator.py、remote_module.py 的正常只读回收；见 DIAGNOSTIC_SOURCE_PINS。
E9：原 PROCESS/COLLECTION/EVENTS 与安装实际回执；计量范围分列。

