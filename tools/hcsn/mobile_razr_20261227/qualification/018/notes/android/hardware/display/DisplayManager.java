package android.hardware.display;
public class DisplayManager {
 public android.view.Display exact=new android.view.Display(); public int calls,last=-1; public boolean fail;
 public android.view.Display getDisplay(int id){calls++;last=id;if(fail)throw new SecurityException("fixture");return exact;}
}
