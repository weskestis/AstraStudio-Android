"""Render one frame-accurate segment with the original 60 Hz clock."""
import argparse, os, subprocess
def main():
    p=argparse.ArgumentParser()
    p.add_argument('source');p.add_argument('controls');p.add_argument('binary');p.add_argument('start',type=int);p.add_argument('count',type=int);p.add_argument('out')
    p.add_argument('--width',type=int,default=3840);p.add_argument('--height',type=int,default=1644)
    args=p.parse_args()
    w,h=args.width,args.height
    seek=f'{args.start/60:.9f}'
    decode=['ffmpeg','-v','error','-nostdin','-ss',seek,'-threads','2','-i',args.source,'-map','0:v:0','-frames:v',str(args.count),'-an']
    if (w,h)!=(3840,1644):decode+=['-vf',f'scale={w}:{h}:flags=area']
    decode+=['-pix_fmt','yuv420p','-threads','1','-f','rawvideo','-']
    env=dict(os.environ,OMP_NUM_THREADS=os.environ.get('OMP_NUM_THREADS','3'),OMP_WAIT_POLICY='PASSIVE')
    a=subprocess.Popen(decode,stdout=subprocess.PIPE)
    b=subprocess.Popen([args.binary,str(w),str(h),str(args.start),str(args.count),args.controls],stdin=a.stdout,stdout=subprocess.PIPE,env=env)
    a.stdout.close()
    encode=['ffmpeg','-y','-v','error','-nostdin','-f','rawvideo','-pixel_format','yuv420p','-video_size',f'{w}x{h}','-framerate','60','-i','-','-an','-c:v','libx264','-threads','4','-preset','veryfast','-crf','17','-maxrate','14400k','-bufsize','8000k','-g','120','-keyint_min','30','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv','-video_track_timescale','60000',args.out]
    enc=subprocess.Popen(encode,stdin=b.stdout);b.stdout.close()
    codes=(enc.wait(),b.wait(),a.wait())
    if any(codes):raise RuntimeError(f'Render pipeline failed: {codes}')
if __name__=='__main__':main()
