# Phase 同模型影子克隆证据包

本目录计划发布到 `research/hcsn/20270101_phase_type_stem/evidence/rust_phase_clone_v1/`。这是既有 PhaseBelief 两个同模型影子子代的 Rust 实现与验收归档，不代表权重分化、父代切换或通用 foundation model 已完成。

## 包内容和身份

- 归档：`rust_phase_clone_v1.tar.gz`，308,333 字节，80 个普通文件成员。
- SHA256：`3b2b21037362cbb269a1f3bb46204c0ea95b8f10e6f6334c6600be0fa5a17a8b`。
- 成员原始内容合计 1,538,832 字节，统一前缀 `rust_phase_clone_v1/`。
- 测试固定基线：`e367716b6b1edc02d3670bcdc9f52dfe51c1003d`。
- 核心发布：`3f04cd899bd26019a486b61456c7a432ad837ff7`；测试发布：`d10cb2a86fcf6ee10514ae9a62abb18f582a4bf9`。

`ARCHIVE_MANIFEST.json` 为每个成员列出原路径、大小和 SHA256；`SUMMARY.json` 提供机器可读的范围、结果和目标文件映射。

## 必须保持的区别

`attempt_v1/` 保留首次编译失败的九份改动源码，结合固定基线及 `preimage/` 重建该尝试。对应完整请求、输入和失败日志均保留，编译 exit 101 没有被改写成通过。

`tested_v2/` 是实际测试的十份精确源码。targeted 为 3/3 通过；随后完整 crate 为 506/506 通过、1 项原有默认忽略、8 binaries。完整日志包含 27 项原 Temporal split/fence/readback 回归通过。这些数字不能扩大成全仓或任意后续 main 的资格。

`final_source/` 是限定 `just fix` 与 `just fmt` 后的交付字节，两命令均 exit 0。生产文件在 fix 阶段未改变；仅一处测试多余 `genesis.clone()` 被删除。之后为 imports、排版、尾逗号和 closure 包装等格式整理。两版本并非逐字节相同；`FORMAT_CHANGE_REVIEW.json` 保留比较，按 AGENTS.md 没有在整理后重复测试。

Phase 新测试只证明同进程 drop/reopen 的真实文件 journal 恢复。旧 Temporal 的跨进程测试不能转移成 Phase 的新进程资格。普通 CJ03 格式保持；新 genesis 首帧保存完整四相 F64 bits，再重演后续普通记录。

同模型子代保持完整 p4、观测时间和模型 sequence，并分别重绑新作用域与下一代身份。父代仍可写。本片不含权重分化、父代 fencing/cutover、跨 cell 参数发布准入、Phase 专用只读 genesis/pending readback、跨平台重放、HIA 整模型或设备执行。

旧 503 测试对应的 806 formatter 历史未知状态，与本次新 clone 工作树的 506 测试及 fix/fmt 成功分开记录。

## 自有诊断作业的未确认状态

四个短只读 metadata job 的终态查询均 MCP 超时；限定这四个已知 job 的取消请求得到三次 Internal error 和一次 MCP timeout。**未确认取消成功**，没有取消未知 formatter、Rust gate 或其他 agent 作业。请求和原始返回均在 `OWNED_DIAGNOSTIC_*`。

## 原件保全与认证材料扫描

归档保留三版源码、Git 原像、完整请求及输入、首次失败与实际成功日志、冻结清单、补丁、修复和格式化记录。没有删改成员原始字节；每份与当前原件逐字节复核。排除的 `37` 个条目仅为已证明重复的 `source/`、`patch_apply_check/` 和十六进制日志传输副本；缓存和 Git 元数据不进入包。

对 80 个选定文件的 1,538,832 字节扫描私钥、GitHub/AWS/OpenAI 风格凭据、Bearer/JWT、URL 内嵌认证及敏感字段赋值，并作宽关键词检查：均 0 命中，0 文件脱敏。原始运行目录在这个私有仓证据包中保留。扫描范围与类别记录在清单，不将日志重写版冒称原件。

tar/gzip 的时间、属主和权限头已统一以便确定性重建；成员内容没有变化。包内仅普通文件，无绝对成员路径、父目录跳转或链接。

## 本地独立复核

在此目录运行以下代码，仅使用 Python 标准库：

```python
from pathlib import Path
import hashlib, json, tarfile
manifest = json.loads(Path("ARCHIVE_MANIFEST.json").read_text())
archive = Path(manifest["archive"]["file"])
assert hashlib.sha256(archive.read_bytes()).hexdigest() == manifest["archive"]["sha256"]
expected = {entry["path"]: entry for entry in manifest["members"]}
with tarfile.open(archive, "r:gz") as handle:
    entries = handle.getmembers()
    assert len(entries) == len(expected)
    for entry in entries:
        assert entry.isfile() and entry.name in expected
        data = handle.extractfile(entry).read()
        assert len(data) == expected[entry.name]["bytes"]
        assert hashlib.sha256(data).hexdigest() == expected[entry.name]["sha256"]
print("archive and every member verified")
```
