# 原件、隐私与交付合同

本文件与PRE_RUN_PROTOCOL一起固定后继实际运行的证据范围。现在只有源码，没有任何本轮科学结果。

## 原件必须保留

完整输出目录包括所有成功/unsupported/失败case、8槽snapshot元信息、逐实际hook admission observations、owner与费用final、native每次INPUT/OUTPUT/stderr/RECEIPT/VALIDATION、永久selection seal、Decimal参考根和每动作/状态判定、20 owner拒绝、37接口拒绝、每成功NDU重复plan拒绝、收费native失败及两次禁重试、bear crash/恢复原DB与进程stdout/stderr/receipt、独立terminal审计以及各entry/resource/source/input回执。

任何已写原件不可原地补passed或删除负结果。SOURCE_HISTORY保存预审发现的API/取证修正；这些只发生在源码资格之前，不冒称此前运行失败。已冻selector V1/V2与data原件均不改。原native初receipt W=null与后续VALIDATION的已确认W分别保存；不能用后者覆写前者，也不能用重复factory history累加调用。

对于普通异常，保存首异常和当时能取得的owner/counter/history。failed/full_setup/W等未知值为null；若native输出保留失败，不从别的case重造。硬kill时不能保证尚未提交的实际工作精确恢复，须明确。transport必须先终止自己的完整进程树、等待无可执行后继，再做完整hash和归档；本包launch仅管自己的直接child，不冒充全树supervisor。

## 公开与私有白名单

可公开的本轮原件仅包括：完整冻结科学源码/协议及输入身份清单；source/environment/resource/entry/外层transport回执；JSON中的数值、费用、固定policy名、capture来源身份、原件SHA、拒绝和coverage结果；native输入/输出/验证作为有限数值模型证据；Decimal参考和终端像素误差统计。发布前应以显式path白名单封存，不凭后缀递归git add。

以下保持私有：全部原媒体/u8输入、checkpoint/PT/model_assets、任何owner.sqlite3及-WAL/-SHM、真实EMISSIONS.f32、fresh恢复输入副本、原state/outbox Tensor；接口拒绝的.input和合成bank fixture原件也保持私有，公开它们的身份与判断即可。不能因为JSON在private目录就漏收明确公开的receipt，也不能因同目录有receipt把DB或Tensor一并公开。

原输入数据和权重无需为本结果反复复制到公开包；其字节身份、实际访问角色和原有授权位置必须保留。其它历史实验计数不能混入本轮；本轮最多25条成功模型轨迹和11个native尝试，真实数量以原调用目录/计量为准。

## 源码内容量与运输门

每普通JSON最多4MiB，失败context1MiB；原native正常stdout8MiB、stderr64KiB、input2MiB；process stdout/stderr正常256KiB。超过正常日志帽也要保留已经取得的原字节并判失败，不能截成通过。单轨迹实际输出最多52288B；当前state/retained owner4MiB合同不等于整个SQLite历史文件或archive的大小保证。

完整source、结果、DB、WAL、private复制、原archive以及manifest都要计入实际磁盘/交付预算。外层transport的总artifact数/每件/总字节/FSIZE必须在actual RUN前独立冻结并真实验证，当前source不把纸面压缩估计当cap证明。平台保留artifact同样计入。归档或分卷只在同一个已批准job的合同内合法；不把多个job凑成绕cap的交付，不静默删失败/partial。

若实际结果不能按该路线承诺交付，保留完整私有原件及失败的大小/身份清单，输出route incompatibility而不是另跑科学。最终publication采用源码组各<500行、数字原件独立组和机械member映射，runtime保持唯一Git writer。
