# R353 初态重新居中：Root 源码准入

状态：固定源码已审阅，新的科学入口尚未执行。

## 已核对的数学与接口

原八个初态的 P160 z/alpha 端点、同一 q、law、fee、clock、targets 和旧64个候选界固定。新增 binary64 helper 只建议五个有限非正中心；原 P160 残差核仍以全部原区间为目标。任意中心的误差界来自正斜率下界和向外取整残差半径，不把浮点符号当作根包含证明。

完整最优界保留 [value.lower, value.upper + full20_support_gap.upper]。不删除 Gamma，不与旧初态界取交，不筛选 seed、半径或负结果。旧64 context /32 split 原记录继续保留，新分类允许所有符号和未决。

Root 已全文审阅 point_centers、recenter_saved、recenter_prior、driver、owner、protocol、LAUNCH，以及理论、接口、预算与源差异说明。另以保存字节执行231项身份接合：108成员、全部32差异行、21个未改 runtime、私有32成员和31成员 freeze 一致；没有导入候选或预跑新数值核。

## 固定菜单与资源

40根，每根64步、两端点和一次最终观察，共2680次 H 观察、2560次二分更新；8次新 P160 forward、40个 residual enclosure。新增 NN、控制优化及旧候选重放均为0。全20维支持差距必须重新计算。

完整点原语菜单为192次 expm1、8次 sqrt、2680次 log1p、2680次 sinh 或 exp、最多40次 nextafter、256项质量平方、160项费用和224对方差。科学480秒、收口580秒、alarm590秒、正常私有 profile600秒；CPU550/560秒，内AS1GiB，每seed2M/全局4M Work、4096位。达到任何帽保留失败前缀，不自动重试。

四个私有输入合计5,083,885 B；原三归档的固定逻辑读量合计98,839,563 B，在各自声明帽内。27 runtime、freeze31、private32、managed35；成功菜单应产生23输出、59归档成员，实际完成情况必须以新回执为准。

## 实际路由与尚待结论

本次刷新后的正常 HeptaRuntime Colab evaluate 已完整成功回收：qiqian、sunfo、tomas 均 ready=true、active_runtime_count=0、profile_binding_ready=true。Kaggle 三账户仍为 HTTP_ERROR。拟选择正常 Colab tomas 和 private-ml-cpu600-as16g-art96m-v1；新 plan、私有 manifest 和实际 collection 尚待绑定，旧任务成功不能冒充本次成功。

当前没有新根、新初态界或改进分类。adopt=false，公开 eval 已观察，物理成本未标定。此准入允许固定菜单执行，不证明神经参数全局最优或物理多模态质量优势。
