package org.trillionnium.hepta.local;
import android.view.View;
import android.widget.Button;
import java.lang.reflect.*;
public final class RecoveryNavigationRegression {
 static final class ObservedButton extends Button {
  int visible,visibilityReads,enabledReads;boolean enabled;
  private ObservedButton(){super(null);}
  @Override public int getVisibility(){visibilityReads++;return visible;}
  @Override public boolean isEnabled(){enabledReads++;return enabled;}
 }
 static Object allocate(Class<?> c)throws Exception{
  Class<?> u=Class.forName("sun.misc.Unsafe");Field f=u.getDeclaredField("theUnsafe");f.setAccessible(true);
  return u.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);
 }
 static void need(boolean v,String m){if(!v)throw new AssertionError(m);}
 public static void main(String[]args)throws Exception{
  int checks=0;
  for(boolean fallbackPresent:new boolean[]{false,true})
   for(boolean blocked:new boolean[]{false,true})
    for(boolean present:new boolean[]{false,true})
     for(int visible:new int[]{View.VISIBLE,View.INVISIBLE,View.GONE,-1})
      for(boolean enabled:new boolean[]{false,true}){
       View fallback=fallbackPresent?(View)allocate(View.class):null;
       ObservedButton button=present?(ObservedButton)allocate(ObservedButton.class):null;
       if(button!=null){button.visible=visible;button.enabled=enabled;}
       View selected=GeneralAppDiagnosticRecoveryTarget.choose(fallback,blocked,button);
       boolean pick=blocked&&present&&visible==View.VISIBLE&&enabled;
       need(selected==(pick?button:fallback),"only the existing eligible owner button may be targeted");
       if(button!=null){
        need(button.visibilityReads==(blocked?1:0),"inactive diagnostics are not queried");
        need(button.enabledReads==(blocked&&visible==View.VISIBLE?1:0),"invisible buttons are not treated as enabled");
        need(button.visible==visible&&button.enabled==enabled,"presentation cannot alter the original button gate");
       }
       checks++;
      }
  System.out.println("{\"pass\":true,\"actual_helper_class_executed\":true,\"readonly_view_selection_cases\":"+checks+",\"android_view_accessors_supplied_by_controlled_host_fixture\":true,\"real_android_layout_verified\":false,\"phone_operations\":0}");
 }
}
