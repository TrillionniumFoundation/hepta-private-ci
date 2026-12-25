# Consumer32 固定字节物化器

复用原实际成功父 materialize_sources.py（d47400df0a6cfb9407bf97558e26f600a4b9aaa3；13622B/387f6cf03e8000e42da54d31ef28f5d9185da32a0e1cb37856c17f555d7fb467；actual d334e716d85957cbaf4927d708cd606496bf0842）。本包没有执行资格、consumer或模型。Root独占宿主、H与ref。

## 仅两个宿主输入

PREP固定为 /home/qian-qi/.cache/ndu-internal-soft-law-282018167c22-v1/saved_source_prepare_v1。只放 materialize_sources.py 和 SOURCE_BUNDLE.json；其它协议/请求/清单为Git交付，不写PREP或execution目录。

TARGET固定为同父根 saved_execution_source_v1，OUTPUT为 saved_source_prepare_result_v1。两目录必须不存在；已存在即拒绝，绝不删旧目录/覆盖或自动换key。source32个名字、次序、目的路径都写在代码与完整固定map内。最终32文件415019B，bundle456369B，内含原map完整11124B UTF8和每个原文本/bytes/SHA/blob。

## 必要最小差量

5 hunks +27/−12，双向零模糊重构完全相等。只改固定PREP/TARGET/OUTPUT、bundle/map/names/pins、415019总字节与新map显式字段。Root允许唯一单件源写帽例外：CONDITIONAL_Q32_RESULT.json恰80492B，仍必须同时匹配完整原blob87fe0190bb7e2bd71f3b4880df196cfcfe132162、SHA bdf387fe330a4ec900fe41d4b7c4182902442c10c9c15df9cc9462bc6edfab4b、map及固定TARGET路径。其它源码仍65536B，报告1MiB，总写2MiB不变。

JSON只解析固定bundle和其map元数据，不解析其中candidate Python/JSON文本。object_pairs_hook拒绝重复键；bundle/map/member分别核完整允许键集合，缺字段/额外字段拒绝。完整map文字SHA与每成员UTF8原字节相等，再按固定名单create-only写，立即完整读回，末次再完整读回；input self/bundle/python首末metadata与SHA一致。TARGET inventory仅容32个单链接普通文件，目录/文件symlink均拒绝。

## 计数与预算

原60s H、45s工作、55s最终、128MiB、CPU100不变。固定解释器 /usr/bin/python3.14（7477160B/52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41），-I -S -B。

正常72 read opens = 三输入首3 +32即时读回 +32末读 +三输入末3 +2报告读回；另34 write opens、4目录fsync opens，共110个显式os.open。80门是原read-open门，不把写/目录句柄偷算成0。标准完整返回+EOF时144 read calls；短读仍受256 calls硬帽。完整write正常34次，短写受128 calls、35 attempts门。

完整输入、目标首末，加宽松整2MiB输出读回与80 EOF哨兵的保守上界：
2*(14752+456369+7477160)+2*415019+2097152+80 = 18823832 B < 32MiB。
源写415019B；正常RESULT最多1MiB、MANIFEST静态上界256B，总1463851B < 2MiB。所有失败路径继续按原write_reserved<=2MiB/35尝试/128calls预扣；late artifact仅在剩余预算允许时保存，不放宽。

仍保留8次目录fsync帽、单输入8MiB、source pin参数65536B上界。actual未运行，未宣称耗时或RSS测量。

## 失败与验收

逐源attempt/部分写入/即时验证与收尾读回均保留。主错误与final_errors分列，close错误保留；晚期失败尝试FINALIZATION_FAILED并返回非零，无回滚/删除/重试。成功须所有32源首末pin+metadata一致、3输入首末一致、完整inventory、无cleanup错误；RESULT/MANIFEST完整写后读回，保存stdout与外部H状态。

Root核收实际物化原件与32源后，才能另外派已授权的consumer。此H不运行新8例、不运行3234 law，不重放18资格/LP/模型。原consumer44件与32源字节全部不改。
