# signed-κ 原始失败前缀：独立接收范围

原作业 `1a2961a5430-d253-1580` 实际 exit 1，科学状态为 `INCOMPLETE_FIXED_MENU`。它正常发布了9件失败前缀，共405,901字节；这不等于科学菜单完成。本包只接收这些已存在的原件，不重试原作业。

## 检查内容

`receive_prefix.py` 核对全部9件的完整SHA、manifest顺序与字节总量、完整原MCP终态及ROOT运输记录。原INPUT和12份科学源码仅按普通字节读入，不导入、编译或执行。全部输入再做一次完整回读；输出写入独立的 `prefix_actual_one`，不修改原actual目录。

保存进度有8个功能例／13个输入词，native basis完成记录仅row0–24，共25条；current row为25。保存的native读取声明为前26行、86,020,792字节、416个block检查。33份norm记录各有5×299个整数bin，共49,335个结构检查。接收器只核这些记录的身份、数量、顺序和有界数据结构，不重算任何范数、网格分子、比例尺、梯度或矩阵；不将producer声明改称独立数值证明。

完整前缀没有2304项矩阵、solver、direction、F32候选或实际树。actual tree计数为0，没有新的真实质量、NDU或候选选择可验收。原baseline仍被明确记为三律共同κ不可行起点。

## 停止原因的边界

原异常为 `Limited("fixed scientific work time")`，栈停在 `exact_square_sum` 第141行入口预算检查。记录CPU24.340082509000002秒、wall240.49430156918243秒；原work wall240秒已到，CPU180秒未到。缺少逐阶段时钟，因此不能仅凭此栈定位scatter、IO或调度为根因，也不能声称新内核必定解决时限。

## 独立预算与结果语义

Data work固定6CPU／12wall秒；发布至8/9CPU soft/hard、16wall秒，RLIMIT_AS512MiB。单输入2MiB、累计读32MiB、检查200000上限，单输出2MiB、总输出4MiB。ROOT唯一启动，source作者没有执行接收器。

若本接收器exit0，它只证明失败前缀被完整接收：原science仍exit1／INCOMPLETE／0候选。不证明共同κ可行，也不证明不可行。若接收器失败，保留自身FAILURE前缀，原结果仍不改判。

## 保留但未执行的完整端点核心

同目录 `signed_endpoint_data_core.py` 为43,949字节，SHA256为9cba7c7b095bdf5848f4b944622bae7ef898fc6ec8cb7582359bf8c3e1384d9b。它准备四保护块原字复制、自由块F32 RNE、原96κ filter和represented-model双RHS检查，但未被本前缀接收器导入或运行。完整wrapper及三端点实际绑定尚未具备，不能把该静态核心当完整接收闭合。

单次二维整数scatter是后继等价实现候选；不修改本次冻结源／原件，不删48梯度、2304收缩、3端点或原门槛。性能尚未测量。
