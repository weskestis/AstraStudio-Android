"""Extract frame-aligned performance controls from a 24 kHz, five-channel f32 stream."""
import sys
import numpy as np
from scipy.fft import rfft
from scipy.ndimage import gaussian_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import find_peaks

def normalize(x, lows=10, highs=96):
    lo, hi = np.percentile(x, [lows, highs])
    return np.clip((x-lo)/max(hi-lo, 1e-6), 0, 1)

def detect(curve, refractory, prominent):
    # Timestamp peaks at the spectral attack, with no artificial beat grid.
    floor = uniform_filter1d(curve, 51, mode='nearest')
    score = np.maximum(0, curve - 0.42*floor)
    threshold = np.percentile(score, 56)
    hits, _ = find_peaks(score, height=max(threshold, 0.09), prominence=prominent, distance=refractory)
    strength = np.zeros_like(curve)
    strength[hits] = np.clip((score[hits] - 0.025) / max(np.percentile(score[hits], 85), .01), 0.16, 1)
    return strength, hits

def decaying(impulses, tau):
    envelope = impulses.copy()
    decay = np.exp(-1/tau)
    for i in range(1,len(envelope)): envelope[i] = max(envelope[i], envelope[i-1]*decay)
    return envelope

def main(src,dst):
    audio=np.memmap(src, np.float32,'r').reshape(-1,5)
    fps=60; hop=400; n=2048
    count=int(np.ceil(len(audio)/hop))
    band_edges=np.array([26,53,86,145,260,480,900,1650,3100,5600,10800])
    idx=np.maximum(1,np.rint(band_edges*n/24000).astype(int))
    pad=np.pad(audio,((n//2,n//2+hop),(0,0)))
    window=np.hanning(n).astype(np.float32)
    windows=np.lib.stride_tricks.sliding_window_view(pad,n,axis=0)[::hop]
    band=[]; flux=[]; previous=None
    for start in range(0,count,128):
        data=windows[start:min(start+128,count)]
        spectrum=np.abs(rfft(data*window,axis=2,workers=2))
        amp=np.sqrt(np.mean(spectrum**2,axis=1))
        comp=np.log1p(amp*0.6)
        if previous is None: previous=comp[0:1]
        differences=np.maximum(0,np.diff(comp,axis=0,prepend=previous))
        previous=comp[-1:]
        band.append(np.stack([np.sqrt(np.mean(amp[:,a:b]**2,axis=1)) for a,b in zip(idx,idx[1:])],1))
        flux.append(np.stack([np.mean(differences[:,a:b],axis=1) for a,b in zip(idx,idx[1:])],1))
    energy=np.concatenate(band); attacks=np.concatenate(flux)
    log=np.log(np.maximum(energy,.0001))
    level=np.stack([normalize(log[:,k],5,92) for k in range(energy.shape[1])],axis=1)
    fl=np.stack([np.clip(attacks[:,k]/max(np.percentile(attacks[:,k],96),.001),0,1.7) for k in range(attacks.shape[1])],axis=1)
    # Heavily compressed sustained bass still varies in its harmonics and local level.
    bassamp=.42*level[:,0]+.38*level[:,1]+.20*level[:,2]
    sub=gaussian_filter1d(bassamp,2)
    kick,hk=detect(.32*fl[:,0]+.43*fl[:,1]+.25*fl[:,2],8,.13)
    snare,hs=detect(.22*fl[:,4]+.24*fl[:,6]+.33*fl[:,7]+.21*fl[:,8],8,.15)
    air,ha=detect(.27*fl[:,8]+.73*fl[:,9],4,.17)
    growl=gaussian_filter1d(.32*level[:,2]+.37*level[:,3]+.22*level[:,4]+.09*level[:,5],1.8)
    jaw=normalize(growl-minimum_filter1d(growl,size=43),5,92)
    timbre=gaussian_filter1d(normalize(log[:,4]*.55+log[:,5]*.45-log[:,2]*.66-log[:,3]*.34,6,94),2.8)
    drive=gaussian_filter1d(.38*sub+.40*growl+.22*level[:,7],16)
    # Two independent ring launch histories keep consecutive hits from restarting an unfinished ripple.
    ring_controls=[]
    for lane in range(2):
        selected=hk[lane::2]
        last=np.searchsorted(selected,np.arange(count),side='right')-1
        ages=np.maximum(0,(np.arange(count)-selected[np.maximum(last,0)])/fps)
        strength=np.where(last>=0,kick[selected[np.maximum(last,0)]],0)
        ring_controls.extend([np.clip(ages,0,1.6),strength])
    curl=np.cumsum((.15+.92*jaw+.50*timbre)/fps)
    flip=np.zeros(count,np.float32)
    for i,t in enumerate(hs):flip[t]=snare[t]*(1 if i%2==0 else -1)
    snap=decaying(np.maximum(0,flip),6)-decaying(np.maximum(0,-flip),6)
    controls=np.column_stack((decaying(kick,6.7),decaying(snare,4.7),decaying(air,3.8),sub,jaw,timbre,drive,curl,snap,*ring_controls))
    controls.astype('<f4').tofile(dst)
    print(f'{count} frames, {len(hk)} bass attacks, {len(hs)} snare-band accents, {len(ha)} treble accents',flush=True)
    print('Level distribution',np.round(np.percentile(controls[:,:7],[10,50,90],axis=0),2))
if __name__=='__main__':main(*sys.argv[1:])
