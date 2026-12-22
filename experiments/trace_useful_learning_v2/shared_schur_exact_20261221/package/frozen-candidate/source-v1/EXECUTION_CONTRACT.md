# Shared-Schur 执行合同 V1

实验身份：hepta-p15-shared-schur-exact-d01ae8c518bc-v1。
科学事件目前未执行；只有复制/逐文件身份核验、Python AST 编译和实际 CLI/runtime metadata 资格。root 读完完整 freeze 后，另行明确授权唯一执行。

## 实际位置与入口

ROG：/home/qian-qi/hepta-p15-shared-schur-d01ae8c518bc-v1/candidate-v1
main 同字镜像：/private/tmp/hepta-p15-shared-schur-d01ae8c518bc-v1/candidate-v1

实际命令必须使用：
/usr/bin/python3.14 -I -S -B -X pycache_prefix=/dev/null source-v1/run_once_v1.py --execute-frozen-once --expected-freeze-sha256 <完整 EXECUTION_FREEZE SHA256>

H 仅准许本独立目录的新单进程，cpu_quota_percent=100、memory_max_bytes=536870912、nice=19、timeout_seconds=265。内层 CPU180/wall240/AS512MiB，单文件4MiB/总16MiB，输出 execution-v1 为 create-only。fresh准入需 MemAvailable≥1GiB、磁盘≥128MiB、冻结 CPU0 仍获准且 task-local 无退休/取消标志。实际事件前再检查，不将 metadata 快照当未来资源保证。

## 元数据实际资格

ROG metadata-only job 1a29e22087b-d253-af04 已 exit0。共用 parse_cli 构造并 parse_args，原 helper 只编译定义，ZIP 只读 header。没有调用科学 run、Gram、LDL、解算、f64 候选生成或 native。运行入口与 metadata 脚本自身都由全量 bundle pin；__main__ 不作为外部库名称比较，因为二者入口路径不同。其余已加载 stdlib/native 映射严格核值，无宽泛新增库例外。

RUNTIME_PINNED_V1.json SHA256 7bbd25aff497014e5c5d463840edc29119454e8984eeb96eb53f181c52f4d5b3，METADATA_QUALIFICATION.json SHA256 7e6d723a74034fbbdc6d1b2c45943937ba48acde46d89900061471e58b78a709。实际检查84个唯一外部文件；当前可用内存52001157120 B、磁盘296575508480 B。完整 runtime 包含 CPython flags、二进制/stdlib/动态库/ld cache 原字 pins。不会恢复任何退役 target 或伪称 cache 重用。

冻结前静态自查已纠正 __main__ 分类；旧准备 archive 与精确差分保留在 taskroot/pre-freeze-entrypoint-correction-v1。此时没有科学调用，不是科学事件重试。

## 科学边界

相同四 Cell、相同 2560×23 矩阵、y、两 gain 的原 floor、四 active faces及原 mask 排序。整个原179文件包在 reference/original-sse-package 只读，原 manifest SHA 8a44f2651088dad16db47c81368fb810fc4c12898d7c5e0941eb5e6ba106d581。新事件只重复原输入 Gram 构造和新的共享 Schur 精确算法、全16面验证；0 native、0新特征、0新目标、0旧大面求解、0原ridge/旧8维重拟合。

所有16面完整有理和f64向量必须与原字相同；最终选面3/3/2/3固定。正/负pivot、rank、转换/身份失败全部保留，无jitter、裁剪、换算法或自动重试。若资格通过，可引用已有96-forward的同候选结果；不得重新执行模型以制造额外“验证”。

原 direct residual SSE/流SHA只在新输入与系数原字、完整moment SSE一致后引用；本事件不重跑原逐行残差计算。所有解算、输入构造、完整验证、IO/序列化成本分开。主因子减少是结构性计算工作复用，不凭一次旧/新计时宣称稳定速度比或 BP 优势。

最后由 root 审阅并决定唯一科学启动；本文件本身不代表事件已经运行或结果通过。
