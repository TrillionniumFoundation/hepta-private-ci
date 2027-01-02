"""Value-only central differences; independent of analytic derivative/driver code."""
import mpmath as mp

def differentiate(value_function,t,x,step):
    x=mp.matrix(x)
    base=value_function(t,x)
    dt=(value_function(t+step,x)-value_function(t-step,x))/(2*step)
    gradient=mp.matrix(base.rows,x.rows)
    laplacian=mp.matrix(base.rows,1)
    for axis in range(x.rows):
        plus,minus=mp.matrix(x),mp.matrix(x)
        plus[axis]+=step
        minus[axis]-=step
        fp,fm=value_function(t,plus),value_function(t,minus)
        for i in range(base.rows):
            gradient[i,axis]=(fp[i]-fm[i])/(2*step)
            laplacian[i]+=(fp[i]-2*base[i]+fm[i])/step**2
    return {"value":base,"dt":dt,"gradient":gradient,"laplacian":laplacian}

def mixed_second(scalar_function,t,x,step):
    if len(x)!=2: raise ValueError("declared mixed probe has two spatial dimensions")
    values=[]
    for first,second in ((1,1),(1,-1),(-1,1),(-1,-1)):
        point=mp.matrix(x)
        point[0]+=first*step
        point[1]+=second*step
        values.append(scalar_function(t,point))
    return (values[0]-values[1]-values[2]+values[3])/(4*step**2)

