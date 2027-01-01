# rank128：同 PID staging／exec 静态审阅

结论：未发现必须修正项。可由 Root 在已定正常 H 请求下唯一派发；本报告不代表实际运行或算秩通过。

完整阅读 STAGE_AND_EXEC_V1.py，blob 4df3f2cf5aa50d4cabd07e40b69616f20588232c，4092 B，SHA256 b082f3e8784c27207d66a640c189b1e376aa669d438530e157948535df8db2a7。另完整取得 123491 B bundle 原文本，blob 8aa1b1605b71a8fe60f9c69f1c31c331fd38a8b1，SHA256 c575c95c038dae9cfc6ca9b82e173f3dc6fce5c9e26cae22764ee652253d1f9b；解析其文本容器后，三件内容逐字等于此前冻结的 core、runner、INPUT.json。未解科学 base64、F32 或执行任何代码。

## 身份与文件写入

bundle 整体 SHA／长度先于 JSON 消费；字段和三件 roster 固定，文件内容各自必须通过 bytes／SHA。路径来自内置固定 PINS，不使用自由的 bundle 路径。独占根目录以 exist_ok=False 建立，文件以 xb 写入、flush、fsync。已存在目录或文件不能被覆盖。

每件写入后使用 O_NOFOLLOW 和同一 fd 前后 stat／SHA 完整读回。原输入没有变更，真实字节总量为 core18710、runner7154、input95559。stager 不读取旧 NPZ、模型、gate 或其他运行目录。

## stdin 与同 PID 接线

stager 先消费输入 bundle。随后重新打开已校验 INPUT.json：检查 regular／固定大小，同 fd 前后 stat 和完整 SHA，再 lseek 回到零。dup2(fd,0,inheritable=True) 把该原输入变成新解释器的 stdin；临时 fd 在非零时关闭。旧 Python 对 bundle 的 stdin 缓冲不会在 exec 后作为新解释器输入重用。

os.execv 以 /usr/bin/python3 -I -B 运行固定 run_rank128.py，替换当前进程映像，不调用 Popen/fork，不产生额外 child。若 exec 失败，正常 H 观察非零终态；不得因没有科学 JSON 自动重发原任务。

STAGING_RECEIPT 的状态为 SOURCES_STAGED_ABOUT_TO_EXEC，且 scientific_result_known=false。它只证明已经完成的 staging，不能单独证明 exec 或科学完成。

## 资源与成本范围

stager 设置单 CPU affinity、nice 至少15、RLIMIT_CPU30/35秒、AS256MiB、core0；它们跨 exec 保留。runner 再设置相同限制，CPU 时间不会因为 exec 清零。因此 staging 和解释器启动也消耗该单进程 CPU 预算。

runner 的45秒墙钟从新解释器入口开始；Root 指定的正常 H timeout50秒覆盖 staging、exec、科学和输出整体。两者口径不同，不能将内部45秒写成全工具成本。Root 拟用 host rog、cpu100、memory384MiB、nice15、timeout50 与稳定 key pft971240-protection-rank128-v1；内部 AS256MiB 更紧，不因外层 memory384MiB扩大。具体 H 应用结果仍应由正常权威回执核验。

stager 没有内部 retry，也没有另一个清理子进程；其异常由普通 stderr／权威终态保留。完整 stdout 结果只在 runner 成功完成后由正常工具返回。未知终态只能观察原任务身份，不据此重复派发。

## 固定边界

本次静态核对不重新审阅或运行四个小矩阵控制、两个科学解码、模消元或独立乘法。原 core／runner 科学合同不变；Root 已有其全文审阅。所有 actual rank、控制是否通过和费用仍待唯一实际记录。没有更新 Git ref／commit，没有 H、模型或资格调用。
