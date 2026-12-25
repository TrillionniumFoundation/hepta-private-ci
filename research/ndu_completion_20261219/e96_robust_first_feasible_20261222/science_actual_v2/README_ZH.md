# 九门首次可行：实际结果

原物理 H 已正常退出，完整持久终态及双 EOF 均确认。外层 RESULT 原字节分为三件 base64；解码后按编号连接，长度 1238578 B，SHA256 见 RESULT_INDEX.json。三份 selected SUMMARY 同样保留原字节；MANIFEST 记录完整运行的435件输出，本文交付的是已列原件与独立审阅材料，不能据此声称所有二进制原件已逐件下载到 Git。

固定种子7103、8207、9301分别在k4、k6、k4首次通过原五门和固定epsilon四门。原10槽不改、新跑7槽、剩余7槽未运行；全部新拒绝与旧均值接受但鲁棒拒绝的结果保留。

分布集合是 (511/512) uniform_512 + (1/512) simplex_512，eta=5。Root重新对三selected的均值差、Armijo、hard support、512对ratio端点、全部max ties与无新log界进行1650项确定性检查；独审对37件7517224 B原件完成7382项检查。两者复算范围及未重新解码全部NPZ/trace的边界见各自报告。

本轮3654次前向、2317595392注册Linear MAC、0新reverse；既存9216次reverse和历史4303770112 MAC另列，reverse_MAC未知。当前改进很小且许多单个输入的指标下降；不推出逐输入Pareto、未见数据泛化、全模态训练完成或全局最优。production_adopted与real_holdout_qualified保持false。
