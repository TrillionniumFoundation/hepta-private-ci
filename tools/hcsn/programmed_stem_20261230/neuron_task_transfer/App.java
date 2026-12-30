import java.awt.BorderLayout;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.channels.FileChannel;
import java.nio.file.*;
import java.util.*;
import javax.swing.*;

/** One disposable, fixed-domain Swing test instance. No external controller or personal data. */
public final class App {
    static final Path BOOK = Paths.get("book.log");
    static final Path NEXT = Paths.get("book.part");
    static final String TITLE = "HCSN Private Draft Board";
    final int channel, stop;
    final String[] issued;
    String book = "";
    JTextField input;
    JTextArea display;

    static void need(boolean ok) {
        if (!ok) throw new IllegalArgumentException();
    }
    static byte[] ascii(String value) {
        return value.getBytes(StandardCharsets.US_ASCII);
    }
    static String read() throws IOException {
        need(Files.isRegularFile(BOOK, LinkOption.NOFOLLOW_LINKS) && Files.size(BOOK) <= 4096);
        byte[] data = Files.readAllBytes(BOOK);
        String value = new String(data, StandardCharsets.US_ASCII);
        need(Arrays.equals(ascii(value), data));
        return value;
    }

    static final class Undo {
        final TreeMap<String,String> rows;
        final int serial, slot, number;
        Undo(Map<String,String> entries, int n, int at, int action) {
            rows = new TreeMap<>(entries);
            serial = n;
            slot = at;
            number = action;
        }
    }

    final class State {
        int serial, rev, seq;
        TreeMap<String,String> rows = new TreeMap<>();
        final ArrayDeque<Undo> history = new ArrayDeque<>();

        String apply(String ticket) {
            need(seq < issued.length && issued[seq].equals(ticket));
            int owner = ticket.charAt(0) - '0';
            int n = Integer.parseInt(ticket.substring(1,3));
            int r = Integer.parseInt(ticket.substring(3,5));
            int action = ticket.charAt(5) - '0';
            int slot = ticket.charAt(6) - '0';
            int guard = Integer.parseInt(ticket.substring(7,9));
            need(owner == channel && seq+1 == n && rev == r);
            need(action <= 6 && slot / 2 + 1 == channel);
            String status, shown = null;
            if (action == 6) {
                Undo previous = history.peek();
                need(previous != null && previous.slot == slot && guard == previous.number);
                rows = history.pop().rows;
                serial = previous.serial;
                rev++;
                status = "undone";
            } else {
                String kind = action < 3 ? "A" : "C";
                String hit = null;
                for (Map.Entry<String,String> e : rows.entrySet()) {
                    if (e.getKey().startsWith(kind) && e.getValue().split("@")[1].equals(""+slot)) {
                        need(hit == null);
                        hit = e.getKey();
                    }
                }
                if (action % 3 == 2) {
                    need(hit != null && Integer.parseInt(hit.substring(1)) == guard);
                    history.push(new Undo(rows, serial, slot, n));
                    rows.remove(hit);
                    rev++;
                    status = "removed";
                } else if (action % 3 == 1) {
                    need(guard == 0);
                    status = "listed";
                    shown = hit == null ? "" : rows.get(hit);
                } else {
                    need(guard == 0);
                    if (hit != null) {
                        status = "conflict";
                    } else {
                        history.push(new Undo(rows, serial, slot, n));
                        String id = kind + (++serial);
                        String hour = Integer.toString(109 + slot).substring(1);
                        String stamp = "20350211T" + hour;
                        rows.put(id, id + "@" + slot + "@" + stamp + "0000Z@" +
                                (kind.equals("A") ? "-" : stamp + "1500Z"));
                        rev++;
                        status = "added";
                    }
                }
            }
            seq++;
            String all = String.join(",",rows.values());
            return ticket+"|"+status+"|"+rev+"|"+serial+"|"+history.size()+"|"+
                    (shown == null ? all : shown)+"|"+all+"\n";
        }
    }

    State rebuild(String lines) {
        State s = new State();
        if (!lines.isEmpty()) {
            need(lines.endsWith("\n"));
            for (String line : lines.substring(0,lines.length()-1).split("\n",-1)) {
                need(line.length() >= 9 && s.apply(line.substring(0,9)).equals(line+"\n"));
            }
        }
        return s;
    }

