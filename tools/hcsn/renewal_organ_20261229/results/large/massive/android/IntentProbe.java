package org.hepta.intentlab;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.database.sqlite.SQLiteDatabase;
import android.os.Bundle;
import java.io.*;
public final class IntentProbe extends Instrumentation {
  String phase;
  @Override public void onCreate(Bundle args){
    super.onCreate(args);phase=args.getString("stage");start();
  }
  @Override public void onStart(){
    Bundle out=new Bundle();int result=Activity.RESULT_CANCELED;String point="startup";
    try{
      Context app=getTargetContext();
      point="native";
      try(InputStream stream=app.getAssets().open("lanes.bin")){
        out.putString("streams",Route.replay(stream));
      }
      point="storage";
      String name="lab.sqlite";
      Route.need("base".equals(phase)!=app.getDatabasePath(name).exists());
      try(SQLiteDatabase db=app.openOrCreateDatabase(name,Context.MODE_PRIVATE,null);
          InputStream terms=app.getAssets().open("terms.txt");
          InputStream req=app.getAssets().open("requests.tsv")){
        point="input";
        DraftStore drafts=new DraftStore(db,new Route(terms),req);
        out.putString("decisions",drafts.checks());
        point="drafts";
        out.putString("state",drafts.run(phase));
        Route.need(db.isDatabaseIntegrityOk());
      }
      out.putString("phase",phase);
      out.putString("status","VERIFIED");
      result=Activity.RESULT_OK;
    }catch(Throwable t){
      out.putString("diagnostic",point+"_"+t.getClass().getSimpleName());
    }
    finish(result,out);
  }
}
