package org.trillionnium.hepta.local;
/** No Android UI/service is initialized by the HOST exception-path fixture. */
public final class HeptaAccessibilityService {
 public static String message(Throwable error){String text=error.getMessage();return text==null?error.getClass().getName():text;}
 public static HeptaAccessibilityService connected(){throw new AssertionError("no capture in error-origin regression");}
}
