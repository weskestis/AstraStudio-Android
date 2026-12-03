import json
import struct
import subprocess
import sys
from pathlib import Path
import numpy as np

def pcm_view(path, codec, bits):
    stream=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(path)]))['streams'][0]
    assert (stream['codec_name'],stream['sample_rate'],stream['channels'],stream['channel_layout'],stream['duration_ts'])==(codec,'192000',12,'7.1.4',57600000), stream
    with path.open('rb') as f:
        riff=f.read(12)
        assert riff[:4]==b'RIFF' and riff[8:]==b'WAVE'
        while chunk:=f.read(8):
            name,size=struct.unpack('<4sI',chunk)
            if name==b'data':
                assert size==57600000*12*(bits//8)
                return np.memmap(path,mode='r',dtype=np.uint8,offset=f.tell(),shape=(size,))
            f.seek(size+(size&1),1)
    raise ValueError('Missing data')

source=pcm_view(Path(sys.argv[1]),'pcm_f32le',32).view('<f4')
packed=pcm_view(Path(sys.argv[2]),'pcm_s24le',24).reshape(-1,3)
peak_error=0
for pos in range(0,len(source),1000000):
    b=packed[pos:pos+1000000].astype(np.int32)
    ints=(b[:,0]|b[:,1]<<8|b[:,2]<<16)
    signed=(ints^0x800000)-0x800000
    peak_error=max(peak_error,np.max(np.abs(signed*(2.**-23)-source[pos:pos+len(b)])))
assert peak_error<=2.5*(2.**-23),peak_error
print('Verified 12 channels, 57.6M frames at 192 kHz; maximum 24-bit conversion error:',peak_error)
