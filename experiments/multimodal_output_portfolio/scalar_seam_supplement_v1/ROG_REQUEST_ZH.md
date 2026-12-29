# Carry seam 补充：单次 ROG 请求

SOURCE_ONLY_UNDISPATCHED；Root为唯一派发者。

科学包 8b820642ea6538798809de86eb529252a2dab581，205872 B / a07bc925ec778eeca45ccacfe5797f23db24ec05acb9885ea0390ab2b840ab9a。
SOURCE_FREEZE 46a9d718e32d2ca3ea1be3afde9477662ca86098 / dafd176710bc3174c73132956887ae9df0558a3c3d9f5baea7f35ae2392fc1ef。
INPUT_FREEZE 73727204122ff15b2351ebde862877c1d2cd9bf1 / 0ce84dd962fcf210ad6cd3a1bc12eb74a6133c16c8dba2f5733cefe74b1dce70。
原RESULT为32722fe35a582f50d94daf6be2b304ef8dc5c3a9，不绑定未来结果。

ROG_REQUEST.json为完整process_start参数，141084 B；stdin 118030 B，各低于256KiB。独占root /home/qian-qi/ndu-scalar-envelope-seam-282018-v1，key ndu-scalar-envelope-seam-282018-v1，现有venv /home/qian-qi/ndu-hcsn-graph-env-282018-r330-v1/.venv/bin/python，-I -B、一次runpy、0子进程。请求300s/CPU100/2GiB/nice15，内部60s仅合作门。

10个create-only文件为5Python、METHOD、RESOURCE_PLAN、INPUT_FREEZE、SOURCE_FREEZE和完整原RESULT。部署全字核pin/AST后invalidate_caches再运行；source/inputs目录只读。全部部署文件与Python executable前后metadata/hash保存；不猜历史Python二进制SHA，由Root接合其原资格。

新增10次core solve及一次2曲线点的价格曲率诊断。原h端点、Torch、encoder、analytic gradient均不重算。5跨区方向统一R(h)=2D(h/2)−D(h)，原容差不改。正常成功必须符合37项补充检查和16项事件计数。

原all_passed=false及102检查全部保留。supplement成功不把原101/102改为通过。科学输出PLAN、TRACE、RESULT；launcher存LAUNCH_RESULT及全部科学产物index，stdout给结果身份。Root回收完整H状态和双EOF日志，不以摘要替代失败。

异常保留首因、cleanup、当前方向/profile、已有端点与core完整trace；负检查继续固定菜单。最终结果写失败非零；已有root不写入；不重派旧key。300s硬帽覆盖部署、import、失败序列化及fsync，未收口就是未完成。

已完成33项科学源码静态检查及31项请求接合。0候选/参考/Torch/H执行；新数值待Root唯一派发。
