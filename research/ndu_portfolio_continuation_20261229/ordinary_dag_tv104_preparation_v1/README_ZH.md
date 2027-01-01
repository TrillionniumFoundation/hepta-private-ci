# 原 DAG8 与 TV104-DAG10 普通测试准备

ROOT 已接受此 SOURCE_ONLY 准备包：原 63 件科学源码、69 件运行静态文件映射、原 8/10 launcher 与 supervisor 均保持；80 行 metadata builder 的变化仅为冻结的三行入口绑定。

两项当前 metadata BUILD=0、测试=0。健康环境实际绑定后，按原 20 秒树监督、5 秒清理、45 秒外层及完整 ZIP/Library 留存路径，各执行一次原普通测试。两模块没有 __main__，使用原 unittest 模块入口与 science_repo、tests 两个准确 import roots。

本包不增加候选、参考、案例或通用资格框架；后续实际环境/退出/原件另行保留。旧 source 标签及完整差分保留。
