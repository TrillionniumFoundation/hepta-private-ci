# source_v3：两个真实Torch虚拟别名与有界Reader分片

source_v2索引 a2752bbd64c632c0b1f516cadc7353384379de67 保留。Root在任何物化/执行之前确认了本次两个运行阻断，不把v2写成已通过。本包不重做评分数学或原16资格。

## 真实来源与静态接合

Root已读且作者全文取回的三个immutable原件写在SOURCE_BINDINGS：_classes.py 1786 B / 0db3dc302e28fd085065ea2883ce33fa4af406b9fd1439f2a431f053e9a764b9；_ops.py 67363 B / 55e4d9a86949d4960649283a43d2a09e20340f7d5fd8e83621646be5806cd72a；原LOADED_MODULES.json 156975 B / e70ec514e3c7fd3cec8fa345301ce52be3af4205408e0ecbf52dbcb8d115cbf1。

两个__file__哨兵是类属性。新的静态读取查实例vars及类MRO字典，不触发模块__getattr__、动态__path__或Torch namespace创建。别名必须同时满足sys.modules、定义模块全局、torch顶层为同一个对象；精确类来自同定义模块，__module__/类名/哨兵全部相等。对应真实源的固定bytes/SHA导入前先核，首末仍全SHA及metadata；虚拟行只引用这两个真实源，不捏造相对文件。其余相对路径一律拒绝。

## 有界容量与原Reader

原记录1064个file-backed名、1055去重路径（210 stdlib、841 venv、4旧runner），另89无文件名和2virtual。该记录只证明原900文件/2048open门不覆盖已观察规模，不作为当前集合。

新wrapper为1280文件、3072 opens、12288 calls，2GiB总runtime读取字节不变；MODULE_CAP4096不变。旧Reader原源码和每实例1024/8192/2GiB门不改，每512 opens换一个Reader，最多6片。正常完整首末最多2560文件读取＋4maps open，<=5片；每个512-file片在全局字节界内的请求数也低于旧8192。相邻失败路径不依赖这种正常估计：ReaderBook是旧obs的dict观察器，在每个open/read/预约bytes增量前核共享帽，maps也先预约。未执行成功的预约仍留费用前缀；返回字节另计。末端sum必须精确接合。

## 执行时序和有限案例

原四个C/F格式例不改。新增五个固定窄例与源码一同冻结，仍未执行：真实两别名；同类型clone但非singleton拒绝；普通relative拒绝；动态getattr零调用；共享字节预算越界在book更新和payload读取前拒绝。最后一个只演示合成计数边界，不把它冒充一次真实文件读取。

全部helper及其依赖在第一次snapshot之前已导入，九个窄例、实际25输入解码和七模型准备也均先完成。随后原119批评分；任何内部模块/映射增长或文件变化都会被最后同集合/同SHA门拒绝。没有在评分中切换或重设epoch。

## 保持的范围

七固定权重、18参数、P1078/C512、25个实际NPZ、119批、4877975872 MAC、2414720 exp、0更新/0反向、24输出都不变。H300/工作240/收尾280、2GiB内存、CPU200、named192/32MiB、写8MiB均不变。原Reader未被新算法替代，没有新Owner或自动重试。当前只是source_v3；Root完整审阅/物化/真实H与原件核收独立进行。

## AUTH完成态修正

source_review_complete仅表示Root已经完成源码审阅与发布，不是未来运行库观察。entry仅在实际Epoch.preflight返回以后才记录complete_in_this_H；此前依次是not_started/started_in_this_H。预检失败不会被外部true掩盖。字段修正前的v3草稿索引5686959f0b9e808d85d00a8bae47e74145fec95d保留未物化/未执行，AUTH_SEMANTICS_ENTRY.patch单独给出最小差分。
