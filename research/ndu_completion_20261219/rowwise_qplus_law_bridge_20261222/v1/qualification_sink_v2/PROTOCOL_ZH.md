# Sink file-like 修复与有限 IO 资格（SOURCE ONLY）
## 1. 目的与来源
父科学发布为 `1b7b1fd94e7bb108d483bd548f82e0cdbf98ddf1`；失败 run_v1 永久保留。
父 bridge_io.py 为 5936 B / e71f8d8ef7a6fd9871ef4d82a65dc4a7cc42e900df7cb7a8f798cb58047bb37b。
候选只增加 import io 与 Sink.read(size=-1)，后者始终抛 io.UnsupportedOperation；不返回任何假数据。
write/tell/flush/close、所有配额、异常锁存、Output.arrays 及 gzip 行为保持父字节。
原 NumPy zipfile_factory 用 hasattr(file, "read") 区分 file-like；标准库 ZipFile 支持 tell 存在而 seek 不存在的只写流。
实际父失败在 os.fspath(Sink)，不是数值或 law 比较失败；之后集合不完整是次级收尾错误。
## 2. 固定有限工作量
仅 3 cases / 27 命名 IO checks；任何非预期异常立即终止该次资格，不换 key 重试。
roundtrip：18 checks，4 个 literal 数组为 f64(2,4)、f32(2,2)、i64(4)、u64(4)，共 144 B。
包括 ±0、最小 binary64 subnormal、整数端点；独立 struct.pack 给每元素原字节参照。
真实 Output.arrays→np.savez_compressed→ZIP_DEFLATED→np.load(allow_pickle=False)；核精确成员集、descriptor、dtype/shape/完整字节及输入未改。
read rejection：4 checks；通过真实 Output.one 调用 Sink.read(1)，要求 UnsupportedOperation、0 B 文件保留、0 B 写账及异常锁存。
quota rejection：5 checks；新 Output 实例的 written 设置为 TOTAL_BYTES−64，模拟之前已付写入；所有全局常量原值不改。
真实 NumPy writer 只能再写 64 B；要求 compressed_output_cap、非空 partial≤64 B、物理字节与增量账相同、永久锁存及 BadZipFile 拒绝。
该合成 preexisting_charge 不是实际写了约 1 GiB；报告必须分别列 offset 和实际 partial 字节。
2 次 savez attempts，预期 1 return；2 次 np.load attempts，预期 1 open return、完整读取 4 个 NPY 成员。
1 次 Sink.read attempt，预期 1 明确拒绝；不枚举模型、概率 law、旧 batch、训练标签或 30 个旧 witness。
## 3. 导入与来源范围
check_sink.py 首次科学 import 前核 BINDINGS 原 SHA、候选 4 文件与独立 source 目录精确 2 文件集合。
两个 source 文件为修正 bridge_io.py 和逐字复用 forward_ledger.py；不注入假 need，不替换 NumPy/ZIP writer。
该原 forward_ledger 顶层导入 Torch；故本资格有 NumPy/Torch 初始化与 CPU native library 使用，但无模型构造或 forward。
代码没有 RNG draw；不能把包初始化宣称为内部绝不使用 RNG。
采用原实际 Python 3.14.4 / NumPy 2.3.5 / Torch 2.14.0+cpu。
RUNTIME.json 与 703 项 RUNTIME_EXTRA 原文件只读消费；额外明确 pin _npyio_impl.py、format.py、_format_impl.py。
zipfile/__init__.py 已在旧 703 stdlib 中；上述 NumPy writer 新 pin 属于本次资格，不能回填为父 v1 预先覆盖。
这些是已列文件身份门，不等于全 site-packages、OS、ABI 或所有 native closure 的新审计。
## 4. 实际执行前置与输出
当前只有源码/AST，尚未执行 3 cases；root 发布并核对精确候选与固定请求后才可执行唯一资格。
执行候选为原隔离 Python，-I -S -B -X pycache_prefix=<全新同 owned 根 cache>；禁止 -O。
全新输出与 cache 均须 absent；不在当前 H 编辑镜像直接运行，先普通 exclusive-copy 所列文件到新独立 frozen 根，避免控制 sidecar 进入 source 集合。
拟 H 120 s / CPU 200% / 1 GiB；脚本从入口开始 60 s 检查门，外层 H 负责真实超时/退出，不声称 Python 可抢占任意单次 I/O。
入口/source/runtime/IO 首错与实际 elapsed 保存；若最早 mkdir 或 RESULT 写失败，则原 H stderr/exit 是必须保留的失败依据。
保存 CHECKS.jsonl、ROUNDTRIP.npz、READ_REJECTION.bin、QUOTA_PARTIAL.npz、RESULT.json、MANIFEST.json；首失败可保留其前缀。
RESULT 与 manifest 仍用独立标准库 exclusive 写；所有候选输出上界 2 MiB，实际总字节由 manifest 给出。
passed 必须同时满足 27 checks、3 complete cases、精确 work 字典、首末所列身份相同、pycache 为空、journal 无错及实际 H exit 0。
RESULT 的 wall_before_final_artifacts 不包含 RESULT/MANIFEST 的最终写入；H 监督窗口另列，不相加作性能结果。
预期 negative 的 Output 错误锁存作为被测证据保存；资格自身异常不因它是 IO 测试而放行。
## 5. 后继科学边界
本资格通过也仅关闭这个 file-like/写配额接口缺陷；不能替代 1536 行完整 row-wise law 审计或 3 seed 收益门。
父 run_v1 的 30 witness / 335616 MAC 与本次 144 B literal 资格完全分开。
下一完整科学仅在最小补丁、新实际 freeze、真实发布回读和新版本请求全部固定后授权；原 v1 不改、不重跑。
