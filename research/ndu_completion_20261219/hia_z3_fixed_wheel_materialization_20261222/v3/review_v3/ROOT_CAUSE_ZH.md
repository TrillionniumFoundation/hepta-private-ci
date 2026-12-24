# v2 实际 metadata 误拒与 v3 精确修订
原H1a2a6c6a494-d253-19095，digest32647a3a594abacdcf33ff704ce8d327673e5b390db1f2c87531695b70dab428，Root实际exit1、完整持久终态确认、1118B stdout/0B stderr双EOF，not timed/cancel；不重放或改写原结果。
原RESULT路径为/home/qian-qi/.cache/ndu-hia-z3-fixed-wheel-materialization-282018167c22-v2/run_v1/RESULT.json，5810B SHA0fd37ec660226826bbba6de6a2fed00a1106aa9bd4f20aae91827852e10f1f5e。首错wheel_bytes.py153：Requires-Dist==[]，规则no_automatic_dependency；new_http_gets/body=0，source/parent首末相等。
实际METADATA完整602B SHA f71f14e601ac0a1142e70c872cfe192b072eac897fceaf5def8de04b3e710f58，唯一声明为importlib-resources ; python_version < "3.9"。此前把“无active依赖”误写成“无任何依赖声明”，v2源码静审未消除此事实缺口。
固定解释器完整SHA52e0a13e…且main既有版本门为3.14.4。v3保留完整声明，helper再次核3.14.4，并用(3,14)<(3,9)得到false；不是忽略依赖/只按版本号放行，也不请求下载importlib-resources。
原44文件每SHA/size、51条目录语义及完整RECORD不改。完整官方metadata/RECORD逐字段静态对照见ACTUAL_METADATA_REVIEW.json；实际v3全site最终验收、probe和Native均尚未执行。
原v1、v2所有冻结源码、原H失败、原下载与partial site不覆盖。v3在新根create-only，零GET并绑定两次原失败。Root独占发布和执行。