    App(int s, int interrupt, String[] permits, String witness) throws IOException {
        channel = s;
        stop = interrupt;
        issued = permits;
        need(channel == 1 || channel == 2);
        need(stop >= 0 && stop <= 2 && permits.length == 12);
        for (String t : issued) need(t.matches("[0-9]{9}"));
        if (witness.isEmpty() && Files.notExists(BOOK, LinkOption.NOFOLLOW_LINKS))
            Files.createFile(BOOK);
        book = read();
        if (!book.equals(witness)) {
            System.out.println("DRIFT");
            System.exit(73);
        }
        rebuild(book);
        if (Files.exists(NEXT, LinkOption.NOFOLLOW_LINKS)) {
            need(Files.isRegularFile(NEXT, LinkOption.NOFOLLOW_LINKS));
            Files.delete(NEXT);
        }
    }

    void report(String text) {
        if (display != null) display.setText(text);
        System.out.println(display == null ? text : display.getText());
        System.out.flush();
    }

    void accept(String command) throws IOException {
        if (!book.equals(read())) {
            report("DRIFT");
            return;
        }
        State state = rebuild(book);
        String record;
        try {
            record = state.apply(command);
        } catch (IllegalArgumentException bad) {
            report("REJECT");
            return;
        }
        String updated = book + record;
        Files.write(NEXT, ascii(updated), StandardOpenOption.CREATE_NEW);
        try (FileChannel f = FileChannel.open(NEXT, StandardOpenOption.WRITE)) {
            f.force(true);
        }
        if (stop == 1) Runtime.getRuntime().halt(71);
        Files.move(NEXT, BOOK, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE);
        if (stop == 2) Runtime.getRuntime().halt(72);
        need(read().equals(updated));
        book = updated;
        report(record.trim());
    }

    void show() {
        JFrame view = new JFrame(TITLE);
        view.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        input = new JTextField();
        display = new JTextArea(5, 92);
        display.setEditable(false);
        display.setLineWrap(true);
        display.setFocusable(false);
        view.add(new JLabel("Offline draft ledger | no appointments or external actions"),BorderLayout.NORTH);
        view.add(display,BorderLayout.CENTER);
        view.add(input,BorderLayout.SOUTH);
        input.addActionListener(e -> {
            need(input.isFocusOwner());
            String value = input.getText();
            input.setText("");
            try { accept(value); }
            catch (Exception failed) { Runtime.getRuntime().halt(74); }
        });
        input.addMouseListener(new java.awt.event.MouseAdapter() {
            @Override public void mouseReleased(java.awt.event.MouseEvent e) {
                input.requestFocusInWindow();
                SwingUtilities.invokeLater(() -> System.out.println("CLICK " + input.isFocusOwner()));
            }
        });
        view.pack();
        view.setVisible(true);
        input.requestFocusInWindow();
        report("READY "+rebuild(book).seq);
        java.awt.Point at = input.getLocationOnScreen();
        System.out.println("FIELD "+(at.x+input.getWidth()/2)+" "+(at.y+input.getHeight()/2));
    }

    public static void main(String[] args) throws Exception {
        need(args.length == 0);
        boolean cli = "isolated-pipe".equals(System.getenv("PRIVATE_BOARD"));
        if (cli) {
            need(System.getenv("DISPLAY") == null && Boolean.getBoolean("java.awt.headless"));
        } else {
            need("isolated-v1".equals(System.getenv("PRIVATE_BOARD")));
            need(System.getenv("DISPLAY").matches(":[0-9]+") && System.getenv("XAUTHORITY").contains("xvfb-run"));
        }
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in,StandardCharsets.US_ASCII));
        String header = in.readLine();
        need(header != null && header.matches("[12][012]"));
        String[] grants = in.readLine().split(" ", -1);
        String witness = new String(Base64.getDecoder().decode(in.readLine()),StandardCharsets.US_ASCII);
        App app = new App(header.charAt(0)-'0',header.charAt(1)-'0',grants,witness);
        if (cli) {
            app.report("READY "+app.rebuild(app.book).seq);
            String command;
            while ((command = in.readLine()) != null) {
                need(command.matches("[0-9]{1,9}"));
                app.accept(command);
            }
        } else {
            need(in.readLine() == null);
            SwingUtilities.invokeLater(app::show);
        }
    }
}
