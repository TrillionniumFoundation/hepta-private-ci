# 并发PFT异步HCSN保存记录的独立算术复核

固定原始提交：2da669945b4c58f18825242166d84dc0fb23ea94；研究分支 research/pft-joint-transport-20261229-9712。原结果属于该并发分支。本目录新增标准库算术检查，没有重跑金融图、导数、求解器、云实验或训练。

## 结论

6组检查通过：冻结输入及49个预条件系数、27个状态及29个完整区间回执、中心准入、26笔混合陈旧更新、两个诊断停止点、完整逻辑字节账。共203个函数区间来自原执行；本复核确认这些保存区间的线性组合与舍入逻辑，不重新证明其函数包含性。

第13笔后的根距离上界4.675088218573078e-10未过1e-10门；第26笔2.2009087678650662e-14通过。最终先验包络6.428571558571428e-7仍较宽。实际最大坐标误差1.7070839596980558e-15；完整逻辑编码171103字节。其物理执行仍是一进程、七逻辑owner。

精确Fraction检查wall为0.078807521秒，CPU为0.078804125秒。时间是本地保存算术，不与原Colab科学执行12.90551秒混用。

## 来源与复现

源根目录：research/pft_stable_transport_20261230_9712/hcsn_async_baseline_colab_v1/original/

将固定提交的以下四份原始文件放到review_async_transcript.py所在目录，使用Python标准库运行该脚本：

| 原始相对路径 | 复核本地名称 |
|---|---|
| actual_colab_v1/artifacts/result/CORE_TRAJECTORY.json | CORE_TRAJECTORY.json |
| actual_colab_v1/artifacts/result/HCSN_PUBLIC_RESULTS.json | HCSN_PUBLIC_RESULTS.json |
| fixture_root/tools/hcsn/feature_window_inverse_20261230_r2/DESIGN.json | DESIGN.json |
| TARGETS_ORIGINAL.json | TARGETS_ORIGINAL.json |

输入字节数和SHA256保存在ROOT_ASYNC_ARITHMETIC_REVIEW.json。脚本不导入原核心实现，不使用mpmath、NumPy或SciPy。

## 数学范围

此检查条件性使用历史整盒收缩界q=3/10及其已声明的mpmath格式化加宽假设，也条件性使用保存函数区间的正确性。固定目标、局部盒、坐标尺度和可辨识图不变。根距离由完整预条件残差除以1-q得到。七个观察都在同一混合读向量求值，恒等项采用该向量的owner坐标；这避免将“当前恒等项+陈旧函数残差”冒充已证明的固定点更新。

一次完整图观测不是一个廉价标量函数。此复核未计量网络，也未证明节点诚实性、同质量加速或一般大模型权重可识别。

## 保留的复核器失败

首版把公共final_bounds摘要与完整diagnostic比较时，只去掉observation_index而没有去掉state，因此在已完成逐笔算术核对后触发字段集合不等。公共摘要本来不保存state；修复字段选择后原输入全通过。首次退出码、源身份、错误、后续准确改动和成功运行均记录于ROOT_REVIEW_EXECUTION_HISTORY.json。未修改任何科学输入、目标、精度门或原执行结果。
