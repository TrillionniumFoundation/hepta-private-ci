# 动态 entropic 目标恒等式：唯一实际检查

固定最终源码 f893e7bfae41d5840f72b3dd6430fd02db515e91 / SHA256 a654233835bf2b4e9487a33992598a630a9cec09029f04cfad68bba1938ec642 在 2026-12-18 11:06:32.937008–11:06:33.165298 UTC 实际执行一次，exit 0。七组检查全部通过，源前后字节相同，child process group 已不存在。

实际 Python 3.12.16、Linux x86_64；CPU .195826 秒，wall .225356191 秒，峰值 RSS 12320768 B。父进程实际设单CPU affinity[0]、CPU soft/hard 5/6 秒、AS128MiB、单文件256KiB、wall10秒。没有预算放宽或自适应重试。

checks/checks.json 为7573 B，SHA256 36aeece89cc1d4ff46b1f287c563d9e1f16154574eb09b9cb80f0960aa7ab4df。父runner4611 B，SHA256 2409a7fb7d723cae088aeb14ca25e226c6cac7ee745faa359aab7dc74db329b3；完整REQUEST、ACTUAL_INVOCATION、stdout62 B、stderr0 B均保留。

检查覆盖：错误固定局部eta的严格动作翻转；同prefix联合bank与独立拼接的partition差异1→25/16；任务pooled CE与条件均值差异；折现potential的43/80→27/80；正确完成吸收3/8与错误延期贴现0；同噪声物理对冲partition1与动作彩票5/4；仿射单位及eta协变的partition5/8→5/4。

这是文稿有限算术反例与身份的实际检查，未运行模型、旧solver、策略搜索或随机样本，未证明总体law/真实encoder充分性或自然收益。candidate_accepted、production_authority为false；Rust中的None/DENY_ALL未改变。证明正文、peer和计划保留首跑前时态；实际执行事实由本页和原件补充。
