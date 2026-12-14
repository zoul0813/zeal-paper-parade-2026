from pathlib import Path
import sys
from score import compose, timeline, SECTIONS

song = Path(sys.argv[1]).read_bytes()
if song != compose():
    raise SystemExit("Regenerate assets/parade.zmt with python3 tools/score.py")
checksum = 0
for value in song:
    checksum = (checksum * 31 + value) & 65535
starts = {}
for frame, (sounding, _, _) in enumerate(timeline(song)):
    if sounding is not None:
        starts[sounding] = frame
scene_cues = []
order = 0
for name, _, _, arrangement in SECTIONS:
    if name not in ('countdown', 'coda'):
        scene_cues.append(starts[order])
    order += len(arrangement)
scene_cues.append(frame+1)
durations = [b-a for a,b in zip(scene_cues,scene_cues[1:])]
Path(sys.argv[2]).write_text(
    f'#define SONG_SIZE {len(song)}\n#define SONG_CHECK {checksum}u\n'
    f'#define SONG_PATTERNS {song[17]}\n#define SONG_ORDERS {order}\n'
    f'#define SCENE_FRAMES {{{",".join(map(str,durations))}}}\n')
