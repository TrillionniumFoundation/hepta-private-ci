# River 固定零单元：唯一直接编辑的实际结果与后置核验

## 结果

唯一编辑完成，执行与来源记录通过。候选修复了预定的第一个训练错误，训练正确数从30/32提升至31/32，原来正确的30行全部保持；但完整同环境配对测试的正确数从1685/2172降至1676/2172：12行改善、21行回退，净减少9行。balanced accuracy从0.6505813015398167降至0.6360433119796959。本次结果不支持采用该候选。[1][2]

原三臂实验的exit2、audit与输出登记失败仍然保留。本次以新身份绑定其已保存A参数，并在自己的同一运行时重新计算A的测试输出，没有把历史ROG输出充作唯一配对基线，也不追认旧实验资格。

## 1. 冻结的问题与调用范围

架构仍为10→18→8→2 ReLU，368个参数字。原第二层7号单元的18个incoming权重、1个bias和2个outgoing权重共21字均为正零。本次只改这21字，另外347字逐字保持；未增加宽度或参数槽。

按原冻结次序，先对A的train32做一次原forward，保存同次hidden返回的32×18 H1和32×2 logits。目标固定为原训练顺序的首个错误——训练索引21、原row ID235、标签0。随后仅一次highs-ds：20变量、46条保存约束，最小化19个incoming/bias的L∞半径；原±4盒、500 iterations与2秒solver上限保持。

19个返回值唯一RN32，再用整数位映射提升至F64；outgoing固定为+0.5、−0.5。候选NPZ写入、重读、完整368字及347不变字检查后，再做一次候选train32实际门。只有该门通过，才按固定顺序运行同一本地A test2172、候选test2172。没有根据测试结果修改参数、重投或选择第二点。

实际计数为1 LP、1 RN32/19值、1候选、4 forward/4408行；0 Torch import、0 backward、0 optimizer training step、0 LLM、0自动重试。target与LP只接训练数据。测试已经曝光，应视为development，不是新holdout。[1][4]

## 2. 全部质量结果

| 指标 | 同环境A | 唯一候选 |
|---|---:|---:|
| 训练正确数 | 30/32 | 31/32 |
| 测试正确数 | 1685/2172 | 1676/2172 |
| accuracy | 0.7757826887661142 | 0.7716390423572744 |
| balanced accuracy | 0.6505813015398167 | 0.6360433119796959 |
| class 0正确数 | 1464/1598 | 1476/1598 |
| class 1正确数 | 221/574 | 200/574 |

训练gain仅索引21，regression为空。测试gain索引：
155、205、227、430、490、691、937、1025、1378、1574、1995、2137。

测试regression索引：
43、61、117、242、288、843、992、1167、1241、1296、1352、1371、1538、1709、1753、1943、1968、1981、2036、2100、2104。

全部2172行的标签、原row ID、本地A预测、候选预测、历史ROG预测与正确性标志均保存并逐行复核。混淆矩阵分别为[[1464,134],[353,221]]和[[1476,122],[374,200]]，所有坏行原样保留。[2][3]

本次本地A测试logits的4344个F64字与历史ROG A全部相同，预测也全部相同。这是本次实际后验观察，不能据此省略事先冻结的本地A配对forward。[3]

## 3. 分类门与精确LP残差分别报告

数值solver返回status0/success true/29 iterations，记录目标值0.015455830525542351。该数值返回不能自动证明精确最优性，也不能代替最终存储点的精确约束检查。

唯一RN32后的46条原保存LP约束全部有精确残差。仅索引5的一条约束为负，对应训练索引13的opposite-class保护约束；不是五条负约束。保存残差为：

\[
-\frac{36380107664685851}{1208925819614629174706176}.
\]

因此stored_exact_LP_constraints_all_nonnegative=false保持。实际train32分类门独立通过，目标正确且原正确行全部保留。不能将实际分类通过改写成原2^-20 LP reserve全部通过，也不能把reserve失败写成已经发生训练分类退化。[1][4]

原warning完整保存：SciPy报告threads与random_seed为未识别选项、会原样传给HiGHS。没有隐藏warning、第二次solver或额外舍入修复。

## 4. 参数身份

