package org.trillionnium.hepta.hcsn.renewal;
/** HOST test-only factory bridge: Java Proxy cannot return a nonpublic type across a module. */
public final class LeasedStemHostFactoryPort implements LeasedStemDenseKernel.Factory {
    public interface Port {Object create(double[][] values,long deadline);}
    private final Port port;
    public LeasedStemHostFactoryPort(Port port){this.port=port;}
    public LeasedStemDenseKernel create(double[][] values,long deadline){
        return (LeasedStemDenseKernel)port.create(values,deadline);
    }
}
