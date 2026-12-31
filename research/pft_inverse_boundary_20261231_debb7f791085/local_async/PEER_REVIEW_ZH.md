# local-v2 来源变更及实际轨迹独立复核

日期：2026-12-31。结论：**通过。本轮结果应计为 local CPU 独立复核，不计为 Colab，也不称仓库首次 actual。** 本审查只读取原文件并进行有理算术/哈希核对，没有重跑数值图或资格测试。

## 来源变更

原freeze：f2cdc7492e20a7627d72f1293be1a7c1ce4432ae105ac556abe95bb039dc2523。
local freeze：bc6d0ebf61f393af037321ec4d5e09aa92a864491b9a9790306bab190faa9671。

两份manifest均为33文件，非files元数据相同；31文件逐字节不变。PROTOCOL_V1.json与run_contract.py严格只替换provider_policy中的执行平台字符串。算法、限额、固定目标、依赖、进程清理及源身份守卫没有变化。原云包的ZIP与38个成员已按其原准备记录逐hash核对，原freeze仍在包内；记录保留prepared_not_executed和superseded_without_execution。外部Colab/Kaggle未执行的完整事实由父流程的云回执证明，本地包本身不能证明任何外部系统从未执行。

新资格回执SHA：ba0005b031492233e5ebecc5ab0594fa9a169cf327c1fc9d980f8889b8034e0c，绑定新freeze。已记录8/8控制、62次stub调用、0次真实图调用、0次actual。本审查没有重跑这些控制。

请求ID为pft-hcsn-async-debb7f791085-20261231-local-v2。授权、实际结果、外层退出回执和local provider_policy一致；旧文件名hcsn_colab_once.py不构成Colab执行证据。

## 实际结果

外层和子结果的所有保存产物hash一致；外层38个输入的before/after一致，子结果33个固定源均匹配，实际解包内容亦匹配。原A全部49项与clean_d2精确目标未变。

- 29次point graph尝试/返回，26个事件全部提交；27个历史状态。
- 逐事件重建混合历史、owner和延迟时间戳，核对观察输入；以Fraction重算更新区间、48位ties-to-even舍入及总误差。
- 所有本次保存的状态、混合输入和更新区间都位于已证明盒内；每步误差≤10^-14。
- 中心admission与q=3/10满足严格自映射条件，初始包络足够。
- 两个epoch都从原观察区间重新形成A(y−f)，再计算范数/(1−q)，不是仅比较保存的十进制摘要。

| epoch | 提交数 | posterior根距离上界（显示） | 与10^-10精确比较 |
|---|---:|---:|---|
| 1 | 13 | 4.675088218573077914709898227776819216102×10^-10 | 未达标 |
| 2 | 26 | 2.200908767865066168509849483977783390632×10^-14 | 达标 |

上述机器判定全部采用Fraction。最终公开结果、raw residual、转换后残差、posterior及物理坐标尺度转换逐项相符。

## q 的新补充证据

本次轨迹仍忠实保存原执行时display-guard措辞。新增BINARY_Q_RESULT区间证据和独立Fraction审查证明**同一图、同一A、同一盒**满足q<3/10，因而补强原轨迹使用的数学前提；没有改写冻结源或假称原执行读取了新区间证据。

## 退出与成本

唯一实际子进程退出码0；终态已收到、cleanup完成，无自动重试，无未决终态。完整wait4成本为：

- child CPU：21.556815999999998秒。
- child wall：26.447008528997685秒。
- peak RSS：19876 KiB。
- parent自身CPU前缀：0.863945149秒，单独报告。

core body、导入及child前缀均已包含于完整child成本，不能再累加。85条journal与记录一致；171152字节是逻辑编码量，不是测得的物理网络吞吐。

这是固定七参数解析HCSN观察图、一个clean_d2目标、单物理进程与七逻辑owner的成功轨迹，新增LLM权重数为0，physical_network_measured=false。它关闭该局部实际链路及证据口径的缺口；效率仍需同条件同步固定A等对照，不能据此宣称通用LLM能力或真实多机加速。另一工作流的云结果须独立保留，本报告未审计或改动它。

## 文件

ACTUAL_TRANSPORT_REVIEW.json保存完整核验结果，independent_actual_review.py可在不导入数值图的条件下复核。ORIGINAL_CLOUD_PACKAGE_PRESERVATION.json记录原云包保留检查。原始研究文件没有修改。