| 工件 | 字节数 | SHA-256 |
|---|---:|---|
| A NPZ | 11574 | 66cf56e03e51aece3c58726aef6c0ad500295b12b68cca0ac41832b740f000cb |
| A 368字flat | 2944 | 714ca062d35f826c557b1bcbebf074f2261c5948bb403f5c82b32a0079920aac |
| 候选NPZ | 11574 | 66ea2fe8de2a4b2554badef7f131b6edf765b213b9f9b3d517c40eebec6ad81b |
| 候选368字flat | 2944 | 23dfcc9fe544c621dacc3a871bfe7bc39d60a8e5aecbf1cbd4fac312b0989ae7 |

后置核验不导入NumPy或目标模块：ZIP/NPY格式原字解码核对六个数组的形状、顺序和完整flat；对已保存19个F32字用独立整数位映射核对F64提升，没有再次RN32。21个修改位置恰为声明支持，347个非编辑位置均一致。[3]

## 5. 执行与费用

根唯一派发f09e39/session75181，原终态51d0ac exit0。父记录1次child launch，child returncode0；unknown、timeout、stream cap均false。27件冻结输入/源码前后hash一致；file/network denials均空，输出集合没有missing/extra。[5]

| 范围 | CPU秒 | wall秒 |
|---|---:|---:|
| 唯一highs-ds调用 | 0.002949374000000393 | 0.004114309995202348 |
| worker内部起止 | 3.455518025 | 3.5879999750031857 |
| 子进程真实wait4 | 3.584435 | 3.747150064999005 |
| 父进程，包括归档 | 0.23698797500000002 | 父总wall 3.9889114299876383 |

child CPU是保存user1.917886与system1.6665489999999998的后置相加。worker与solver均是child内的嵌套范围，不能重复相加。父总wall已含等待child，不能与child wall相加。

运行时前后检查4141个绑定文件，共8282次、553528130字节；这些来源检查成本完整计入。8次fenv快照的RNE/control bits通过；109个executable mappings前后保存记录一致，两个OpenBLAS池均为1线程。模块清单从655至656，保存origin均受冻结inventory/源码约束。

14条事件完整有序，候选冻结和训练门先于两次测试。RESULT内evidence_files_written=23是最后几次写入前的快照，实际完整科学文件数为27；两者分列，不把快照冒充最终工件数量。[1][3][5]

## 6. 后置核验与留存范围

原ZIP61成员，含60个retained原件共2902602未压缩字节及manifest。全部成员与原目录逐字一致，全部SHA匹配原manifest；输出index、参数、2172配对、事件、调用计数与原工具终态均完成关联。

原归档547360B，SHA-256：
a1ce15bca9b44357c96074b71f180188588fc6eeab566eb2a8935bc47ea47069。

Library：libfile_fde3_f-663c47d06c4481918ab05b7c5521627a_8da960a3c0b48191a74898256d846263，v0，xattrs已回读。

本次after-only只有保存字节、整数身份与保存标签/预测核对：0新forward、0LP、0RN32、0候选、0rank/nullspace/投影计算。后继研究先讨论固定训练H1下最小L2代表的数学与源码边界，不用本次test labels挑新解，不在旧请求中追加求解。

## 原件依据

[1] RESULT.json，6689B/c07b72e614efa0ae96916ecbfd4e0c8a94a2a0aab324303e1a071ef8c37ce927。  
[2] TEST_PAIRED_REPORT.json、ACTUAL_TRAIN32_GATE.json、ALL_TEST_PAIRED_ROWS.jsonl，逐件pin见ALL_ACTUAL_FILE_PINS.json。  
[3] AFTER_ONLY_COMPLETE_REVIEW.json，7214B/faaea944ecd3d72283e3bd7777ee96ff431995374994a7b7cad7a764e031b2e1；复核器只用标准库。  
[4] LP_00至LP_03及PROPOSAL_FINAL_RECORD.json，保存原问题、唯一返回和精确残差，不重算。  
[5] PROCESS_RECEIPT.json，8738B/0ff2b078e68c9c516c222a86b89a643756781ab31735a5e9cd0bf339cfdf1545；根工具原件3681B/213dbbc226adfabfd6601885fa317322e7fc3fdc8c9f4a7adb6a727f3674e7c2；根准入9616B/b8c195d14c5fc75987ba78374e020377de89a5ffae8ed179c35be70c088f37d7。

