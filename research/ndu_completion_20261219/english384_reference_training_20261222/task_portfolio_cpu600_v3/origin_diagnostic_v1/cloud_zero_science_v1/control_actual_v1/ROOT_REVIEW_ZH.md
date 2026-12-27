# 新 runtime-origin 诊断的云端控制结果

Root 完整读取不可变包097582b052db134fad37d8680640ef9727c15468：46111B，SHA256 f29091374bdde7bd2f3cdfe9428d45f5674f3be93c06f79ec6ff14348a1852ad。24个原始成员全部核同，53项独立接合通过。

| 调用 | 原H | 实际结果 |
|---|---|---|
| 新诊断的正常Colab plan | 1a2b8ab33b9-49c7-77b | exit2；NO_READY_ACCOUNT；唯一候选ACCOUNT_OR_REQUEST_BUSY |
| 同request inspect | 1a2b8ad0a60-49c7-795 | exit2；REQUEST_NOT_FOUND |
| 正常Kaggle evaluate | 1a2b8af1687-49c7-7bd | exit0但ready=false；AUTH_REFRESH_BUSY |

三者均有同一请求身份、完整持久双流、terminal与EOF接合。新诊断没有进入execute/collect，也没有产生云端runtime快照；不能由本次控制结果关闭旧v3的未知模块来源问题。

官方队列查询先返回未完成的pending观察，续页报durable inventory source row bound exceeded；另一原生列表调用超时。因此没有可用的busy owner身份。没有取消、释放或解锁其他任务，没有重试库存扫描，也没有把authenticated=false默认值解释为凭据已经失效。

历史冻结Router源码中，account lock不可立即取得时会直接返回busy；plan会在创建任务记录前因无就绪候选退出。相关七段源码均由Root逐行核对原完整源。此解释针对已冻结源码和原控制返回，不宣称当前安装Router的完整身份已重新核验。

用户优先Colab/Kaggle的要求已在本轮实际尝试。为了继续完成科学验证，另立ROG本地隔离入口，保持原272输入、原四核和原预算，并独立记录本地runtime。该结果不能冒充Colab成功。
