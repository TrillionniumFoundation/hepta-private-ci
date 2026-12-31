# 五组 head 回放：冻结实现与资格独立审查

2026-12-30。审查方式是本地源码、已完成合成资格、冻结协议及既有候选 manifest 的只读核对。审查者没有派发真实回放、运行模型、改动输入或修改协议。

**结论：最终冻结版本通过独审，未发现阻止既定唯一 2080 批完整矩阵的代码或输入绑定缺陷。此结论不是实际矩阵已经完成、候选已经改善质量或生产资格通过。**

## 工件绑定

| 工件 | 字节 | SHA-256 |
|---|---:|---|
| EVAL_PROTOCOL.declared.public.json | 39,660 | 544abdda0f587ea01fb2497756b472e36d6cf5155ed4b8c234d08cfae929faaa |
| EVAL_RULES.declared.public.json | 28,309 | e105113843a3fb1592c9a074859771937d4fac31995ffd73dce0588b4d30f125 |
| run_head_eval.py | 20,525 | 247daba79ed3d382e6d6bb3491860af41263997ae99c135d5a9e2c03c712382c |
| g_model.py | 7,193 | 40fa5f487f70f39d6c4bb0c8cccf7554550a9da50a5cb98daf0186d0f5c00c97 |
| g_data.py | 4,977 | 62474671d6aa9c7ff7ff514b1b3d98abaa3a0dffeffbe7884378a64765b5ef72 |
| test_head_eval.py | 8,489 | 35ad2ec3fe64354478f8cda6b96293717b54c5c5c00be88a3213ee8ebbff5575 |
| QUALIFICATION.original.json | 1,934 | 4c9da817cd7f7b2cee38dbaeaf74cb6a4b62166f1777c64326ec27b24d85f3bb |

协议中的11个本地 source pins 全部与实际文件相符，纯 AST 解析通过。没有把 AST 解析记成模型或数学实验。

## 资格确实绑定到执行版本

五项合成资格实际 PASS，40次 synthetic Predictor 调用，0真实 checkpoint、0真实 Predictor、未读取真实五组数据。覆盖任意全头替换／恢复、signed zero及非有限拒绝、安装后身份错误的恢复、共享 storage 拒绝、调用上限及 hook 清理。调用上限测试预置计数到2072后实际运行8批；没有把它报告成实际执行2080批。

最终入口显式读取已哈希资格，要求 PASS、tests_run=5、真实 checkpoint/model调用均为0；资格列出的 capture_io、scalar_arithmetic、edit_scalar_math、g_model、测试文件五个 source pins 与实际执行协议完全一致。postcheck 再核对资格字节。较早未显式解析资格的草案已被最终版本替代，原观察不作为当前阻断项。

## 只读清单与数据版本

附加清单为 **51条、51个唯一标签、51条唯一路径**。其中24个候选、10个PCM/长度文件和17项资格／协议／结果／manifest均已逐项核对；另由原 A inventory 绑定原 CURRENT、原始数据、源文件及运行环境，不把51误作全部原件数量。

24个 payload 的路径、长度、SHA逐项等于已保存 `CANDIDATES.original.json` 的记录。该manifest为27,021字节、SHA `8bf0a05067f2fe320e3e5bf5b84a3c8c3bee15c05c3e3e8d5e1c87a296f6f895`，与协议完全一致；它绑定的 solve result 为111,592字节、SHA `1e25fc9cc84bbb20cbbf05f16cbfa22c8ac60737bf69013e1038377b61661377`。

清单完整覆盖 solve protocol/result/candidate manifest、evaluation rules/资格、C结果与协议、D结果／协议／lineage manifest、E manifest/成员/准备结果／协议／科学计划／预处理资格／postcheck，以及五组各两个数据文件。E manifest、PCM、长度、64成员及准备结果五项摘要与求解前已冻结的 future_evaluation_contract 完全相同。

`g_data` 对每条PCM记录重新核对摘要、有效长度和补零区，按原确定规则规范化；TRAIN/validation/test与原规范化身份一致，external与其manifest身份一致。PCM16除以2^15在这里经float32再转float64是精确的二进制转换，不改变这些数值。保留原development、项目内已暴露lineage、跨来源单speaker且历史不完整等标签。

## 安装、generation 与失败恢复

安装前检查两个选中参数独占完整contiguous storage且不与其余参数共享storage；安装后完整selected/unselected身份及全部2,129,920字节payload必须相符。原模型参数对象与不选中版本保留。

实际runtime generation重新哈希父代、method、完整payload SHA和整个speech Predictor的预期参数／buffer身份，必须不同于父代；manifest中的旧generation明确记录为artifact parent。原image参数由父代及完整CURRENT前后身份绑定，image边际固定且不新做image forward。

`edited=True` 在进入安装前设置，安装／评价任意异常都会进入finally；finally先恢复两个选中张量，再尝试五组完整恢复回放。即使deadline导致后续恢复回放失败，参数恢复先于受guard限制的forward发生。错误及restore_error保留，不能转成成功。hook在replay的finally移除。若恢复后完整h/z/reconstruction/Y/MSE有任一字节不同，矩阵失败。

## 计数、质量与范围

每臂5组原始回放40批，加6候选×(40候选批+40恢复批)=520批；四臂合计 **2080=160原始+960候选+960恢复**，24次安装、24次恢复、4次CURRENT载入。入口最后要求attempt/completed/restore计数逐项精确匹配；全局forward cap在调用模型前检查。0gradient、0image forward、0原checkpoint写入。360秒内部deadline与390秒外部envelope保持既定上限。

模型输出通过实际Linear/Tanh hooks绑定完整Predictor返回对象；候选上游h必须与同组原始完整回放逐字相同。真实target和mask交给固定原terminal计算Y；不会用可编辑value头自报分数。F区间针对实际binary64 Y字独立精确聚合，七种方法均保留，零输出还要求实际reconstruction全为零。source identity仅作为source=target的输入回用上界，不计权重学习成果。

实际五组MSE、NDU、泛化限制及回滚完成情况仍必须由唯一真实矩阵结果独立核查。本次独审没有读取或预测这些新质量结果。
