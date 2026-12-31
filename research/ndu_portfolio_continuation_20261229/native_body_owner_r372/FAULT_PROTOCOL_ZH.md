# 新增固定六方法门：仅 SOURCE_ONLY

原V3生命周期6例及body数学实际不重放。本次不执行下列测试；Root可审后选择单次有界运行。

| 方法 | 精确所测变化 | 不声称的范围 |
|---|---|---|
| F1 slot boundary | 固定4MiB−1、4MiB、4MiB+1写入七槽并逐字重组；28MiB+1在写前拒绝 | 不改变真实FSIZE，不模拟provider collect |
| F2 total data | 七个人工文件，每件≤4MiB，合计26MiB+1；真实collector在ZIP构造前拒绝 | 这些字节不是native科学输出 |
| F3 missing final | 真实7B prefix被完整归档；缺RESULT在归档后报错，whole/member pins接合 | 不把缺终态当成功 |
| F4 completion | 人工八行全负且all-valid允许complete；无效行、重复index、额外B、primary、缺FINAL、最后stdout pin错均拒绝 | 无一项人工record当作实际native资格 |
| F5 write/close | 真实文件写入一字节后注入write首错，再实际close后注入cleanup；保原异常对象及独立cleanup；另close-only真实落盘后拒绝 | 不修改正常owner源码，不运行native |
| F6 lower limits | 对∞/∞、100/200、550/560、0/0四个真实接口形状，固定500/505目标只降不升 | resource backend仅此处mock，非实际资源资格 |

测试严格校142024 B / 624bb8705b2192ec8d40bd7878e59ab2786ae33749147cd4c921794aeae00ded后，以非main模块载入wrapper，不运行wrapper.main。其顶层umask调整由harness保存并恢复；科学source字面量只是数据。完整6方法，无skip/xfail/筛选，不动态选择测试。方法内部对本地受控Path/streams和resource纯规则注入，未mock normal source/input/native/admission。

预期命令（仍未执行）：

```text
<owned-python> -I -B source/owner_storage_contract_faults_v4.py \
  --wrapper <absolute>/NORMAL_CPU600_WRAPPER_V4.py \
  --output <absolute-new-owned-test-output>
```

所有新root必须create-only。完整stdout/stderr、RESULT、人工prefix、固定source before/after由Root独立有界owner保存。即使6/6通过，也只能称新储存/完成谓词单元门通过，不能直接标V4科学54F或normalprovider已通过。
