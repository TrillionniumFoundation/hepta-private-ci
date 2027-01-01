# Own-C 196-head v1：父输出逐字资格失败

本次唯一批准事件已停止，未产生任何可比较的直接编辑或 PGD 候选。原失败保留，不重新运行本事件。它不是拟合效果变差的实验结论，而是输入缓存与重建程序的数值身份门未通过，当前无法进入同生产者模型质量对照。

## 实际事件

- 协议：`17dea2a6e37279effef4ca690f742abf4970017b7966bb3711d1f96f715f5dad`。
- ROG 唯一作业：`1a29a55613b-d253-5bcb`；固定 key `wsp0b80-ownc-head196-rog-v1-reviewed-once`。
- H 终态：failed，exit1，完整日志已持久化，无超时、无自动重试。
- 控制器最后打印：CPU 0.195688 秒、wall 0.40821424196474254 秒、输出13,458字节；其事件记录中的资源资格为true，科学完成为false。
- fit 子进程 CPU 0.188675 秒。`RUSAGE_CHILDREN.ru_maxrss` 为累计子进程峰值82,864 KiB，不能把同名字段当成独立的各阶段峰值。控制器自峰值21,828 KiB；保守峰值和104,692 KiB。

## 精确失败位置与尚未执行的内容

`fit_heads.py` 的第一个case重建调用进入 `head_common.reconstruct`，在 `words(old)==words(fwd[i,[1,2,3,7]])` 处触发：

```
ValueError: old four-head 48-sum-plus-bias word identity
```

Python open 审计表明对应首个case为 development_000（old33_00_old_00，368状态）。日志没有保存case内失败行索引，也没有保存不等输出字。因此仅能说至少尝试了一行、至多368行；原 `counts={}` 是每case末尾才累加的计数，不能解释为零次hidden计算，也不能把失败归因于某个未保存的具体ULP或字段。

`fit_worlds=0`。父参数 THETA0 已序列化1568字节，SHA256 `97999769775dcd1eb7c37e498500bcaf377a12d472343be36c718dc8124060c8`。没有保存H48表、目标表、Gram、g、eigh、mu、直接解或PGD参数；apply/evaluate阶段没有启动。目标转换和拟合尚未开始；对允许输入的预先哈希读取包括已有教师文件，不能把它说成完全未打开教师字节。独立law及旧评价payload不在本阶段允许读取域，审计未见读取。

完整父 Actor、教师 max-DP、新候选DP、完整PMF推演和参数采用均为0。这里不存在可以交给精确QP后处理的 A/g/候选增量，只有原theta0。不得用资源资格通过或进程产生日志宣称科学完成。

## 证据完整性

`fit/RESULT.json`：1247字节，SHA256 `70dbe80b8e1de11d1413cdbb1480cdf36f5a5f9a358aab02d9fc4015df720761`。

`execution/EVENT_RESULT.json`：1574字节，SHA256 `3a97865543202aa2606270439b26038d1618eab081db52c5510a8344cf272953`。

十个实际输出文件共13,458字节已通过正式H接口完整回收；每文件长度/SHA及原阶段和事件清单全部核验。`fit/PYTHON_OPEN_AUDIT.json.gz` 保留732条事件，末尾还记录 traceback 源定位对 `<unknown>` 的一次拒绝；初始错误仍明确保留为父四输出不相等。这个诊断性拒绝没有被隐去，也没有扩大文件权限。

后续允许做源码和已保存元数据的静态溯源，不能重新执行Actor、hidden或拟合来把v1变为成功。若需要数值诊断，应另有固定范围、版本和授权，并且不能覆盖本次失败。
