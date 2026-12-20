# 固定的原生记忆分辨率检查

先发布、冻结本目录全部六个文件，再给 `run.py` 提供外部manifest SHA及已验证的BE库。脚本一次执行固定八例，输出目录必须不存在；失败不在原目录重试。每例时间步数量不同，但物理时间相同。

```text
python -B run.py --manifest SOURCE_MANIFEST.json --source-pin SHA256 \
  --library /absolute/libtemporal_be_q24.so --output /absolute/new-result
```

manifest的files为`{path,bytes,sha256}`列表，path相对于冻结的`source/`目录；manifest不在source目录内。已加载的研究模块只在全部源码核验后从已验证字节加载。程序结束时再次核对全部源与库，即使失败也保留日志。

输出包括调用前已flush/fsync的dispatch intent、返回后的完整buffer/canary、每步状态差区间、各例CSV、结果和终态执行记录。未完成的intent保留为结果未知，不能仅据它判断内核已经执行或未执行。返回、成功status与通过ABI检查分别计数；拒绝返回不计入成功状态更新。第三方只读复核从原始trace字节复算，不能把程序自身的PASS字段当作充分依据。1376次调用是固定协议预算，实际成本以最终账本为准。

这里不执行学习、不生成新任务标签、不改变原生库或owner、不做模型选型。MATH_CONTRACT_ZH.md说明有效阻尼、量化余项和结论范围。
