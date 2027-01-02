// Hepta QNN 2.37 HTP registration candidate; no CPU inference implementation.
#include <cstring>
#include "HTP/QnnHtpCommon.h"
#include "HTP/core/constraints.h"
#include "HTP/core/op_package_feature_support.h"
#include "HTP/core/op_register_ext.h"
#include "HTP/core/optimize.h"
#include "HTP/core/simple_reg.h"
#include "HTP/core/unique_types.h"
#include "QnnOpDef.h"
#include "QnnOpPackage.h"
#include "QnnSdkBuildId.h"
DEFINE_UNIQ_TY()
BEGIN_PKG_OPS_OPTS_LIST()
DECLARE_PKG_OPS_OPTS_LIST(PKG_HeptaFp32)
END_PKG_OPS_OPTS_LIST()
INIT_PACKAGE_OP_DEF()
INIT_PACKAGE_OPTIMIZATION_DEF()
INIT_PACKAGE_PARAM_ORDER_DEF()
INIT_PKG_CORE_INIT_FUNC()
namespace {
bool initialized=false;
const char *opNames[]={"Affine32Fp32","Dense316Fp32"};
Qnn_ApiVersion_t apiVersion=QNN_HTP_API_VERSION_INIT;
Qnn_Version_t opsetVersion={1,0,0};
QnnOpPackage_Info_t info={THIS_PKG_NAME_STR,opNames,nullptr,2,nullptr,0,
                         QNN_SDK_BUILD_ID,&apiVersion,nullptr,&opsetVersion,{0}};
Qnn_ErrorHandle_t init(QnnOpPackage_GlobalInfrastructure_t) {
 if(initialized)return QNN_OP_PACKAGE_ERROR_LIBRARY_ALREADY_INITIALIZED;
 REGISTER_PACKAGE_PARAM_ORDERS()
 REGISTER_PACKAGE_AXIS_PARAMS()
 REGISTER_PACKAGE_PER_CHANNEL_QUANTIZED_OPS()
 initialized=true;return QNN_SUCCESS;
}
Qnn_ErrorHandle_t terminate() {
 if(!initialized)return QNN_OP_PACKAGE_ERROR_LIBRARY_NOT_INITIALIZED;
 initialized=false;return QNN_SUCCESS;
}
Qnn_ErrorHandle_t getInfo(const QnnOpPackage_Info_t **p) {
 if(!initialized)return QNN_OP_PACKAGE_ERROR_LIBRARY_NOT_INITIALIZED;
 if(!p)return QNN_OP_PACKAGE_ERROR_INVALID_INFO;
 *p=&info;return QNN_SUCCESS;
}
bool shape(const Qnn_Tensor_t &t, unsigned a,unsigned b,unsigned c,unsigned d) {
 return t.version==QNN_TENSOR_VERSION_1 && t.v1.dataType==QNN_DATATYPE_FLOAT_32 &&
  t.v1.rank==4 && t.v1.dimensions && t.v1.dimensions[0]==a &&
  t.v1.dimensions[1]==b && t.v1.dimensions[2]==c && t.v1.dimensions[3]==d;
}
Qnn_ErrorHandle_t validate(Qnn_OpConfig_t c) {
 if(c.version!=QNN_OPCONFIG_VERSION_1 || !c.v1.packageName || !c.v1.typeName ||
    std::strcmp(c.v1.packageName,THIS_PKG_NAME_STR) ||
    c.v1.numOfParams || c.v1.numOfInputs!=3 || c.v1.numOfOutputs!=1 ||
    !c.v1.inputTensors || !c.v1.outputTensors)
  return QNN_OP_PACKAGE_ERROR_VALIDATION_FAILURE;
 bool valid=false;
 if(!std::strcmp(c.v1.typeName,opNames[0])) {
  valid=shape(c.v1.inputTensors[0],1,1,1,32) && shape(c.v1.inputTensors[1],1,1,1,32) &&
        shape(c.v1.inputTensors[2],1,1,1,32) && shape(c.v1.outputTensors[0],1,1,1,32);
 } else if(!std::strcmp(c.v1.typeName,opNames[1])) {
  const Qnn_Tensor_t &w=c.v1.inputTensors[0];
  if(w.version==QNN_TENSOR_VERSION_1 && w.v1.rank==4 && w.v1.dimensions) {
   unsigned rows=w.v1.dimensions[2], cols=w.v1.dimensions[3];
   valid=((rows==64 && (cols==32 || cols==64)) || (rows==28 && cols==71)) &&
    shape(w,1,1,rows,cols) && shape(c.v1.inputTensors[1],1,1,1,cols) &&
    shape(c.v1.inputTensors[2],1,1,1,rows) && shape(c.v1.outputTensors[0],1,1,1,rows);
  }
 }
 return valid?QNN_SUCCESS:QNN_OP_PACKAGE_ERROR_VALIDATION_FAILURE;
}
Qnn_ErrorHandle_t create(QnnOpPackage_GraphInfrastructure_t,QnnOpPackage_Node_t,QnnOpPackage_OpImpl_t*) {
 return QNN_OP_PACKAGE_ERROR_UNSUPPORTED_FEATURE;
}
Qnn_ErrorHandle_t freeImpl(QnnOpPackage_OpImpl_t) {return QNN_OP_PACKAGE_ERROR_UNSUPPORTED_FEATURE;}
Qnn_ErrorHandle_t logInit(QnnLog_Callback_t cb,QnnLog_Level_t l) {
 return cb && l>=QNN_LOG_LEVEL_ERROR?QNN_SUCCESS:QNN_LOG_ERROR_INVALID_ARGUMENT;
}
Qnn_ErrorHandle_t logSet(QnnLog_Level_t l) {
 return l>=QNN_LOG_LEVEL_ERROR?QNN_SUCCESS:QNN_LOG_ERROR_INVALID_ARGUMENT;
}
Qnn_ErrorHandle_t logTerm(){return QNN_SUCCESS;}
}
extern "C" __attribute__((visibility("default")))
Qnn_ErrorHandle_t heptaFp32InterfaceProvider(QnnOpPackage_Interface_t *p) {
 if(!p)return QNN_OP_PACKAGE_ERROR_INVALID_ARGUMENT;
 p->interfaceVersion={1,4,0};
 p->v1_4.init=init;p->v1_4.terminate=terminate;p->v1_4.getInfo=getInfo;
 p->v1_4.validateOpConfig=validate;p->v1_4.createOpImpl=create;p->v1_4.freeOpImpl=freeImpl;
 p->v1_4.logInitialize=logInit;p->v1_4.logSetLevel=logSet;p->v1_4.logTerminate=logTerm;
 return QNN_SUCCESS;
}
