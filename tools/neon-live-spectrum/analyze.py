"""Bake the time/frequency data a 60 Hz draw call reads for this recording."""
import sys
import numpy as np
from scipy.fft import rfft
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from scipy.signal import find_peaks

def scaled(x,lo,hi):
    return np.clip((x-lo)/np.maximum(hi-lo,1.e-7),0.,1.)

def spectrum(windows,n,centres,count):
    bins=np.arange(n//2+1)*24000/n
    # Triangular filters with a minimum bin width avoid empty low bands.
    weights=np.maximum(0.,1.-np.abs(bins[:,None]-centres[None,:])/np.maximum(centres*.081,24000/n*1.25))
    weights=(weights/np.maximum(weights.sum(axis=0),1.e-12)).astype('f')
    w=np.hanning(n).astype('f')
    out=np.empty((count,len(centres),2),'f')
    for i in range(0,count,96):
        blk=windows[i:min(i+96,count)]
        mag=np.abs(rfft(blk*w,axis=-1,workers=2))**2
        for side,chan in enumerate(((0,3),(1,4))):
            power=.78*mag[:,chan[0]]+.16*mag[:,chan[1]]+.06*mag[:,2]
            out[i:i+len(blk),:,side]=(power@weights)/(n*n)
    return out

def main(src,dst):
    x=np.memmap(src,np.float32,'r').reshape(-1,5)
    count=(len(x)+399)//400; N=80; W=160
    hz=np.geomspace(31.5,10800,N)
    out=np.empty((count,N,2),'f')
    for length,select in ((4096,hz<300),(1536,(hz>=300)&(hz<1700)),(768,hz>=1700)):
        pad=np.pad(x,((length//2,length//2+400),(0,0)))
        frames=np.lib.stride_tricks.sliding_window_view(pad,length,axis=0)[::400]
        out[:,select]=spectrum(frames,length,hz[select],count)
    db=10*np.log10(np.maximum(out,1e-12))
    active=db.max(axis=(1,2))>-51
    p15,p93=np.percentile(db[active],[15,93],axis=(0,2))
    ref=np.maximum(p93,-65.)
    z=scaled(db,ref[None,:,None]-38,ref[None,:,None]+2)
    expressive=scaled(db,np.minimum(p15,p93-13)[None,:,None]-2,ref[None,:,None]+1)
    audible=scaled(db,-78,-52)
    instant=((.42*z**1.85+.58*expressive**1.22)*audible).astype('f')
    env=instant.copy()
    for i in range(1,count):
        prev=env[i-1]
        env[i]=np.where(instant[i]>prev,.77*instant[i]+.23*prev,.22*instant[i]+.78*prev)
    env=np.clip(env,0,1)
    peaks=env.copy()
    for i in range(1,count):peaks[i]=np.maximum(peaks[i],peaks[i-1]-.012)
    bands=env.mean(axis=2)
    flux=np.maximum(0,np.diff(z,axis=0,prepend=z[:1])).mean(axis=2)
    def accents(rows,distance):
        f=flux[:,rows].mean(axis=1)
        f=np.minimum(1.8,f/max(np.percentile(f[active],96),.001))
        ids,_=find_peaks(f,distance=distance,prominence=.26,height=.25)
        impulses=np.zeros(count,'f');impulses[ids]=np.clip(f[ids]/1.22,.17,1)
        return impulses
    kick=accents((hz>32)&(hz<150),10)
    snare=accents((hz>550)&(hz<4300),9)
    hat=accents(hz>4700,5)
    def decay(v,tau):
        a=v.copy(); d=np.exp(-1/tau)
        for i in range(1,count):a[i]=max(a[i],d*a[i-1])
        return a
    low=bands[:,hz<153].mean(1)
    mid=bands[:,(hz>=153)&(hz<1700)].mean(1)
    high=bands[:,hz>=1700].mean(1)
    level=scaled(db.max(axis=(1,2)),-60,-22)
    phase=np.cumsum((.09+.55*mid+.33*low)*level)/60
    beat=decay(kick,7);snap=decay(snare,5);tick=decay(hat,4)
    front=x[:,:2].copy()
    wav=np.empty((count,W,2),'f')
    pad=np.pad(front,((920,920),(0,0)))
    offsets=np.rint(np.linspace(0,717,W)).astype(int)
    for i in range(count):
        c=i*400+920-359
        seg=pad[c-90:c+92].mean(axis=1)
        cross=np.nonzero((seg[:-1]<=0)&(seg[1:]>0))[0]
        shift=int(cross[np.argmin(np.abs(cross-90))]-90) if len(cross) else 0
        wav[i]=np.clip(pad[c+shift+offsets]/1.04,-1,1)
    controls=np.column_stack((low,mid,high,beat,snap,tick,kick,snare,hat,level,phase))
    data=np.column_stack((controls,env[:,:,0],env[:,:,1],peaks[:,:,0],peaks[:,:,1],wav[:,:,0],wav[:,:,1])).astype('<f4')
    data.tofile(dst)
    print(f'{count} frames; {N} frequency bins for each side, {W} waveform points per channel; strokes: {np.count_nonzero(kick)}, {np.count_nonzero(snare)}, {np.count_nonzero(hat)}',flush=True)
if __name__=='__main__': main(*sys.argv[1:])
