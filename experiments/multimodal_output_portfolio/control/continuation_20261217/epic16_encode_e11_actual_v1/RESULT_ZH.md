# E v11 全部原件与编码向量验收

正常作业 1a28cf58bac-774e-78e9，request digest 76225c8f7ade6a9282028617994be658f6e82c569e665413b57a94261644840d，实际 succeeded/0、无 timeout/cancel，完整 stdout 1287 B、stderr 465 B 均非截断。编码 source closure SHA256 5801486f0a43fc245ce9667ff7bb04eba383a4e953e2df38dea0f0ef1cd887b5；bank manifest SHA256 909d479dfe4b72615bbafa36ea5973dda1266cf816abdca74e978b0226fa644c。

## 实际结果

64 次实际 forward 均完成，16 个 packet；原 hook 为 audio 16、language 64、vision 32。294 completed_files 加 result 自身合为 295 件 / 2,767,770 B，本目录 originals 保留每一份完整原字。ROOT 1358 项原件/结构/数值谓词全通过，详见 ROOT_RECEPTION.json、ROOT_CHECKS.json 和 VECTOR_METRICS.json。

接收端核 87 份严格 JSON、64 个 raw/unit 向量记录、98,304 个有限 F32 词、16 个四模态 concat 的完整字节相等。unit 向量 F64 point 范数最大偏差 1.5717262602521487e-7，原记录范数与接收复算最大差 8.881784197001252e-16；64 份 raw/unit 半区 SHA、原 input_ids/attention_mask 的 int64LE 词 SHA 均匹配。完整 processor tensor/hidden state 未在接收端重新执行；没有重跑 encoder、codec、随机生成或训练。

参与者 16 个不同，8 train / 8 eval；输入和目标的角色/源媒体 provenance 与 P 原件相同。实际 144 个 P 拷贝、5 个 source/runtime/model evidence、15 个模型资产 before/after 与 10 个 Transformers 文件身份均按完整原字段核对。资产文件不变不代表额外取得 in-memory parameter hash。

## 接收链

140 件由正常 native 文件读取取得，余 155 件由独立纯字节复制 job 1a28d0b8773-774e-79c4 正常 succeeded/0 取得；后者 52 个 transport parts 已完整校验并重构，所重构的完整原文件现保存在 originals。复制 manifest 保留全部 part 与原件身份，无须再次生成科学结果。旧 all295 复制 job 1a28d037079-774e-796e 的历史仍 unknown，future fence 不证明过去未执行或当前全机静止；后来的确定接收不改写旧状态。

## 成本与结论

E 自报 wall 449.03680709470063 s、whole process 449.0658083371818 s、CPU 442.13829499999997 s、Linux process high-water RSS 5,146,935,296 B；峰值不是独占工作集，也不覆盖历史安装/传输、训练或部署费用。正常外层为 600 s / 12 GiB / CPU100 / nice5。

实际加载参数计数 744,371,488；API safetensors 计数 744,371,512，差 24 尚未解释，两者原文均保留。加载 missing/unexpected/mismatched/error 四列表为空。

此结果关闭该固定 E bank 的完整原字与数值接收。原结果 accepted=false、training_executed=false、natural_semantic_quality_established=false、portfolio_improvement_established=false 均不改。ROOT receipt 的 ready_for_normal_training_admission 表示后续正常准入可用的资料齐全；不表示后续训练已运行、producer 权限成立或共享神经参数达到最优。跨文件 atomic snapshot / readonly lease 未建立；后续 parent 必须再次实际读取并核外部原件。
