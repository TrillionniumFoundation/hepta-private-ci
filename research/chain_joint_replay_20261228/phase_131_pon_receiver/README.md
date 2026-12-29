# PoN 接收端的开发环境实测与条件证明

[已验证] Chain 独立分支 c748098f 的唯一增量是原生测试。三类接收存储各核对 55 个高度。两个版本分别执行 36 次关闭和重开，业务投影逐项一致。见 CROSSINGS.md。该轮 7 项回归及严格 Clippy 通过，另有 1,702 项未选。

[未解决 / 纯概念] 生产资格持续 HOLD_NO_GO。仍缺 18 个生产参数、13 项证明义务。这里的时间边界与开发账本条件均不足以构成最终性或自动执行授权。详情见 REGISTRY.md 及 PROOF.md。

## 使用 Python 3.11 或更高版本复核

运行下列命令。archive.b64 为完整的 ZIP 文本封装。解包后 86 件含源文件、原始运行、原生记录、算术校验、前后提交与独立预检。外层文档按字节取自压缩档，可直接阅读。以下命令只回放记录，不重跑原生节点。

```sh
set -eu
sha256sum --quiet -c SHA256SUMS
mkdir replay
base64 -d archive.b64 > replay/clock.zip
cd replay
echo '3ba8550cd4f25e722e3637901397879ba42aa5361b72fadd3ef3c784902f50b0  clock.zip' | sha256sum -c -
python3 -IB -m zipfile -e clock.zip .
sha256sum --quiet -c SHA256SUMS
python3 -IBO verify_release.py
```
