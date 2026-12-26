# CoreWSP 三个固定 development fixture：实际终态与离线留存观察

## 原件和本报告的身份

本报告整理已经完成、已经逐字审阅的三次唯一配对实验。没有新增模型构造、梯度、forward、AUC 或候选选择。本报告不是三份完整原始归档的替代品。三次实验均已实际终态；随后执行器离线，一次 Library batch create 在第一个文件上传前因 exec-server HTTP 502 失败，没有返回 Library ID。恢复后应保存这些原件，不能重跑科学来重建。

完整原 OUTPUTS.zip：

| Case | Bytes | SHA256 | 原 work/control 件数 | 原字节 |
|---|---:|---|---:|---:|
| churn | 874294 | a55c477947e52d0e68b06eb8ec091f1e51a2090b764d7df9e8d5cd5098bbfd76 | 147 | 808014 |
| credit_g | 381400 | da755bea4eb65a970219cdb30b25f0cf13353882321f237e33709beb88e0142b | 17 | 374940 |
| blood | 792577 | a612e17c107b2b7ee8a615d09ec15c53f2f87f94831075b1c50b48adb70f49ff | 147 | 726304 |

原目录为 /home/agent/neuron_corewsp_environment_v56/paired_execution_v1/{churn,credit_g,blood}。全部311个 work/control 文件已经按各自 STORE ZIP、ARCHIVE_MANIFEST 和本地原件逐字核对；只读复核源码为 closeout_saved_paired_case.py，5973 B / e539c117298b3f9ad315138aee3cfd4c60f0fc96b5e3d7f122b960c771bbdfc9。

三份只读 BYTE_REVIEW 的实际输出分别为：

- churn：42950 B / 8d85c6199f7c828e88028166f9e400cc767f346a0637d9709db3acf661701fb6；工具 641708。
- credit_g：6193 B / fd993b2bde75a1dbf6bad808bde95ac9683da0327ac002fd024274ab89bdab1b；工具 84a7f3。
- blood：42901 B / dabb392ce3ece606396d57d3b92b1b7517a9715cec496aaf3a10b7894cfe7348；工具 93bc76。

这些是实际执行后已经完成的字节检查。离线时保留的工具响应只有检查结果摘要，不能冒充完整 BYTE_REVIEW 正文或完整科学原件。

## 比较合同

W 复播固定官方 program；G 复用该折相同 program 定义的 preprocessing 和 ReLU 架构，以固定 seeds 0、1、2 从独立初始化执行1000次 full-batch Adam。G 的训练标准化只来自该折训练数据，最后导回原 phi 坐标并调用原官方 forward。每臂逻辑冷启动预算为 S+W 或 S+G 不超过20 CPU秒，实际物理计算只有一次共享 S。这是同上限补充对照，不是两臂耗时相同，更不是原论文未发布 trainer 的 exact reproduction。

没有 early stopping、best-seed/iterate 选择或测试后调参。W 的五折预测和全部六项 AUC 在 G 开始前已经保全。历史 Agent 程序生成、开发、搜索与选择成本未测，不能记为0或把本次 W replay 当作端到端新生成费用。三个公开 development fixtures 不构成原论文全部任务复现，也不提供 HeptaTrader NDU 或交易收益结论。

## 总体结果

| Case | 实际结局 | W CV AUC | G 三种子 CV 均值 | G CV 范围 | W pooled AUC | G pooled 均值 |
|---|---|---:|---:|---|---:|---:|
| churn | 两臂完整完成 | 0.9267693756411562 | 0.872173119447587 | 0.868042872024524–0.8792755047328724 | 0.9097471665472306 | 0.8566509297958508 |
| credit_g | 第二折 pre 一致性检查拒绝 | 未计算 | 未训练 | 不适用 | 未计算 | 未计算 |
| blood | 两臂完整完成 | 0.750309877955759 | 0.7501676519196542 | 0.7440956331045003–0.7575967772692602 | 0.7466497125165856 | 0.7444935869084476 |

