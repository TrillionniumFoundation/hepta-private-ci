// Real Swing cell editors, sorter and UndoManager. No window, clipboard or device input.
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.regex.*;
import javax.swing.*;
import javax.swing.table.*;
import javax.swing.undo.*;

final class JApp {
    static final String PLAN="e67eafa0ca1427b1b5cc37128858373a927589ddfa3d914dbfea2c07aab5a75c";
    static final String[] IDS={"AF","AS","EU","NA","OC","SA"};
    static void need(boolean b){if(!b)throw new IllegalArgumentException("workbook contract");}
    static String digest(String text)throws Exception {
        byte[] raw=MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.US_ASCII));
        StringBuilder out=new StringBuilder();
        for(byte b:raw)out.append(Integer.toHexString((b&255)+256).substring(1));
        return out.toString();
    }

    static final class Rows extends DefaultTableModel implements StateEditable {
        Rows(){super(new String[]{"Region","Initial","Stock","Delta","Generation"},0);}
        @Override public Class<?> getColumnClass(int c){return c==0?String.class:Integer.class;}
        @Override public boolean isCellEditable(int r,int c){return c>=2&&c<=4;}
        public void storeState(Hashtable<Object,Object> state){
            for(int r=0;r<6;r++)for(int c=2;c<=4;c++)state.put(5*r+c,getValueAt(r,c));
        }
        public void restoreState(Hashtable<?,?> state){
            for(Object key:state.keySet()){
                int i=(Integer)key;
                setValueAt(state.get(key),i/5,i%5);
            }
        }
        String snapshot(){
            StringJoiner rows=new StringJoiner(";");
            for(int r=0;r<6;r++){
                StringJoiner cells=new StringJoiner(",");
                for(int c=0;c<5;c++)cells.add(getValueAt(r,c).toString());
                rows.add(cells.toString());
            }
            return rows.toString();
        }
    }
    final Rows model=new Rows();
    final JTable table=new JTable(model);
    final UndoManager undo=new UndoManager();
    final String before;
    int edits=0,events=0,reordered=0;

    void type(int view,int col,int value){
        need(SwingUtilities.isEventDispatchThread()&&table.editCellAt(view,col));
        JTextField input=(JTextField)table.getEditorComponent();
        input.setText(Integer.toString(value));
        need(table.getCellEditor().stopCellEditing()&&!table.isEditing());
        need(Integer.valueOf(value).equals(table.getValueAt(view,col)));
        edits++;
    }

    JApp(String proposal,String initial) {
        String[] req=proposal.substring(2,proposal.length()-2).split("\\],\\[",-1);
        String[] rows=initial.split(";",-1);
        need(req.length==6&&rows.length==6);
        Map<String,Integer> goals=new HashMap<>();
        for(int i=0;i<6;i++){
            Matcher m=Pattern.compile("\"([A-Z]{2})\",100,([1-9][0-9]{2})").matcher(req[i]);
            need(m.matches()&&IDS[i].equals(m.group(1)));
            goals.put(m.group(1),Integer.valueOf(m.group(2)));
            String[] cells=rows[i].split(",",-1);
            need(cells.length==5&&cells[0].equals(IDS[i]));
            Object[] values={cells[0],Integer.valueOf(cells[1]),Integer.valueOf(cells[2]),
                             Integer.valueOf(cells[3]),Integer.valueOf(cells[4])};
            need(rows[i].equals(IDS[i]+",100,100,0,0"));
            model.addRow(values);
        }
        before=model.snapshot();
        need(initial.equals(before));
        table.setDefaultEditor(Integer.class,new DefaultCellEditor(new JTextField()){
            @Override public Object getCellEditorValue(){
                return Integer.valueOf(((JTextField)getComponent()).getText());
            }
        });
        table.setAutoCreateRowSorter(true);
        table.getRowSorter().setSortKeys(Collections.singletonList(new RowSorter.SortKey(0,SortOrder.DESCENDING)));
        model.addTableModelListener(e->events++);
        StateEdit batch=new StateEdit(model,"Allocate");
        for(int v=0;v<6;v++){
            need(table.convertRowIndexToModel(v)==5-v);
            reordered++;
            String key=(String)table.getValueAt(v,0);
            int goal=goals.get(key),old=(Integer)table.getValueAt(v,1);
            need(goal>old&&(goal-old)%10==0);
            type(v,2,goal);
            type(v,3,goal-old);
            type(v,4,1);
        }
        batch.end();
        need(undo.addEdit(batch)&&undo.canUndo()&&events==18);
        show("saved");
    }
    void show(String phase){
        System.out.println(phase+" "+model.snapshot()+" "+edits+" "+events+" "+reordered);
    }
    void accept(String message){
        if(!message.equals("confirm "+model.snapshot())){
            System.out.println("hold");
            return;
        }
        need(undo.canUndo());
        undo.undo();
        need(before.equals(model.snapshot())&&!undo.canUndo()&&events==36);
        undo.discardAllEdits();
        for(int i=0;i<6;i++)type(i,4,2);
        need(events==42&&!undo.canRedo());
        show("restored");
    }
    public static void main(String[] args)throws Exception {
        need(java.awt.GraphicsEnvironment.isHeadless());
        BufferedReader in=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.US_ASCII));
        String p=in.readLine(),rows=in.readLine();
        need(PLAN.equals(digest(p)));
        JApp[] app=new JApp[1];
        SwingUtilities.invokeAndWait(()->app[0]=new JApp(p,rows));
        for(String line;(line=in.readLine())!=null;){
            final String q=line;
            if(q.startsWith("close ")){
                SwingUtilities.invokeAndWait(()->{
                    JApp a=app[0];
                    need(q.equals("close "+a.model.snapshot())&&a.edits==24&&a.events==42);
                    System.out.println("closed");
                });
                return;
            }
            SwingUtilities.invokeAndWait(()->app[0].accept(q));
        }
        throw new EOFException("missing observed terminal state");
    }
}
