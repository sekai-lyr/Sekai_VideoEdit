import json,subprocess,shutil,sys,wave
import numpy as np
from pathlib import Path
from audit_unique import audit
p=Path(sys.argv[1] if len(sys.argv)>1 else 'project.json').resolve();root=p.parent;c=json.loads(p.read_text('utf8'));unique=audit(c,root)
probe=json.loads(subprocess.check_output([shutil.which('ffprobe'),'-v','error','-show_streams','-show_format','-of','json',str(root/'film.mp4')]))
v=next(x for x in probe['streams'] if x['codec_type']=='video');a=next(x for x in probe['streams'] if x['codec_type']=='audio');assert (v['width'],v['height'])==(1920,1080);assert abs(float(probe['format']['duration'])-c['duration'])<.1
subprocess.run([shutil.which('ffmpeg'),'-v','error','-i',str(root/'film.mp4'),'-f','null','-'],check=True,capture_output=True)
with wave.open(str(root/'assets/music.wav'),'rb') as wav:samples=np.frombuffer(wav.readframes(wav.getnframes()),dtype=np.int16).astype(np.float32)/32768
rms=float(np.sqrt(np.mean(samples*samples)));assert rms>.001,'Silent audio source'
result=dict(passed=True,uniqueness=unique,full_decode=True,width=v['width'],height=v['height'],duration=float(probe['format']['duration']),audio=a['codec_name'],audio_rms=rms,heard_by_agent=False,working_size=c['working_size'],native_1080_detail=False)
(root/'verification.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),'utf8');(root/'uniqueness.json').write_text(json.dumps(unique,ensure_ascii=False,indent=2),'utf8');print(root.name,'verified')
