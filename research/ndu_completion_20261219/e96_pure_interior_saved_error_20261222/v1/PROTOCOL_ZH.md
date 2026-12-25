# 纯内点端点：固定保存值误差诊断的最小重绑定

## 1. 固定对象与未改算法

唯一入口沿用原 run_saved_error 单进程保存值流程。新根只存两份身份接线修订 Python；13 个算法、提取、IO 与资格模块逐字复用原文件。没有模型、NPZ/NPY、AD、LP、exp、log 或重新生成候选。
原端点 H 为 1a2aa6f7b4c-d253-2154c，digest d5cf86d33ed6ebd058cdf4d0da01006ac7daece261d513e2098adb0e54eca0ea。Root 已确认 exit 0、complete/durable/terminal_confirmed 与 833/0 双 EOF；18 件主要原文发表在 cf8166b592cbfedb6d0259415b063cd5e258cc3d / 7da59fd369aa09750b74cc9e754561fc00cac2d4。
原件根是 /home/qian-qi/.cache/ndu-e96-pure-interior-endpoint-runtime-282018167c22-v1/science_run_v1。MANIFEST 全部 483 项原样进入 INPUTS，加清单为 484 件、1,144,373,506 B；本包不声称自身读取了全部大 trace。
新 source freeze 为 21,771 B / f9c0df35fbd4832cbcb81ea2961211ab8e40b5ae31052845154b97749bd4ffb5。e96_saved_control.py 与原诊断依赖逐字相同：8,580 B / 73e7c86a3564a2c57d3390b68de31043ceb39315619c422f56bfe68f9d78a6b6。
固定 eta=5、epsilon=1/512、512 原训练输入、96 字顺序、r=1/16、k=0..7；新保存 PROPOSAL 的 schema/2048行界/两块顺序已只读核对。

## 2. 选择和完整记录接合

原 sequence 函数逐字不改：从本次 SEARCH_RESULT 与 child.trials 核对实际 k-major 顺序、首次接受和后继 not_run。源码及 INPUTS 均不硬编码选中 k。
新 SEARCH_RESULT 的实际观察是 7103/k2、8207/k3、9301/k2，共 10 个实际试验；这只是审阅对照，执行时仍从原结果读取。7 个 cheap_rejected 的根 CE 未计算。
原算法继续消费全部实际试验：160 物理 TRACE 卷及仅 CE 已评的 48 个 CE_TRACE 卷。未评根项保持 not_evaluated，不补计算 CE，不把 mean 接受预填为 robust 通过。
parent/child/driver/child argv、两个完整 manifest、输入序、24 槽表、Search、各 SUMMARY/DECISION/PROPOSAL/TRIAL_RESULT 仍按原代码交叉核对。所有被消费原业务文件完整 SHA 读一次；未读 NPZ/其它成员明确列出，不冒称再次 hash。
原根语义是同权重 joint moment；mean conditional CE 不替代它。污染集合仍为 (511/512)*uniform_512+(1/512)*simplex_512，完整512顶点比率和三硬指标 support，无 epsilon/符号/容差变化。
decompose、paired quantization、word displacement、Fold 全部原字节。未识别的参考曲率/桥接误差继续 unknown，160位数值区间不是总体置信界。新结果不改原五门/首过选择，不读 USPS。

## 3. 旧资格复用的准确范围

旧15例 H 是 1a2a9888bef-d253-1f881，digest cb2cfc08d509dee27b6c12b0e55c7d6cb0ad4798224a84f4a265e4f06bc27422；Root确认 H0/三终态/4480+0双EOF。
旧 RESULT 已完整只读：375,107 B / c40477703a526457ccb5d93928d1f2edfd030b02d01d414e6e8a3d4761f6abc1，15例、11返回、4指定拒绝，首错null、cleanup空、源/runtime首末同。
其 source_manifest 保持旧 2,026 B / c4aea33deb7c201cbd8b56025b25da0dd6bdcb005da1d9fb4cb21f8ad6857a8a，不改为新清单，不说新 epoch/入口已被旧 H 测过。
新入口显式绑定旧 H/RESULT、旧清单当前字节、旧 source_before==source_after，以及13个复用模块在旧资格与本次来源的 bytes/SHA 相等。
saved_error_admission 只变5行 epoch/H 常量，classify/sequence 全文保持；entry只变 owned 根、仅允许 actual 阶段及上述旧资格来源接线。这些改动由新源审覆盖，不继承旧 H 的整体通过。
新请求不包含 qualification，不重跑15例、不新增资格/owner。AUTH_TEMPLATE 的新 review/publication 字段保留 null/false，Root完成实际正常发表与全字节核读后方可填写。

## 4. 单次资源与失败

Root 唯一派一次 actual：H wall 900 s / RAM 2 GiB / CPU 100%，work 780 s、收尾至 stdout 后 850 s。不延长、不自动重试。
原 4096 whole-file读/8 GiB 总读、startup256次/64 MiB、两次 maps各1 MiB+1B预约保留；源/runtime/AUTH/输出反读/最终库存均在原帽。
原 gzip 最多768流、每流128 MiB数据、总96 GiB、每行16 MiB及单独1B EOF探针保留。本次208流低于数量帽，最坏容量不保证在时间内完成。
原 8,000,000 Fraction /32,000,000 integer operations /64,000,000 integer checks，返回位帽16,384不变，全部attempted/returned/失败费用保留。来源核对属于真实进程/字节成本，不冒称这些算术计数。
原输出512 MiB、单文件32 MiB、JSONL行64 KiB、最终<=64文件；本次T=10正常预期27件，包含RESULT/MANIFEST。开始磁盘>=768 MiB，期间>=128 MiB，只建全新结果根。
所有缺件/格式/来源/费用/期限错误均保留首错和cleanup，实际非零。源/runtime首末、完整最终库存、stdout flush后截止均保留。RESULT.complete不能替代Root实际H0/持久终态/双EOF。

## 5. 交付状态

仅原文只读和源码字节修订；没有 AST/import、H、资格、诊断、模型、LP、SMT或Git执行。新四门和新诊断结果尚未产生。
原源/资格/端点以及旧失败、UNKNOWN和缺失历史TRACE都保留；本次重绑定不会改写旧历史状态。
