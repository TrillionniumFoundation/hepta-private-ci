# 原 native 10 秒预算的口径澄清

本说明追加于原64件 source freeze，不修改其源码、协议、请求或预算。

`max_native_wall_ms=10000` 是官方 context 的共享 native 预算，不能解释为每次调用都会得到新的10秒额度。source wrapper保留原参数键和原预算扣减实现；admission baseline/candidate 与后续owned调用都必须服从同一新context的实际剩余额度。单个子进程的上限不等于新的可消费总额度。

完整成功路径新增2次非候选 admission Core、2次非候选 admission borrowed native，之后最多2次实际候选owned native，共最多4次native。失败或未知不自动扩大额度、不新建第二个context续跑、不重复调用。

新context总wall仍60000ms；父CPU45/65、alarm60秒、H外限75秒、512MiB不变。本说明仅消除文字歧义，不授予执行。
