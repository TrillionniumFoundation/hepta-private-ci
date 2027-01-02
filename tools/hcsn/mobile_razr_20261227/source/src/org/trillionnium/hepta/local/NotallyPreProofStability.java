package org.trillionnium.hepta.local;

import android.os.SystemClock;
import android.content.Context;
import android.graphics.Point;
import android.graphics.Rect;
import android.hardware.display.DisplayManager;
import android.view.Display;
import android.view.accessibility.AccessibilityWindowInfo;

/** A read-only preflight; it is never an ownership proof or an input grant. */
final class NotallyPreProofStability {
    private NotallyPreProofStability() {}

    interface Probe extends AutoCloseable {
        boolean same(Probe other);
        void close();
    }
    interface Port {
        long now();
        void requireCurrent() throws Exception;
        void pause(long millis) throws Exception;
        Probe read(long originalDeadline) throws Exception;
    }

    static boolean eligible(boolean image, boolean preparation, String code,
            boolean grant, boolean localWrite, boolean forbidden, boolean created,
            int actions, boolean titleTyped, boolean bodyTyped, boolean left,
            boolean reopened, boolean supported) {
        return !image && !preparation && "GENERAL_APP_CAPTURE".equals(code)
                && grant && localWrite && !forbidden && created && actions == 1
                && !titleTyped && !bodyTyped && !left && !reopened && supported;
    }

    static void beforeFirstOwnershipRead(final GeneralAppSession.Run run,
            GeneralAppObservation.Graph first, final long deadline,
            final GeneralAppObservation.GraphReadRecovery recovery,
            boolean image, boolean preparation, String code) throws Exception {
        if (image || preparation || !"GENERAL_APP_CAPTURE".equals(code)
                || run.notallyWriteGrant == null || run.notes == null) return;
        GeneralAppNotes.Progress p = run.notes;
        if (!eligible(image, preparation, code, true, p.localWrite, p.writeForbidden,
                p.created, run.actions, p.titleTyped, p.bodyTyped, p.leftEditor,
                p.reopenAccepted, GeneralAppNotallyNotes.supports(run.resource.target()))) return;
        need(first != null && !first.closed && first.run == run
                && recovery != null && recovery.deadline == deadline, "CUSTODY");
        final GeneralAppNotallyWriteTool.Grant grant = run.notallyWriteGrant;
        Port port = new Port() {
            public long now() { return SystemClock.elapsedRealtime(); }
            public void requireCurrent() throws Exception {
                need(run.notallyWriteGrant == grant, "GRANT_CHANGED");
                run.requireCurrent();
                run.resource.requireReadActive();
                grant.requireCurrent();
            }
            public void pause(long millis) throws Exception { Thread.sleep(millis); }
            public Probe read(long originalDeadline) throws Exception {
                need(originalDeadline == deadline, "DEADLINE_CHANGED");
                return checkedProbe(GeneralAppObservation.Graph.readCapture(run, deadline, recovery), true);
            }
        };
        port.requireCurrent();
        GeneralAppObservation.requireGraphReadBudget(port.now(), deadline, false);
        // Reject a translated entering window before expensive ownership RPCs.
        // This SDK read grants no ownership or input authority.
        requireStable(port, checkedProbe(first, false), deadline);
    }

    static void requireStable(Port port, Probe first, long originalDeadline) throws Exception {
        need(port != null && first != null, "MISSING_FIRST_GRAPH");
        port.requireCurrent();
        long began = port.now();
        GeneralAppObservation.requireGraphReadBudget(began, originalDeadline, false);
        long pause = Math.min(125L, Math.max(0L, originalDeadline - began - 1001L));
        if (pause > 0L) port.pause(pause);
        long after = port.now();
        need(after >= began, "CLOCK_CHANGED");
        port.requireCurrent();
        GeneralAppObservation.requireGraphReadBudget(after, originalDeadline, false);
        Probe second = port.read(originalDeadline);
        need(second != null, "MISSING_SECOND_GRAPH");
        try {
            port.requireCurrent();
            long completed = port.now();
            need(completed >= after, "CLOCK_CHANGED");
            GeneralAppObservation.requireGraphReadBudget(completed, originalDeadline, false);
            if (!first.same(second)) {
                throw new GeneralAppObservation.StaleFrame("GENERAL_APP_NOTALLY_PRE_PROOF_GRAPH_CHANGED");
            }
        } finally {
            second.close();
        }
    }

