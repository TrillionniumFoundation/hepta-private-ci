# 固定 HIA 分支审计的复现入口

`verify_branch_sources.py` 和 `SOURCE_VERIFICATION.json` 是在原目录执行的历史脚本与结果。旧脚本含原绝对路径，未随新增入口改写。请使用 `verify_branch_sources_portable.py` 进行新复核。

| 快照 | 固定 commit | HIA 根 tree |
| --- | --- | --- |
| product | `e20ab931d1ebe5c4facf218a1e08df998b90c58c` | `b32a8b32c6565f1c635be993eef948a70ac5fc18` |
| rewrite | `0f3d844e0a8caa475af0a57076681a194d5a02e7` | `affb1e0c530c4478bc7f7679027a11168aaf23fb` |

## 使用保留的源码与树清单

需要 Python 3.11 或以上，不需要导入项目、HIA 编译器、Rust 或第三方包。审计包保留完整 `source/` 与 `input_trees/`；这些字节独立于本 Git 目录保存。Git 中的 `FETCH_INDEX.json`、`HEAD_BINDINGS.json` 与历史报告只是来源清单，不能代替源码。

从任意当前目录执行，替换为真实解包路径：

```sh
python3 -I -B /path/to/hia_branch_audit/verify_branch_sources_portable.py \
  --source-root /path/to/audit-bundle/source \
  --tree-root /path/to/audit-bundle/input_trees
```

`--source-root` 下包含 `product/`、`rewrite/`、`shared/`；`--tree-root` 下包含 `HIA_PRODUCT_TREE.json`、`HIA_REWRITE_TREE.json`。index 与历史报告默认从脚本所在目录读取，也可显式指定 `--index-file`、`--reference-report`；两者仍须符合固定历史 SHA256。

默认只读输入并输出 JSON，不复制源码、改写树清单或覆盖历史结果。要保存一次新复核，添加 `--output-dir /tmp/hepta-hia-recheck-001`，该目录必须不存在且不与输入或脚本目录重叠。新结果名为 `PORTABLE_SOURCE_VERIFICATION.json` 与 `PORTABLE_RUN.json`。由于沿用历史 assertions，程序会拒绝 `python -O`。

该入口复核 63 个 index 记录和公共 manifest，共 64 份源码、162 行模块来源声明、Cargo feature 路由及原隔离 feature 缺项。它还按 mode、文件名、对象 ID 重算全部 Git 子树及两个根 tree。因此等价的 tree JSON 可有不同空白、URL 或字段排列；输出会单独报告 JSON 字节是否等于历史快照。除 tree JSON 运输表示的 SHA256 外，结果必须与历史报告逐字段相等。

## 通过正常 Git/GitHub 入口获取缺失字节

优先使用已有固定对象缓存；如需新缓存，可使用已授权的 Git 客户端。以下操作不改变两个远端分支：

```sh
git clone --filter=blob:none --no-checkout \
  https://github.com/TrillionniumFoundation/hepta-private-ci.git hia-object-cache
git -C hia-object-cache fetch --no-tags --filter=blob:none origin \
  e20ab931d1ebe5c4facf218a1e08df998b90c58c \
  0f3d844e0a8caa475af0a57076681a194d5a02e7
```

按 index 的固定 blob ID 导出源码，不取移动 branch head 的同名文件。部分克隆的 `git cat-file` 可能通过正常 Git 连接按需下载对象。以下片段只导出本清单的 64 份文件，目标目录必须新建：

```sh
python3 -I -B - /path/to/hia_branch_audit/FETCH_INDEX.json \
  /path/to/hia-object-cache /path/to/new-source <<'PY'
import hashlib, json, pathlib, subprocess, sys
index = pathlib.Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(index).hexdigest() == "d5fc410cd71d15228a92d6e2ca308d3126d13c0db5a781b35ae4f5b211b4c367"
rows = json.loads(index)["records"]
rows += [{"snapshot": "shared/consumer_manifest.py", "git_blob": "797058a2a7fb143d909dae6c16be4f501b43e828"}]
target = pathlib.Path(sys.argv[3])
target.mkdir(parents=True, exist_ok=False)
for row in rows:
    data = subprocess.check_output(["git", "--no-replace-objects", "-C", sys.argv[2], "cat-file", "blob", row["git_blob"]])
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    assert actual == row["git_blob"]
    path = target / row["snapshot"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
PY
```

两个树清单可复用审计包，或通过已授权的 GitHub CLI 获取固定 tree：

```sh
mkdir new-input-trees
gh api 'repos/TrillionniumFoundation/hepta-private-ci/git/trees/b32a8b32c6565f1c635be993eef948a70ac5fc18?recursive=1' > new-input-trees/HIA_PRODUCT_TREE.json
gh api 'repos/TrillionniumFoundation/hepta-private-ci/git/trees/affb1e0c530c4478bc7f7679027a11168aaf23fb?recursive=1' > new-input-trees/HIA_REWRITE_TREE.json
```

获取后再执行可移植复核。获取操作本身不构成 PASS。凭据由现有 Git/GitHub 客户端管理，不放入本目录或命令参数。

## 结论范围

这里复核固定分支的选定源码和完整 HIA manifest 清单，不等于两个分支的全仓构建或所有 Agentd 生产调用已验证。`current_opt_in_production` 是原 manifest 标签，不是本次新运行的资格化结果。

独立保存的 `product_temporal_credit_borrowed_cfg.patch` 只补桥接 crate 的 `borrowed` cfg 中遗漏的 `neuron-temporal-credit`。它未应用到两个原分支。普通 Neuron `hia-native` feature 组合还会启用其他模块，不能把隔离 feature 问题泛化为整条生产路径损坏。编译、链接、原生执行资格化各需单独证据，不能继承本静态 PASS。
