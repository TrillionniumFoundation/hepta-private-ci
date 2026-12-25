# Audio owner 字段案例：一次有界 stdlib 执行入口

## 固定范围

此入口仅调用候选原 `BindingTests` 五个方法；`CASE_PLAN.json` 固定名字、顺序与 5/5 期望。原三个 Python 业务/测试文件逐字复用，新增入口不复制另一套字段实现。测试内的合成 request/report 是字段反例，不能当作真实 decoder、神经模型或 owner 的完成证据。

只导入 `audio_input` 的定义；不调用 `prepare`，不读取 WAV/权重/NPZ，不调用 Torch/torchaudio/NumPy，不运行 Rust。八项 Rust 用例须另行接入真实 worker crate，本包不覆盖它们。

## 源与解释器

`SOURCE_FREEZE.json` 列四个完整源码 pin；正常请求只使用固定 `/usr/bin/python3.14`（7,477,160 B，SHA256 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41）和 `-I -S -B`。入口自己的 bytes/SHA 由固定 argv 提供。不能省略 flags、换解释器、换根目录或附加测试筛选。

所有五个输入文件在执行前后完整读取：普通单链接、精确长度/SHA、命名路径/打开 fd 首末一致；同 run 元数据不重设。只保留三个小源码正文供原模块加载。没有把 Git blob 存在、源码编译文本或 Python 资格写成 Rust 已编译。

每次模块观察记录实际 file origin：固定源码或本解释器 stdlib 目录，拒绝 site-packages/dist-packages 和 torch/torchaudio/numpy；此观察不是完整 stdlib/native 字节资格。自动解释器导入的 IO 未混入下述显式 read_pin 账。

## 固定资源与费用

程序工作窗 20 s，最终窗 27 s，外 H 30 s；512 MiB，CPU 100%。五例一次，failfast；每例开始和工作完成检查工作时限，收尾后再检查最终时限。硬终止由 Root 固定 H 负责。

源读取最多 64 calls / 20 MiB；1 MiB 分块，每文件完整 EOF，读取前预约 remaining+1。正常两遍共 10 文件读取、34 read calls、15,004,378 返回字节，其中解释器两遍 14,954,320 B。失败尝试、已返回字节和部分观察都保留。

输出总写上界 139,264 B：测试原文 65,536、RESULT 65,536、清单 8,192。每次写后完整严格回读，加最终三件回读最多 278,534 B，合计显式读取小于 32 MiB。源码后置检查、回读与 fsync 的墙钟都处于同一个最终窗；不声称这些小文件系统操作可抢占。未新增子进程、网络、安装或模型预算。

## 原件与失败规则

`result_v1` 必须不存在，由本次程序创建；三个输出均以 xb 创建，不覆盖、不删除、不重试：
- `TEST_OUTPUT.txt`：unittest 原始完整 UTF-8 输出。
- `RESULT.json`：五例逐项状态、首错、cleanup、源码两遍身份与读取账、模块 origin、工作墙钟。
- `OUTPUT_MANIFEST.json`：前两件完整 bytes/SHA；H stdout 另列含清单本身的三件 pin。

首例失败立即停止后续案例；未运行项保持 not_run，中断的 started 项转 incomplete。保留实际测试错误，不用后置错误覆盖首错；源码漂移、close 或晚期时限失败必须令本次非零。完成后严格核三件库存、原字节与 SHA。

初期目录创建/解释器导入、输出保存或最终回读也可能失败；已创建原件留存，实际 H/stderr 是该失败证据。若 RESULT 保存之后才发生错误，保存的 passed 字段不能单独证明成功，必须同时具有本次整数 exit 0、complete/durable/terminal 与完整双 EOF，且三件 full pins 都核对。未知 write/运行状态不重新换 key。

## 授权与结果边界

`REQUEST.proposed.json` 是 Root 审阅后唯一可派发请求，本包 actual=null。当前只完成不可变 Git blob 与全文读回；0 H、0 host 写、0 fixture/import/AST/编译执行。Root 的原 worker v3 失败、旧资格和源码均保持历史身份。
