# R355 联合输出律：实际有限菜单

一次固定实际完成，211/211检查通过，234条TRACE完整写入并fsync；19件冻结源前后身份相同。9件科学文件加部署receipt共10件原件完整回读，逐页/全文件SHA和最终receipt与H退出0/完整stdout接合。

| 案例 | 联合原子 | 均值 | 方差 | 说明 |
|---|---:|---:|---:|---|
| COMONOTONE_2 | 2 | -1/2 | 1/4 | 同边际，score严格低于counter |
| COUNTER_2 | 2 | -1/2 | 0 | score精确-1/2 |
| BINARY_4 | 5 | -1/2 | 1/8 | 完整cross covariance与7/64费用 |
| COALESCED_3 | 2 | -1/3 | 1/9 | 零质量和重复值/CDF合并 |
| INTERIOR_2 | 2 | -129/80 | 9/16 | score包住-67/40，simplex gap上界2^-161 |
| MAX13_4 | 13 | -3/2 | 7/8 | 完整13原子与投影 |

内点NDU最优值误差上界2^-162；最优性由预先给出的解析严格凹证明和完整simplex support支持，没有候选搜索。方向DΦ=-69/80、DU=-69/160均被P160区间包含。负权重在sqrt前按指定错误拒绝。

实际ROG/Python3.14.4。正常Colab qiqian两次计划均ACCOUNT_OR_REQUEST_BUSY；Kaggle三个配置账户均HTTP_ERROR，原件保留在ROUTE_ADMISSION.json。未声称云上成功，也未复用其他pending/unknown任务。

计数：5共同分位、6joint、6moments、7score尝试/6完成、6sqrt、1方向、1拒绝。模型、反向、H逆、优化、抽样、采用均为0。26498次显式Work、最大325位；科学约0.215秒、owner约0.256秒。逻辑Work不等于硬件指令或长期训练。

Root收集后一次external_counts检查误用了JSON键序，逐字段核验后闭合；格式失败保留，科学未重跑，原结果未改。

本结果覆盖固定有限联合律端口和方向/误差界。真实共同任务、动态条件联合律、全模态神经训练、HIA13原子布局仍需独立完成。R356活跃集和锚定Bellman未在本菜单执行。
