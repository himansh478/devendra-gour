"""
Generate simple cinematic SFX using ffmpeg (license-free, original).
"""
import os, subprocess
FFMPEG = os.environ.get("FFMPEG_BIN", "/tmp/venv/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-linux-x86_64-v9.0.2")
OUT = os.path.join(os.path.dirname(__file__), "..", "sfx")
os.makedirs(OUT, exist_ok=True)

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print("ERR", r.stderr[-400:])
    else:
        print("ok", cmd[-1])

# 1. Deep cinematic hit
run([FFMPEG, "-y", "-f", "lavfi", "-i",
     "sine=f=55:d=0.8,afade=t=in:st=0:d=0.01,afade=t=out:st=0.15:d=0.65,volume=0.6",
     "-f", "lavfi", "-i",
     "anoisesrc=d=0.8:c=brown:r=44100:a=0.15,afade=t=in:st=0:d=0.01,afade=t=out:st=0.05:d=0.75",
     "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first,lowpass=f=180,alimiter=limit=0.9", 
     os.path.join(OUT, "hit_deep.wav")])

# 2. Whoosh transition
run([FFMPEG, "-y", "-f", "lavfi", "-i",
     "anoisesrc=d=0.6:c=white:r=44100:a=0.25,afade=t=in:st=0:d=0.2,afade=t=out:st=0.25:d=0.35,highpass=f=800,lowpass=f=6000,volume=0.35",
     os.path.join(OUT, "whoosh.wav")])

# 3. Soft digital click / UI blip
run([FFMPEG, "-y", "-f", "lavfi", "-i",
     "sine=f=1200:d=0.08,afade=t=in:st=0:d=0.005,afade=t=out:st=0.02:d=0.06,volume=0.2",
     os.path.join(OUT, "ui_blip.wav")])

# 4. Low riser
run([FFMPEG, "-y", "-f", "lavfi", "-i",
     "anoisesrc=d=1.2:c=brown:r=44100:a=0.2,afade=t=in:st=0:d=1.0,afade=t=out:st=1.0:d=0.2,highpass=f=200,lowpass=f=1200,volume=0.25",
     os.path.join(OUT, "riser_low.wav")])

# 5. Ambient drone (dark)
run([FFMPEG, "-y", "-f", "lavfi", "-i",
     "sine=f=60:d=5,volume=0.08",
     "-f", "lavfi", "-i",
     "sine=f=90:d=5,volume=0.04",
     "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first,afade=t=in:st=0:d=1,afade=t=out:st=4:d=1,lowpass=f=300",
     os.path.join(OUT, "drone_dark.wav")])

print("done")
