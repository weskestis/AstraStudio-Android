from pathlib import Path
import hashlib
import json
import sys
import subprocess
import numpy as np
from scipy import signal
from scipy.io import wavfile

source = Path('input.wav')
rate, data = wavfile.read(source, mmap=True)
assert rate == 192000 and data.shape == (57600000, 2) and data.dtype == np.float32
duration = len(data) / rate
project = json.loads(Path('v10_timing.json').read_text())
control_rate = 250
times = np.arange(int(duration*control_rate)+1)/control_rate
layout = '7.1.4'
root = Path('Imperial_March_v10_Siege_Engine_7.1.4_192kHz_32Float.wv')
stereo_weight = 2**-.5
def seconds(beat):
    return 60/132*min(beat,32) + (60*32/18*np.log1p((18/132)*np.clip(beat-32,0,32)/32)) + .4*max(0,beat-64)

assert abs(seconds(project['regions'][7][2]+project['regions'][7][3])-duration) < 1e-6
# FX lane envelopes are taken from audio-trigger notes and their actual pan automation.
groups = {'saber':{13,26,27,28,37}, 'blast':{14,25,29,30}, 'fill':{6,12,32,33,36,46}}
env = {k:np.zeros((len(times), 2)) for k in groups}
clips = {clip['slot']: clip for clip in project['clips']}
for _, slot, start, length, _, _ in project['regions']:
    lane = slot % 50
    group = next((k for k,v in groups.items() if lane in v), None)
    if group is None: continue
    clip = clips[slot]
    pan = np.array(clip['automation'][1])
    for _, onset, beats, _, velocity in clip['notes']:
        if onset >= length: continue
        begin = seconds(start+onset)
        finish = min(duration,seconds(start+min(length,onset+beats))+(.09 if group=='saber' else .06))
        if finish <= begin: continue
        left = np.searchsorted(times, begin)
        right = np.searchsorted(times, finish)
        tt = times[left:right]
        phase = (tt-begin)/(finish-begin)
        envelope = velocity*np.minimum(1,(tt-begin)/.012)*np.minimum(1,(finish-tt)/.06)
        if len(pan):
            p = np.interp(onset+phase*beats,pan[:,0],pan[:,1])
        else:
            p = np.full(len(tt),project['tracks'][lane].get('pan',0))
        for ch in (0,1):
            direction = p if ch==1 else -p
            level = envelope*np.sqrt(np.clip((1+direction)/2,0,1))
            env[group][left:right,ch] = np.maximum(env[group][left:right,ch],level)

# Gradual changes in the bed across the three authored drops. Cue automation
# rides on top of this continuous bed so movement follows track events.
def section(values):
    beats = [0,64,192,288,416,512,640,704]
    t=[0.]; v=[values[0]]
    for b,new,old in zip(beats[1:],values[1:],values):
        t.extend([seconds(b)-.16,seconds(b)+.16]); v.extend([old,new])
    return np.interp(times,t,v)[:,None]
rear = section([.72,.90,.76,1.13,.75,1.05,1.08,.80])
over = section([.78,.80,.94,.94,.85,1.13,1.08,.86])
saber,blast,fill = env['saber'],env['blast'],env['fill']
side_g = np.ascontiguousarray(.68 + .24*fill + .25*blast)
back_g = np.ascontiguousarray(.48*rear + .46*blast + .36*saber)
high_front_g = np.ascontiguousarray(.37*over + .72*saber + .34*fill)
high_back_g = np.ascontiguousarray(.33*over + .60*saber + .38*blast + .20*fill)
def crossover(f,order):
    return signal.butter(order,f,fs=rate,output='sos')
