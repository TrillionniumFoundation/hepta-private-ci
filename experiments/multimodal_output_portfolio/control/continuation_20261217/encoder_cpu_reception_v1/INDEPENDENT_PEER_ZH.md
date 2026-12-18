# 固定十二次 CPU encoder 原件接收器：独立静态审阅

结论：PASS_STATIC_WITH_ACTUAL_ORIGINALS_REQUIRED。没有运行接收器或模型。
绑定 verify_encoder_artifacts.py：Git 4e324229f513c450ab3955ce1758d02b857802cb，256 行/15078 B，SHA256 d09117693b0902134d4ba118c9f6329d3817672513270172ae7d95c728adee2a。
实际全文读 256 行并核已审 worker addcc972aa8efa5e0e042fc5db1e13fa235c9ec8 的输出合同；未声称已经收到本轮实际七件原件。

## 字节与原件关联

可信入口是 ROOT 冻结输入清单的 SHA256。七 role（science ZIP、worker receipt、model API、runtime lock、H status、stdout、stderr）逐原件核扁平文件名、regular file、读取前后 fstat、长度和 SHA；固定清单来源由 ROOT 保证，reader 不认证远端 H 服务。
H status 要求相同 job ID、成功终态、exit0、未 timeout、输出完成与终态发布；两个日志的 seen/stored、同步、截断和错误字段，以及固定 worker 最后一行均核。
ZIP 必须恰有 14 个唯一固定成员、ZIP_STORED、无加密/目录，archive.read 对所读成员核 CRC。全部成员 bytes/SHA256/Git 独立重算并与内部 manifest 相等；成员/总展开/原件量界保留。
固定 6684 B API、15 资产清单、worker 前后资产 hash、runtime lock、十个 Transformers source pins 与 CPU backend 逐项对接。大权重不由 receiver 重读；记录中的 hash 不是它独立完成安装/owner 授权的证明。

## 数值检查与边界

固定十二顺序为四 base、四 control、反向四 repeat；逐行检查原媒体身份、token/mask 形状、模态 tensor 元数据、tower counts、音频长度/采样率和视频 fps/PTS 声明。
八媒体 bytes/SHA/Git 与 media.json 一致；不重新解码媒体，不能将上述声明升级为独立 codec/语义验证。
每次 raw/unit 各768维 F32LE 的 offset、6144 B 和 block SHA 都核，总量严格73728 B。所有词有限，raw非零；unit每词转精确Fraction，以平方和检查1e-5浮点阈值所定义的单位范数区间。
base/repeat 精确最大坐标差须≤F64的1e-6阈值，且媒体及输入元数据相同。control须改变媒体/输入，但不要求向量分离；其 squared distance和dot只描述原向量。
dot没有冒称对真实单位向量重算的精确cosine。由于没有hidden-state/tensor全体，reader不重建masked pooling；它也没有独立重算Torch的raw→unit路径。
严格Fraction条件可比worker自报条件更强，实际不满足时应拒绝，不能以先前worker成功跳过。它不构成整个模型F64舍入误差包络。
CPU/RSS/elapsed为worker原观测字段，不独立证明外部所有强制资源门。generation/semantic-quality/portfolio/training各false保留，不从维数、cosine或可重复性推出业务改善。

## 失败、保全与未执行范围

正常异常在main外层捕获，保留failed report/traceback；输出只用全新绝对路径和xb。OS强杀、输出写入失败或限额拒绝不保证产生新报告；完整结果仍需成功退出及原件齐备。
环境离线前实际sha256sum与预定SHA一致。Git首次读取4e324返回404后，从已完整读取的两段原文恢复并create_blob，恰返回同一预定4e324；再读逐字相等。这是原源保全，没有修改算法或生成新科学结果。
本审阅只有源码/文件hash/Git原字读回；没有候选AST/import/执行、encoder forward、RNG、媒体解码、权重读取、H、native/VM、tree/commit/ref写入。真实CLI与完整七件原件仍待ROOT唯一接收。
