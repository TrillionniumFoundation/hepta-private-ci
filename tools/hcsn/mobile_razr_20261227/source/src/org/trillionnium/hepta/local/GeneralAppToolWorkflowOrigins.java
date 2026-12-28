package org.trillionnium.hepta.local;
import org.json.JSONObject;

/** Closed in-process dispatch family. Serialized/model text cannot add a child. */
final class GeneralAppToolWorkflowOrigins {
    private GeneralAppToolWorkflowOrigins(){}
    static void requireDispatch(GeneralAppObservation source,ActionDecision action,String modelRun){
        if(action.toolChildOrigin==null){
            if(source.run.hcsnJdRequest!=null)GeneralAppHcsnJdQuery.requireDispatch(source,action,modelRun);
            else if(source.run.hcsnSearchRequest!=null)GeneralAppHcsnSearchProposal.requireRoutedDispatch(source,action,modelRun);
            return;
        }
        if(action.toolChildOrigin instanceof GeneralAppNotallyWriteTool.Child){
            GeneralAppNotallyWriteTool.requireDispatch(source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppMotoNotesTool.Child){
            GeneralAppMotoNotesTool.requireDispatch(source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppProductSearchTool.Child){
            GeneralAppProductSearchTool.requireDispatch(source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppCalendarDateTool.Child){
            GeneralAppCalendarDateTool.requireDispatch(source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppCalculatorTool.Child){
            GeneralAppCalculatorTool.requireDispatch(source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppFlightQueryTool.Child){
            GeneralAppFlightQueryTool.requireDispatch(source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppFlightCityTool.Child){
            GeneralAppFlightCityTool.requireDispatch(source,action,modelRun);return;
        }
        throw new IllegalStateException("GENERAL_UNKNOWN_TOOL_CHILD");
    }
    static void stampClaim(JSONObject receipt,GeneralAppObservation source,ActionDecision action,String modelRun)throws Exception{
        if(action.toolChildOrigin==null){
            if(source.run.hcsnJdRequest!=null)GeneralAppHcsnJdQuery.stampClaim(receipt,source,action,modelRun);
            else if(source.run.hcsnSearchRequest!=null)GeneralAppHcsnSearchProposal.stampRoutedClaim(receipt,source,action,modelRun);
            return;
        }
        if(action.toolChildOrigin instanceof GeneralAppNotallyWriteTool.Child){
            GeneralAppNotallyWriteTool.stampClaim(receipt,source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppMotoNotesTool.Child){
            GeneralAppMotoNotesTool.stampClaim(receipt,source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppProductSearchTool.Child){
            GeneralAppProductSearchTool.stampClaim(receipt,source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppCalendarDateTool.Child){
            GeneralAppCalendarDateTool.stampClaim(receipt,source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppCalculatorTool.Child){
            GeneralAppCalculatorTool.stampClaim(receipt,source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppFlightQueryTool.Child){
            GeneralAppFlightQueryTool.stampClaim(receipt,source,action,modelRun);return;
        }
        if(action.toolChildOrigin instanceof GeneralAppFlightCityTool.Child){
            GeneralAppFlightCityTool.stampClaim(receipt,source,action,modelRun);return;
        }
        throw new IllegalStateException("GENERAL_UNKNOWN_TOOL_CHILD");
    }
}
