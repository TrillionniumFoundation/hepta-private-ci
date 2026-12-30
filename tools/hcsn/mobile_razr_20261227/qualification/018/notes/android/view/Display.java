package android.view;
public class Display {
 public int id=978,width=1224,height=2992,rotation=0,rotationReads; public String name="hepta-bg-test";
 public boolean valid=true,rotateDuringRead,fail;
 public boolean isValid(){return valid;} public int getDisplayId(){return id;} public String getName(){return name;}
 public int getRotation(){int r=rotation; if(rotateDuringRead&&rotationReads++>0)r=(r+1)%4; return r;}
 public void getRealSize(android.graphics.Point p){if(fail)throw new SecurityException("fixture unavailable");p.x=width;p.y=height;}
}