三种子均值是保存的三个独立结果的汇总，不是平均预测后的 AUC。Churn 在这份固定合同下 W 高于三个 G 种子；Blood 的 W 与 G 均值接近，G seed1 的 CV 和 pooled AUC 高于 W。因此不能声称 W 对所有种子占优，也没有由这三个任务建立统计显著性或普遍算法优越性。

## 所有保存的 AUC

### Churn

| Arm | Fold0 | Fold1 | Fold2 | Fold3 | Fold4 | CV | Pooled |
|---|---:|---:|---:|---:|---:|---:|---:|
| W | .9105263157894737 | .9574468085106383 | .8723404255319149 | .9414893617021277 | .9520439666716263 | .9267693756411562 | .9097471665472306 |
| G seed0 | .8692385413796271 | .8534681222383127 | .8607908049397411 | .8792590388335069 | .8832484005356346 | .8692009815853645 | .8696893624786907 |
| G seed1 | .8695508404519151 | .9240837696335078 | .8512033179586371 | .8270160690373456 | .8683603630412141 | .868042872024524 | .8580680889197494 |
| G seed2 | .8887480481307982 | .9125357394823809 | .8537048058324654 | .8383518077667014 | .9030371224520161 | .8792755047328724 | .8421953379891127 |

所有五个 W 对应 fold 的 preprocessing、weights、bias 与原已资格官方 fold model 逐字相同。每折 input_width=9、hidden_widths=[3]、depth=2、params=34、nonzero=19、pre_values=34。五折训练/held-out 行数为2665/668、2666/667、2667/666、2667/666、2667/666。

### Blood

| Arm | Fold0 | Fold1 | Fold2 | Fold3 | Fold4 | CV | Pooled |
|---|---:|---:|---:|---:|---:|---:|---:|
| W | .78125 | .7453399122807017 | .7214912280701754 | .7754934210526315 | .727974828375286 | .750309877955759 | .7466497125165856 |
| G seed0 | .7979714912280702 | .7516447368421053 | .7357456140350878 | .6567982456140351 | .7783180778032036 | .7440956331045003 | .7380141530296329 |
| G seed1 | .7891995614035088 | .7450657894736842 | .7648026315789473 | .7088815789473685 | .7800343249427918 | .7575967772692602 | .7537593984962406 |
| G seed2 | .7941337719298246 | .7335526315789473 | .7450657894736842 | .706140350877193 | .7651601830663616 | .7488105453852021 | .7417072091994693 |

所有五个 W 对应 fold 的 preprocessing、weights、bias 与原已资格官方 fold model 逐字相同。每折 input_width=9、hidden_widths=[19]、depth=2、params=210、nonzero=106、pre_values=55。前四折训练/held-out 行数399/100，最后一折400/99。

## 成本分层

以下都来自原保存计时，单位秒。worker、entry、wait4 有包含关系；不能相加。parent 是另一个进程的自身成本。wall 测量边界与 CPU 不同，不能用数值大小颠倒解释执行顺序。

| Case | S CPU | W CPU | G CPU | S+W 逻辑冷启动 | S+G 逻辑冷启动 | worker CPU | entry CPU | child wait4 user+sys | parent CPU 增量 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| churn | .115700802 | .016001328 | 5.711576905 | .131702130 | 5.827277707 | 6.043278127 | 9.689538053 | 9.898243 | .133725063 |
| credit_g | .108010572 | 未开始 | 未开始 | 未完成 | 未完成 | .204012634 | 3.963069965 | 4.184199 | .079968322 |
| blood | .095782022 | .008002843 | 3.547903342 | .103784865 | 3.643685364 | 3.900201205 | 9.813108965 | 10.103205 | .168938517 |

Credit-g 的 S 计时是已结束记账块；失败块和收尾仍由完整 worker/entry/wait4 CPU 覆盖，不能把 S 当作其全部尝试成本。

Churn 的 S/W/G wall 为 .114872454/.015400348/5.728115550；worker wall6.057530546、entry9.75147231399751、parent10.027218928。Blood 分别 .095575936/.007227437/3.577177392；worker3.933173495、entry9.981237651998526、parent10.896564714。Credit-g worker wall .204376088、entry3.970889268995961、parent4.250963262995356。