    static final class Viewport {
        final int display, width, height, rotation;
        Viewport(int display, int width, int height, int rotation) {
            this.display = display; this.width = width;
            this.height = height; this.rotation = rotation;
        }
        boolean same(Viewport other) {
            return other != null && display == other.display
                    && width == other.width && height == other.height && rotation == other.rotation;
        }
    }
    interface GeometryRead {
        Viewport read(GeneralAppObservation.Graph graph) throws Exception;
    }
    static void requireInViewport(Viewport viewport, int ownedDisplay,
            int windowDisplay, int windowType, int left, int top,
            int right, int bottom) throws GeneralAppObservation.StaleFrame {
        if (viewport == null || ownedDisplay <= 1 || viewport.display != ownedDisplay
                || viewport.width <= 0 || viewport.height <= 0
                || viewport.rotation < 0 || viewport.rotation > 3) {
            throw staleGeometry("VIEWPORT_UNAVAILABLE");
        }
        if (windowDisplay != ownedDisplay || windowType != AccessibilityWindowInfo.TYPE_APPLICATION
                || left < 0 || top < 0 || right <= left || bottom <= top
                || right > viewport.width || bottom > viewport.height) {
            throw staleGeometry("WINDOW_OUTSIDE_OWNED_VIEWPORT");
        }
    }
    static Viewport readViewport(DisplayManager manager, int ownedDisplay,
            String expectedName) throws GeneralAppObservation.StaleFrame {
        if (manager == null || ownedDisplay <= 1 || expectedName == null) {
            throw staleGeometry("VIEWPORT_UNAVAILABLE");
        }
        try {
            Display exact = manager.getDisplay(ownedDisplay);
            if (exact == null || !exact.isValid() || exact.getDisplayId() != ownedDisplay
                    || !expectedName.equals(exact.getName())) throw staleGeometry("VIEWPORT_UNAVAILABLE");
            int beforeRotation = exact.getRotation();
            Point size = new Point();
            exact.getRealSize(size);
            int afterRotation = exact.getRotation();
            if (!exact.isValid() || exact.getDisplayId() != ownedDisplay
                    || !expectedName.equals(exact.getName()) || beforeRotation != afterRotation
                    || beforeRotation < 0 || beforeRotation > 3 || size.x <= 0 || size.y <= 0) {
                throw staleGeometry("VIEWPORT_CHANGED_OR_UNAVAILABLE");
            }
            return new Viewport(ownedDisplay, size.x, size.y, afterRotation);
        } catch (RuntimeException unavailable) {
            throw staleGeometry("VIEWPORT_UNAVAILABLE");
        }
    }
    private static Viewport androidGeometry(GeneralAppObservation.Graph graph) throws Exception {
        GeneralAppSession.Run run = graph.run;
        int ownedDisplay = run.resource.display;
        if (graph.window == null || graph.window.info == null
                || graph.window.display != ownedDisplay || ownedDisplay <= 1) {
            throw staleGeometry("VIEWPORT_UNAVAILABLE");
        }
        try {
            DisplayManager manager = (DisplayManager) run.resource.app.getSystemService(Context.DISPLAY_SERVICE);
            Viewport viewport = readViewport(manager, ownedDisplay, "hepta-bg-" + run.resource.generation);
            Rect bounds = new Rect();
            graph.window.info.getBoundsInScreen(bounds);
            requireInViewport(viewport, ownedDisplay, graph.window.display, graph.window.info.getType(),
                    bounds.left, bounds.top, bounds.right, bounds.bottom);
            return viewport;
        } catch (RuntimeException unavailable) {
            throw staleGeometry("VIEWPORT_UNAVAILABLE");
        }
    }
    private static Probe checkedProbe(GeneralAppObservation.Graph graph, boolean owned) throws Exception {
        return checkedProbe(graph, owned, new GeometryRead() {
            public Viewport read(GeneralAppObservation.Graph value) throws Exception {
                return androidGeometry(value);
            }
        });
    }
    static Probe checkedProbe(GeneralAppObservation.Graph graph, boolean owned,
            GeometryRead geometry) throws Exception {
        boolean returned = false;
        try {
            need(graph != null && !graph.closed && graph.run != null && geometry != null, "CUSTODY");
            Viewport viewport = geometry.read(graph);
            if (viewport == null) throw staleGeometry("VIEWPORT_UNAVAILABLE");
            Probe value = new GraphProbe(graph, owned, viewport);
            returned = true;
            return value;
        } finally {
            // captureOnce retains the first graph; failed temporary reads close here.
            if (!returned && owned && graph != null) graph.close();
        }
    }
    private static GeneralAppObservation.StaleFrame staleGeometry(String detail) {
        return new GeneralAppObservation.StaleFrame("GENERAL_APP_NOTALLY_PRE_PROOF_" + detail);
    }
    private static final class GraphProbe implements Probe {
        private final GeneralAppObservation.Graph graph;
        private final boolean owned;
        private final Viewport viewport;
        GraphProbe(GeneralAppObservation.Graph graph, boolean owned) {
            this(graph, owned, null);
        }
        GraphProbe(GeneralAppObservation.Graph graph, boolean owned, Viewport viewport) {
            need(graph != null, "MISSING_GRAPH");
            this.graph = graph;
            this.owned = owned;
            this.viewport = viewport;
        }
        public boolean same(Probe other) {
            if (!(other instanceof GraphProbe)) return false;
            GraphProbe peer = (GraphProbe) other;
            GeneralAppObservation.Graph right = peer.graph;
            if (viewport == null ? peer.viewport != null : !viewport.same(peer.viewport)) return false;
            return !graph.closed && !right.closed && graph.run == right.run
                    && graph.sha256 != null && graph.sha256.equals(right.sha256)
                    && graph.window.same(right.window);
        }
        public void close() { if (owned) graph.close(); }
    }

    private static void need(boolean ok, String code) {
        if (!ok) throw new IllegalStateException("GENERAL_APP_NOTALLY_PRE_PROOF_" + code);
    }
}