sub_sos, low_sos, high_sos, air_sos = [crossover(f,o) for f,o in [(76,4),(160,3),(1400,2),(3300,2)]]
def low(sos, x): return signal.sosfiltfilt(sos,x,axis=0)
digest = hashlib.sha256()
peaks=np.zeros(12); power=np.zeros(12); max_error=0.; count=0
verify=Path('v10_render_check.json')
cmd=['ffmpeg','-v','error','-y','-f','f32le','-ar',str(rate),'-ch_layout',layout,'-i','pipe:0','-map','0:a','-c:a','wavpack','-compression_level','3',str(root)]
proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
try:
 for k in range(0,len(data),rate):
    n=min(rate,len(data)-k)
    pad=int(rate*.18)
    lo=max(0,k-pad); hi=min(len(data),k+n+pad)
    x=data[lo:hi].astype(np.float64)
    seg=slice(k-lo,k-lo+n)
    m=x.mean(axis=1); common=m[seg]
    bass=low(sub_sos,m)[seg]
    lows=low(low_sos,x)
    upper=x-lows
    midlo=low(high_sos,upper)
    air=upper-low(air_sos,upper)
    upperside=(upper[:,0]-upper[:,1])*.5
    midside=(midlo[:,0]-midlo[:,1])*.5
    # Compact spatial returns stay dry. Short, low-level offset taps create
    # distinct rear and overhead images while the rhythmic attack stays forward.
    def sidepair(z): return np.column_stack((z,-z))
    def taps(z,millis):
        i=np.arange(k-lo,k-lo+n)[:,None] - np.round(rate*.001*np.asarray(millis)).astype(int)
        return np.where(i>=0,z[np.maximum(i,0),np.arange(2)],0.)
    side = .34*upper[seg] + .62*sidepair(upperside[seg])
    upper_diff=sidepair(upperside)
    back = .24*upper[seg]+.32*sidepair(midside[seg])+.38*taps(upper_diff,[3.1,4.3])
    front_air = .43*air[seg] + .16*(upper[seg]-midlo[seg]) + .20*sidepair(upperside[seg]-midside[seg])
    air_diff = sidepair((air[:,0]-air[:,1])*.5)
    back_air = .34*taps(air,[2.6,3.4]) + .40*taps(air_diff,[5.2,4.6])+.15*(upper[seg]-midlo[seg])
    t=(np.arange(n)+k)/rate
    def ride(g): return np.column_stack([np.interp(t,times,g[:,c]) for c in (0,1)])
    out=np.empty((n,12),dtype='<f4')
    out[:,2]=.52*common+.12*lows[seg].mean(axis=1)
    out[:,3]=.24*bass
    out[:,4:6]=back*ride(back_g)
    out[:,6:8]=side*ride(side_g)
    out[:,8:10]=front_air*ride(high_front_g)
    out[:,10:12]=back_air*ride(high_back_g)
    # Compensate the reference fold so the accepted stereo dynamics survive.
    folded_returns=stereo_weight*(out[:,2,None].astype('d')+out[:,4:6].astype('d')+out[:,6:8].astype('d'))+.5*(out[:,8:10].astype('d')+out[:,10:12].astype('d'))
    out[:,:2]=x[seg]-folded_returns
    if not np.isfinite(out).all(): raise ValueError('nonfinite samples')
    max_error=max(max_error,float(np.max(np.abs(out[:,:2].astype('d')+folded_returns-x[seg]))))
    peaks=np.maximum(peaks,np.max(abs(out),axis=0))
    power+=np.einsum('ij,ij->j',out,out,dtype=np.float64)
    count+=n
    raw=out.tobytes()
    digest.update(raw)
    proc.stdin.write(raw)
    if (k//rate+1)%30==0:
        print(f'{k//rate+1:.0f}/300 seconds rendered, {root.stat().st_size/1e6:.0f} MB',flush=True)
 proc.stdin.close()
 if proc.wait()!=0: raise RuntimeError('encoder failed')
except BaseException:
 proc.kill()
 raise
print('Peak by channel (dBFS)',20*np.log10(peaks),'RMS by channel',10*np.log10(power/count),'fold max difference',max_error,flush=True)
verify.write_text(json.dumps(dict(frames=count,channels=12,rate=rate,source_fold_error=max_error,peak=peaks.tolist(),rms_dbfs=(10*np.log10(power/count)).tolist(),sha256=digest.hexdigest(),size=root.stat().st_size)))
