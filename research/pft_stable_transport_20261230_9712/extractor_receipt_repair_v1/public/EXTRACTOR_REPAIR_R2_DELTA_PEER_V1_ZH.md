# Extractor 终态补丁 R2 定点复核

本增补保留 EXTRACTOR_REPAIR_STATIC_PEER_V1_ZH.md 的全部历史身份与发现。原 c7 源、四文件快照和原审阅包未修改。

复核对象：/dev/shm/pft971240-extractor-receipt-repair-v1/prepared_r2/extract_features.py，35476 B，SHA-256 a71e425c7db438b4e1dca0b0f8409ee38dc152626b2d63663dc9696ea8231563。比较基线为 34942 B、SHA c7b0430be5a0497282869849da4722089723b0f1261a31cd49b6c3fb02667e03。

完整字节差异仅增加两个初始状态位 terminal_recording_failed / terminal_fallback_attempted、terminal 的先行失败门、fallback 的一次尝试门及 main except 的直接退出 1。基线全源已读，本次完整阅读上述差异，并核对新源字节身份；没有 import 或执行任何被审代码。

## 修复闭合

1. 终态写入异常先标 recording_failed，再保存首次请求状态。
2. fallback 在编码或 stderr 输出之前置 attempted=True。即使随后编码、write、短写检查或 flush 失败，也已有一次尝试记录。
3. 成功主路径中的 fallback 异常进入 main except 后，attempted=True 直接返回 1，不再调用 terminal，因此不会再生成第二个 fallback 或将首次 requested_status 改成 FAILED。
4. 已有 terminal failure 状态下再次调用 terminal 也直接 False，防止重新写入部分文件；直接重复调用 fallback 则显式报错。
5. 正常 fallback 成功返回时 terminal=False，既有成功分支同样退出 1。科学失败分支保持失败，不误转成功。

因此 V1 指出的 write 后 flush 故障所致重复 fallback 已静态闭合。R2 没有移动模型/前向 attempted、returned、validated 的位置，没有改变依赖准入或科学数值路径。

64 KiB 是唯一 fallback JSON 的编码上限，不是整个 stderr 文件的上限；科学失败处理内部再遇 stderr 异常时，解释器仍可能输出诊断。外层日志库存、文件尺寸和终态处理需保留各自预算。stderr 无法保全的数据仍属未知，不能补记为零。

新增的真实 main(--validate-only) 故障控制可用固定 metadata preflight stub，直接调用真实 Receipt/main，并让 stderr.write 成功、flush 抛错，核一次输出、首次请求状态不变和退出 1。它是标准库控制，不是原模型/依赖/抽取资格；本审阅未运行该控制。

结论：就此次定点修复，未发现阻挡 root 冻结有限标准库资格的剩余错误。此前的 R2 三层计数、R3 六依赖门以及 validate-only 不查询真实安装版本的限定保持不变。实际资格、真实六依赖环境和双父模型抽取仍各需独立结果。
