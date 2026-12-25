"use strict";
// Root invokes this once after fixed source/input byte verification. No I/O, H or model call.
function runVisibility32FixedPacket(packetText,expectedText,featureText,bindingText,optimumText,bundleText){
  const qualification=runVisibility32Qualification();
  const result={schema:"hepta.visibility32.qualification-and-fixed-table.v1",
    passed:false,qualification:qualification.result,actual:null,actual_status:"not_run",first_error:null};
  let certificate=null;
  if(qualification.result.passed){
    try{
      const actual=RootVisibility32.verify(packetText,expectedText,featureText,bindingText,optimumText,bundleText);
      result.actual=actual.result;result.actual_status=actual.result.status;
      result.passed=actual.result.passed;certificate=actual.certificate;
      result.first_error=actual.result.first_error;
    }catch(e){result.first_error={phase:"fixed_table_wrapper",message:String(e&&e.message||e)};}
  }else result.first_error={phase:"qualification",detail:qualification.result.first_error};
  result.scope="only 12 new semantic cases and one three-pass supplied-table acceptance; no LP search or model execution";
  const text=JSON.stringify(result)+"\n";
  if(utf8(text).length>2097152)throw Error("visibility32_combined_output_cap");
  return {result,text,certificate};
}
