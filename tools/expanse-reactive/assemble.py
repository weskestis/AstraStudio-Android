"""Join the rendered frames and copy the original 5.0 float and stereo audio."""
import hashlib,json,subprocess
from pathlib import Path
import sys
parts,master,out=map(Path,sys.argv[1:])
def probe(path):
    return json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(path)]))
def raw_hash(path,stream):
    process=subprocess.Popen(['ffmpeg','-v','error','-i',str(path),'-map',f'0:{stream}','-c','copy','-f','hash','-hash','sha256','-'],stdout=subprocess.PIPE)
    val=process.communicate()[0].decode().strip()
    if process.returncode:raise RuntimeError('Stream verification failed')
    return val
chunks=sorted(parts.glob('part-*.mp4'))
if len(chunks)!=16:raise ValueError('Incomplete render')
for i,p in enumerate(chunks):
    vs=probe(p)['streams'][0]
    if p.name!=f'part-{i:02}.mp4' or int(vs['nb_frames'])!=min(1440,22016-i*1440):raise ValueError(f'Frame count mismatch: {p}')
lst=parts/'concat.txt'
# Specify frame-accurate durations. The concat demuxer otherwise rounds each file to milliseconds.
lst.write_text(''.join(f"file '{p.name}'\nduration {min(1440,22016-i*1440)/60:.9f}\n" for i,p in enumerate(chunks)))
subprocess.run(['ffmpeg','-y','-v','error','-f','concat','-safe','1','-i',str(lst),'-i',str(master),'-map','0:v:0','-map','1:a:0','-map','1:a:1','-c','copy','-strict','experimental','-disposition:a:0','default','-disposition:a:1','0','-metadata','title=Neon Cathedral — Expanse | Reactive V2','-metadata:s:a:0','handler_name=Original 5.0 (192 kHz, 32-bit float)','-metadata:s:a:1','handler_name=Stereo','-video_track_timescale','60000','-movflags','+faststart',str(out)],check=True)
streams=probe(out)['streams']
v,a,st=streams
assert (v['width'],v['height'],v['r_frame_rate'],int(v['nb_frames']))==(3840,1644,'60/1',22016)
assert (a['codec_name'],a['sample_rate'],a['channels'],a['disposition']['default'])==('pcm_f32le','192000',5,1)
assert st['codec_name']=='aac' and st['channels']==2
assert raw_hash(out,'a:0')==raw_hash(master,'a:0')=='SHA256=34d5a5ecab5bda4b12b093b074d5a851b923637aef7988012f14a95d3fb945a7'
assert raw_hash(out,'a:1')==raw_hash(master,'a:1')
timestamps=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','packet=pts','-of','csv=p=0',str(out)]).decode().split()
assert sorted(map(int,timestamps))==list(range(0,22016*1000,1000))
assert out.stat().st_size<2**31
with out.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
print(f'All 22016 frames verified; both audio tracks matched. {out.stat().st_size} bytes, SHA-256 {sha}',flush=True)
Path('digest.txt').write_text(sha+'  '+out.name+'\n')