child wait4 最大 RSS：churn166956 KiB、credit_g163668 KiB、blood163428 KiB。完整 runtime 逐字校验、导入、producer 验证、关闭流不隐去，但也不混进只计某臂核心算法的费用。全局源码/安装/历史研究成本另列。

## 实际调用账

两个成功 case 各自：5 official builds、5 reference loads、15 G 初始化与 fits、15000 Adam 更新/梯度前向/反传，15最终训练前向、15内部 held-out 前向，5 W +15 G 官方前向，24 AUC，15导出和20模型读回。显式训练/held-out phi 各5次，官方 forward 内隐式 phi20次，总30次。

Credit-g 实际为2 builds、2 reference loads、1模型保存读回；G fits、Adam、held-out forward 和 AUC 均0。三 case 累计是12 builds、30 fits、30000 updates、48 AUC，不能使用计划上限15/45/45000/72冒充实际。原13参数资格未重跑。

Churn 与 Blood 的梯度训练行访问计数分别39,996,000和5,988,000。两任务标记的 nominal dot terms 分别1,199,880,000和1,137,720,000，是源码名义算式账，不是硬件实测 FLOPs。Adam 坐标更新分别510000、3150000。

## Credit-g：已知事实与证据缺口

原任务在第二次 run_build 返回后，canonical_pre(current fold1) 与 canonical_pre(original corresponding fold1) 不相等；这个断言位于写入当前 fold1 model 之前。原错误为“fold-specific pre differs from the qualified corresponding fold”。完整 body 为 UNQUALIFIED_PRESERVED_PREFIX，整体 success/scientific_completed=false。

实际留存仅有 fold0/written_model.npz、fold0/positions.npz、fold1/positions.npz 和原 runtime/binding/event/result/manifest/closeout。当前 fold1 preprocessing 和 weights 没有写入。不能重建为“过去保存的值”，不能猜具体字段、ULP 或原因。

fold0 整个 NPZ 与原 ref0 的 SHA 相同：
91077478da08ecb5403828cbbf082fba0422ac6d404065de21b54f09c133f0e8。
原 ref1 SHA 为 ae285a719db98aef779851b46e11c3e31ac3be02f183486708881ed773ee1ff6。两原 reference 本来来自不同折，它们互不相同不是这次失败的精确原因证据。

原 program 为2426 B / b8a85f122ea58fb85f2b0a1f87b8de2276bed434c78a502f3a62e8f31fd96635。其 pre 的可能来源包括列的 dtype 路由、categorical keys、平滑 WoE 中 np.log 的结果、连续列 np.quantile 边界和离散列 unique 中点。这里只是源码中能产生 pre 的位置清单，尚未定位这次失败的实际字段。版本差异也不能单独证明原因。

两 runtime 前后记录完成、denials=0；全流程未完成是 body equality gate 失败。不能把它描述为已经观察到的包加载失败，也不能放宽旧相等门把失败改成复现成功。

后继将是独立冻结的单次 fold1 构造诊断：原数据、程序和 fold1 training subset 不变，先完整保存 pre/weights，再比较。新增最多1 build，0梯度/forward/AUC、0其他fold。该后继尚0执行，不改变本次2 builds与失败的历史。

## 输出边界

实际 RUNTIME_BEFORE 为104751 B（Credit-g104755），AFTER为243028 B（Credit-g243032），均低于单文件1MiB；所有科学原字均低于3MiB总限额。Churn/Blood 的 scientific 文件各140件，Credit-g10件。此前担心 runtime metadata 的3004 pins会复制进输出；实际输出保存的是有界计数/摘要与真实 loaded modules，原1.17MiB完整 pin manifest仍作为输入。实际通过不是无界任意未来模块图的容量证明。

完整归档及 source/protocol/实际运行身份仍需全部保存。该说明不把源码/摘要永久保全冒充原始 model、预测、OOF、optimizer trace 的永久保全。

