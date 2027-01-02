package org.trillionnium.hepta.tools;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.Map;

/** Regression limited to the complete actual Binder EOF and truncated tails. */
public final class FixedRecent3875BinderEofTest {
 static void need(boolean ok){if(!ok)throw new AssertionError("ACTUAL_BINDER_EOF_REGRESSION");}
 static void refused(String value)throws Exception{
  try{FixedRecent3875Contract.recent(value,true);throw new AssertionError("TRUNCATED_TAIL_ACCEPTED");}
  catch(IllegalStateException expected){need("DORMANT3875_COMPLETE_RECENTS".equals(expected.getMessage()));}
 }
 public static void main(String[] args)throws Exception{
  need(args.length==1);byte[] bytes=Files.readAllBytes(Paths.get(args[0]));
  String raw=new String(bytes,StandardCharsets.UTF_8);
  need(bytes.length==14225&&"96d96a0a455fb8196c32fd88384a5221a383132344124a84879d343c9bd99259".equals(FixedRecent3875Contract.hash(raw)));
  need(!raw.endsWith("\n")&&raw.endsWith("\n    lastDisplayId=0"));
  for(String value:new String[]{raw,raw+"\n"}){
   Map<String,Object> result=FixedRecent3875Contract.recent(value,true);
   need(Boolean.TRUE.equals(result.get("target_present"))&&"d97d2d3".equals(result.get("target_token")));
   need(((Integer)result.get("target_task_id")).intValue()==3875&&((Integer)result.get("target_user_id")).intValue()==10);
  }
  refused(raw.substring(0,raw.length()-1));
  refused(raw.substring(0,raw.lastIndexOf("\n    lastDisplayId=")));
  System.out.println("{\"passed\":true,\"regression\":\"actual_binder_complete_eof_and_truncated_terminal_fields\",\"positive\":2,\"expected_refusals\":2,\"phone_calls\":0,\"binder_calls\":0}");
 }
 private FixedRecent3875BinderEofTest(){}
}
