# 固定离线 NVIDIA 下载器／audit 联接资格 v1

本组是 SOURCE ONLY，源审与真实发布后才运行一次；不改旧 failed 运行或 40 例结果。
本资格没有 DNS、socket、TLS、HTTP 下载、Torch/NumPy/model import、权重加载、模型前向或科学训练。

## 固定对象与唯一改动

生产候选仅将 `pypi.nvidia.com` 加入 InferencePolicy 原三个 provenance 阶段的精确主机集合。
原 import_policy 与新 candidate 的其他字节语义相同；official_wheels、full_common、checkpoint_http 与官方 wheel 原字节作为 references 封存。
下载器仍只许可一个固定 NVIDIA URL，继续原 NoRedirect、tags、长度、完整 SHA、ZIP/RECORD；不增加 NVIDIA wildcard。
完整来源 closure、安装字节、ABI/device、128 owner/5 GiB/256 requests、4 文本请求/80 forward 不是本 fixture 可宣称通过的对象。

## 18 个预声明案例

`integration_cases.CASE_PLAN` 的名称、输入阶段、mode、预期错误是唯一顺序，不运行后改例或放宽错误类型。
1 个旧 policy 重现实际 `official_provenance_https_host`；3 个新 provenance 阶段接受精确 wheel 并完成全 SHA/RECORD。
7 个非 provenance 阶段拒绝：dependencies、abi、meta、load、ready、generate、done；load 必须保留 checkpoint 主机规则。
4 个非固定 URL 拒绝：相同 NVIDIA 主机其他路径、查询串、未知主机、NVIDIA 子域。
另外验证 NoRedirect 拒绝、DNS 80 端口拒绝及原 pypi.org 主机保留。
固定总计 18 例，4 接受／14 必要拒绝；合格须旧错误被重现且新所有期望逐项相同。

## 实际联接与独立参照

使用完整旧/新 InferencePolicy 类；仅跳过依赖真实 Colab 文件的 _capture 构造阶段，用显式空 fixture 字段初始化。
使用未改 OfficialWheels 的真实 select→record→_open→_body→extract_record→parse_record；假 opener 在 sys.addaudithook 上发真实 audit 事件。
只调用 sys.audit 发出已声明 getaddrinfo 事件，不调用 socket.getaddrinfo；任何实际 socket 创建/连接/DNS 或进程启动均拒绝并留痕。
响应体为已冻结官方 wheel 的 153298 个字节；独立 zipfile+csv 路径只用于核对原 RECORD 的完整字节与行数。
预定实际工作：12 次假 opener、13 次显式 DNS audit 事件、3 次完整 wheel RECORD 校验、459901 B fixture body。
本组没有验证真实 DNS/TLS/HTTP，也没有证明远端已安装 nx-cugraph 文件相符；这些仍由后继新云任务照旧检查。

## 入口、来源与预算

唯一入口 `qualify.py`，固定 ROG /usr/bin/python3.14，CPython 3.14.4，7477160 B / SHA256 52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。
命令要求 -I -S -B、optimize=0；10 个源/参考文件与正式 SOURCE_FREEZE 的闭合集在任何候选 import 前验证，结束后再次逐字核对。
实际 publication receipt 消费 schema `hepta.omni.nvidia-audit.unit-publication.v1`，字段 commit、source_freeze_sha256、all_content_equal=true、all_git_blob_equal=true、actual_ref_exit_code 整数 0；另核 receipt 的真实 SHA。
DRAFT 冻结仅供根审；新 receipt 必须由根从实际 Git 发布/回读生成，不用 commit 字符串冒充回读证明。
H 直接拥有唯一进程，预算 90 s、256 MiB、CPU 100%、nice 10。联接循环使用进入循环前固定 45 s 绝对 deadline，无重试。
新输出 `unit_run_v1` create-only；源码输出互不包含；原 failed run、source、artifact 与旧 40 例目录停写。

## 结果与失败边界

保存 CASES.jsonl 全部已完成案例、RESULT.json、3 份 wheel RECORD 与 3 份 receipt、完整 MANIFEST.json，以及真实 H 请求/终态/stdout/stderr。
RESULT 记录 source/runtime 首末、固定工作计数、wall/CPU、MaxRSS、所有必要拒绝与首个意外错误；stdout 仅小型 passed/cases。
只有 H 实际 exit0、非超时且完整双 EOF、18 行全部 passed、首末来源相同才可报告此次有限 fixture 通过。
mkdir/open/close/JSON/fsync/manifest 均可能 I/O 失败；不保证任意失败都有完整结果，以真实 H 退出/stderr 和可得部分文件保留首错。
不得将本组通过表述为 provider、NVIDIA 全分发、完整 Omni checkpoint 或音频已成功。
