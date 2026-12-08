# 运行时语义身份 v3

源码提交 `bf922b7e3879e1fbdbedde62473f9f569c272cbd` 补齐上一阶段仅记录版本号的缺口。
runtime 对象现包含 Unicode database version，实际 Python executable 文件内容 SHA256，
实际 math 扩展与 NumPy `_multiarray_umath` 原生模块文件内容 SHA256。
若模块由解释器内置，明确记录 `built_in` 与 null 文件 SHA，不伪造文件身份。
二进制读检查普通文件、512 MiB 上界、实际读入长度，以及读取前后的 inode、大小和时间元数据。

另记录 `OMP_NUM_THREADS`、`OPENBLAS_NUM_THREADS` 和 `MKL_NUM_THREADS` 的精确环境值。
缺失明确为 null；存在时只接受有界正整数，OMP 可用至多 16 层的整数列表。
这些字段描述采集时环境声明，不宣称已测得底层线程池实际使用的线程数。
目录路径、PID、墙上时钟和请求身份不进入 runtime 或估计器描述符。

10 项 identity tests 通过，随后原 `just fmt` 成功。
新增验证证明三个二进制身份、Unicode 表版本和线程环境都能改变描述符身份，
路径形式的线程配置和 component 中混入的 path 字段会被拒绝。
没有候选执行、forward、fit 或新科学样本；冷进程服务需按新源码单独生成新 artifact。

文件内容摘要不是进程加载页、动态链接依赖闭包或可信主机的证明。
原 53d 域仍未知，数学上有效的本地签名也没有原生授信；`qualified_risk` 仍为 null。

## 本阶段发布恢复

先前 source-identity-v1 小 bundle 的传输遇到 SSH 连接中断。
随后同目标 file_info 确认文件不存在，原发布 job `1a25450efe0-e37d-1ac65`
在读取 bundle 的第一步即 FileNotFoundError，未执行任何 Git fetch/push。
因此将这些源码提交连同本阶段一起放入新的 v2 checkpoint；没有把未知传输当成发布成功。
已成功发布的 domain-recovery-v2 分支不变。
