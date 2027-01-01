# Dec9 正常 Colab 环境核验：实际已完成

一次标准 plan/execute/collect 已闭合，云端只提交一次；平台已停止执行，产物完成校验并正常释放本次 owned runtime。没有加载模型、数值包或数据集，也没有训练。原 metadata JSON 34,803 B 的 SHA256 为 6cdabee6282e3f96eae5f573032fcd38ce4ac8dd400ff3919fee7bbe9187a332。

当前 Colab 为 Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、SciPy 1.16.3、Torchvision 0.29.1+cpu；CPU affinity 为两核。可见系统可用内存约11.7 GiB，但未读取到 cgroup 硬上限，不能把它当独占内存保证。旧ROG的92文件位置/身份均未匹配，旧环境资格不复用。

计划原稿错误地以为省略 resource selector 会选择 PUBLIC_ML；安装源码明确其选择正常 legacy-600s-32m-v1。修正文档在 execute 之前封存，原计划与源码未改，未创建第二个计划或分配。60秒/512MiB纯metadata源、90秒provider、单一≤1MiB结果均在实际默认合同内。后续科学仍须显式冻结≤600秒的真实云合同与运行库，900秒ROG草案未执行。

执行器自审而非第三方数值复现；包版本由metadata读取，未声称Torch/NumPy已可实际导入。程序至结果fsync为0.955443秒，不能与此前0.948348秒前缀相加；完整准备/调度端到端总成本未测保持null。公开工具记录是白名单投影；原能力字段只在私有证据包保存。
