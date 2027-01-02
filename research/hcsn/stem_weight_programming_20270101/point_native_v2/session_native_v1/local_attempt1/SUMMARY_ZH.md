# Session 本地首轮失败：冻结原件

Source commit：53bfbd38253a982918297f9bdb3ee144f1447875。
本包是 local attempt1，结论为失败；后续 hosted 执行必须另有身份，不能覆盖本次原件。

## 实际失败

11 个测试均为 error，0 个 assertion failure、0 skipped；11 个 traceback 的首因一致：
`AttributeError: module 'fcntl' has no attribute 'F_SEAL_WRITE'`。
准确位置是 hia_point.py 第 115 行的 _image 内，读取封印常量时失败；未完成封印安装，未到 point 的 ctypes.CDLL 或 f0 入口。
解释器：3.12.16 (main, Dec  8 2026, 22:30:23) [Clang 23.1.3 ]；NumPy 2.3.5。此结论仅指该解释器/环境，不推广成全部 Python 3.12.16。

原 RESULT 中 program_calls、point_transport_calls、injected_point_returns、actual_point_ffi_returns 全为 0；TRACE 为 0 字节。
源代码顺序与 traceback 支持这些入口计数：整数对象构造可以已经 dlopen 库，但不会调用 program_step；point 构造失败发生在 Session 构造及故障注入之前。
本次没有取得 11 个 Session 行为通过的证据，也不覆盖原先已通过的 point 矩阵。

## 原件与身份

原始 13 文件直接读取并打包，没有重构 stdout/stderr；原 ARTIFACTS 的 12 项记录逐项相符。
23 项 Session 身份与 SOURCE_LOCK 相符；22 项 point 身份与 ROOT_ADMISSION 相符。
INPUTS、POINT、AUTHORITY 三组前后原件逐字相同。
子进程 PID 6，exit 1，非超时，耗时 1.079121893 秒；完整 argv、时间、错误和流均保留。

SESSION_LOCAL_ATTEMPT1.tar.gz：5825 B；SHA256 f309c30c628458c53666461837403734f9def1e80ea3b5020ba1df9b2fa414ae。
归档采用排序 USTAR 文件、mode0644、uid/gid/mtime0、空 owner/group，以及固定 gzip mtime/filename。
ORIGINAL_MANIFEST.json 列出全部原文件大小和 SHA256；READONLY_REVIEW.json 是收件核对，不是新资格运行。
本次没有修改 hia_point.py、放松 memfd 封印、模拟 fcntl 常量或重新调用 native。
