package org.trillionnium.hepta.local;
import java.nio.file.*;
import org.json.*;
/** Pure derived fixture exporter; never changes retained original observations. */
public final class ExportJdHomeSupplementRoles {
 public static void main(String[] args)throws Exception {
  Path d=Paths.get(args[0]);JdHomeSupplementRegression.owner=JdHomeSupplementRegression.read(d.resolve("after-capture-general-03.json"),"ecf6048c2758bdfa2a761c58a0e22cc6cc0c41ef15e6e9a6787d40e6184f6652");
  String[] hashes={"5d95062d6948c398cd727d65ad263dacde7e5f98fe45e42a429eb0636201d6ae","b06553360efb294e80c34196a412e828cb2c46c1fde92a0d8e1f9f8093770d9b","efcd6be88fb7a9bb4ab5ca0d4e9b72984c98db52d4fc5e41ced5743e1a742930"};
  JSONArray rows=new JSONArray();
  for(int n=14;n<=16;n++){
   Path p=d.resolve("after-capture-general-"+n+".json");
   JSONObject raw=JdHomeSupplementRegression.read(p,hashes[n-14]);
   JdHomeSupplementRegression.F f=new JdHomeSupplementRegression.F(raw);
   GeneralAppJdHomeProjection projection=f.projection();GeneralAppJdSearchBarNavigation navigation=f.navigation();
   if(projection==null||navigation==null)throw new AssertionError("candidate role export "+n);
   rows.put(new JSONObject().put("original_path",p.toString()).put("original_sha256",hashes[n-14])
    .put("observation_id",raw.getString("observation_id")).put("original_graph_sha256",raw.getString("graph_sha256"))
    .put("derived_projection",projection.evidence()).put("derived_navigation",navigation.evidence())
    .put("derived_primary_semantic",f.region().semantic(f.nodes)).put("offered_ids",new JSONArray(f.offered))
    .put("raw_nodes_rewritten",false).put("derived_fixture_not_phone_receipt",true));
  }
  System.out.println(new JSONObject().put("schema","hepta.jd019.actual-class-derived-role-fixture.v1")
   .put("rows",rows).put("actual_class_source",GeneralAppJdHomeProjection.class.getProtectionDomain().getCodeSource().getLocation().toString())
   .put("phone_calls",0).put("input_calls",0).put("phone_success_claimed",false));
 }
}
