"""Compose the Paper Parade overture in the Zeal Music Tracker format."""
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[1]
SQUARE, TRIANGLE, SAW, NOISE = range(4)

# Each bar gives the chord on each half and the lead's note lengths in
# sixteenths. A period is a measured rest. Paired bars fill one ZMT pattern.
# Opus contributed Shamash Bulgar, the Las Posadas call and response, and
# Lantern Tune, and proposed Deck the Halls with an answering bell.
BARS = {
    'intro': [
        ('G G', 'D5:3 B4 G4:2 B4:2 D5:3 G5 D5:2 B4:2'),
        ('C D', 'E5:2 G5:2 E5:2 C5:2 A4:3 B4 D5:4'),
        ('G Em', 'D5:3 C5 B4:2 A4:2 G4:2 B4:2 E5:4'),
        ('C D', 'E5:2 G5:2 A5:3 G5 F#5:2 D5:2 A4:2 D5:2')],
    'candles': [
        ('D D', 'A4:2 G4 F#4 G4:4 A4:2 A#4:2 A4:4'),
        ('Cm D', 'G4:2 F#4:2 D#4:2 F#4:2 D4:7 C4'),
        ('Gm Gm', 'D5:3 C5 A#4:2 A4:2 A#4:2 C5:2 A4:4'),
        ('D D', 'G4:2 F#4:2 D#4:3 D4 D#4:2 F#4:2 D4:4'),
        ('Cm Gm', 'D#5:3 D5 C5:2 G4:2 A#4:3 A4 G4:2 D5:2'),
        ('D D', 'A4 A#4 A4:2 G4:2 F#4:2 D#4:3 F#4 D4:4')],
    'snow': [
        ('G G', 'D5:3 C5 B4:2 A4:2 G4:2 A4:2 B4:2 G4:2'),
        ('D G', 'A4 B4 C5 A4 B4:3 A4 G4:2 F#4:2 G4:4'),
        ('G D', 'A4:3 B4 C5:2 A4:2 B4:3 C5 D5:2 A4:2'),
        ('G D', 'B4 C5 D5 E5 F#5:2 G5:2 F#5:2 E5:2 D5:4')],
    'plaza': [
        ('A A', 'E4:3 A4:3 B4:2 C#5:3 B4:3 A4:2'),
        ('E A', 'B4:3 G#4:3 E4:2 A4:6 .:2'),
        ('A D', 'C#5:3 E5:3 D5:2 C#5:3 B4:3 A4:2'),
        ('E A', 'D5:3 C#5:3 B4:2 A4:8'),
        ('D A', 'F#5:3 E5:3 D5:2 C#5:2 A4:2 E5:4'),
        ('E A', 'B4:3 G#4:3 E4:2 A4:3 C#5:2 B4 A4:2')],
    'lantern': [
        ('D D', 'A4:2 B4:2 D5:4 B4:2 A4:2 F#4:4'),
        ('A A', 'E4:2 F#4:2 A4:2 B4:2 A4:8'),
        ('D D', 'D5:2 E5:2 F#5:4 E5:2 D5:2 B4:4'),
        ('A D', 'A4:2 B4:2 A4:2 F#4:2 E4:2 F#4:2 D4:4')],
    'finale': [
        ('G G', 'D5:3 B4 G4:2 B4:2 D5:2 E5:2 G5:4'),
        ('C D', 'G5:2 E5:2 C5:2 E5:2 A5:3 G5 F#5:2 D5:2'),
        ('G Em', 'B4:3 D5 G5:2 F#5:2 E5:3 G5 B5:2 G5:2'),
        ('D G', 'A5:2 F#5:2 D5:2 A4:2 B4:2 D5:2 G5:4')],
    'coda': [
        ('C D', 'E5:3 G5 C6:2 G5:2 A5:3 F#5 D5:4'),
        ('G G', 'B4:2 D5:2 G5:12')]
}
CHORDS = {
    'G': ('G2','B3','D4','G4'), 'Em': ('E2','B3','E4','G4'),
    'C': ('C3','C4','E4','G4'), 'D': ('D3','A3','D4','F#4'),
    'Cm': ('C3','G3','C4','D#4'), 'Gm': ('G2','A#3','D4','G4'),
    'A': ('A2','A3','C#4','E4'), 'E': ('E2','G#3','B3','E4'),
}
PITCH = {'C':0,'C#':1,'D':2,'D#':3,'E':4,'F':5,'F#':6,
         'G':7,'G#':8,'A':9,'A#':10,'B':11}


def note(name):
    return 12 * int(name[-1]) + PITCH[name[:-1]]


def attack(rows, row, pitch, wave, level):
    rows[row] = (pitch, wave, 0xf0 + 2 * level)


def pluck(rows, row, pitch, length, wave, level):
    attack(rows, row, pitch, wave, level)
    if row + length < 32:
        rows[row + length] = (108,)


def pattern(pair, style):
    lead, harmony, bass, kit = {}, {}, {}, {}
    for bar, index in enumerate(pair):
        chords, phrase = BARS[style][index]
        offset = 16 * bar
        step = 0
        for token in phrase.split():
            name, _, duration = token.partition(':')
            length = int(duration or 1)
            if name == '.':
                lead[offset + step] = (108,)
            else:
                pitch = note(name)
                wave = SAW if style == 'candles' else SQUARE
                level = 2 if style == 'candles' else 3
                pluck(lead, offset+step, pitch, length - int(length >= 3), wave, level)
                if style == 'lantern':
                    # A short higher-register answer follows each held note.
                    if length >= 4:
                        pluck(harmony, offset+step+2, pitch+12, 1, TRIANGLE, 2)
                elif style == 'plaza' and index in (2, 3):
                    third = 4 if name == 'C#5' else 3
                    pluck(harmony, offset+step, pitch-third, length-1, TRIANGLE, 3)
            step += length
        assert step == 16, (style, phrase)
        for half, chord in enumerate(chords.split()):
            root, low, mid, high = map(note, CHORDS[chord])
            row = offset + half*8
            if style == 'candles':
                for t, key in ((0,root),(3,root+7),(6,root+12)):
                    pluck(bass,row+t,key,2,TRIANGLE,3)
                for t, key in ((2,low),(5,mid)):
                    pluck(harmony,row+t,key,1,SQUARE,1)
                pluck(kit,row+4,38,1,NOISE,1)
            elif style == 'plaza':
                pluck(bass,row,root,3,TRIANGLE,3)
                pluck(bass,row+6,root+7,2,TRIANGLE,2)
                if index not in (2, 3):
                    for t, key in ((1,low),(3,mid),(4,high),(6,mid)):
                        pluck(harmony,row+t,key,1,TRIANGLE,3)
                for t in (0,3,6):
                    pluck(kit,row+t,55,1,NOISE,1)
            elif style == 'lantern':
                pluck(bass,row,root+(7 if half else 0),5,TRIANGLE,2)
                if half:
                    pluck(kit,row+4,60,1,SQUARE,1)
                elif bar == 0:
                    pluck(kit,row,26,5,TRIANGLE,2)
            elif style == 'coda' and bar:
                if half == 0:
                    pluck(bass,row,root,14,TRIANGLE,3)
                    for t, key in ((0,low),(2,mid),(4,high),(6,high+12)):
                        pluck(harmony,row+t,key,2,TRIANGLE,2)
            else:
                pluck(bass,row,root,3,TRIANGLE,3)
                pluck(bass,row+4,root+7,2,TRIANGLE,2)
                # On the carol repeat, bells answer above the sung register.
                for t, key in ((2,mid),(6,high)):
                    pluck(harmony,row+t,key+(24 if style == 'snow' and index >= 2 else 12),
                          2,TRIANGLE,2)
                pluck(kit,row+4,50,1,NOISE,1)
                if style != 'snow':
                    pluck(kit,row,24,1,TRIANGLE,3)
    # Any voice sustaining across the edge is silenced on the next row zero
    # unless that voice already has a new attack there.
    for voice in (lead, harmony, bass, kit):
        voice.setdefault(0, (108,))
    return lead, harmony, bass, kit


def encode(voices):
    data = bytearray([sum(1 << i for i, rows in enumerate(voices) if rows)])
    for rows in voices:
        if rows:
            data += struct.pack('<I', sum(1 << r for r in rows))
            # Timbre and volume persist between notes in ZMT. Specify both on
            # the first attack so the pattern can follow any other pattern.
            wave = volume = None
            for _, cell in sorted(rows.items()):
                mask = 1
                fields = [cell[0]]
                if len(cell) == 3:
                    if wave != cell[1]:
                        wave = cell[1]
                        mask |= 2
                        fields.append(wave)
                    if volume != cell[2]:
                        volume = cell[2]
                        mask |= 4
                        fields.append(volume)
                data.extend([mask, *fields])
    return data


# Pattern order and frames per quarter. The cadence broadens for the final chord.
SECTIONS = [
    ('intro', 24, [(0, 1), (2, 3)], [0,1,0,1]),
    ('candles', 28, [(0, 1), (2, 3), (4, 5)], [0,1,0,2]),
    ('snow', 24, [(0, 1), (2, 3)], [0,0,1,1,0]),
    ('plaza', 20, [(0, 1), (2, 3), (4, 5)], [0,1,2,0,1,2]),
    ('lantern', 28, [(0, 1), (2, 3)], [0,0,1]),
    ('countdown', 28, [], [0]),
    ('finale', 20, [(0, 1), (2, 3)], [0,1,0,1]),
    ('coda', 28, [(0, 1)], [0]),
]


def countdown():
    # Let the last lantern melody wind down between the three clock strokes.
    lead, harmony, bass, kit = {}, {}, {}, {}
    for row, key, length in [(0,'D5',3),(4,'F#5',2),(7,'A5',3),(12,'E5',2),
                             (15,'D5',3),(20,'A4',2),(23,'F#4',3)]:
        pluck(lead,row,note(key),length,SQUARE,2)
    for row in (3,12,21):
        pluck(kit,row,74,1,SQUARE,1)
    pluck(bass,0,note('D3'),6,TRIANGLE,2)
    harmony[0] = (108,)
    kit[0] = (108,)
    return lead, harmony, bass, kit


def compose():
    patterns, order = [], []
    previous = None
    for style, tempo, pairs, arrangement in SECTIONS:
        base = len(patterns)
        if style == 'countdown':
            patterns.append(encode(countdown()))
        else:
            patterns.extend(encode(pattern(pair,style)) for pair in pairs)
        for i in arrangement:
            fx = 0x20 + tempo//4 - 1 if tempo != previous else 255
            order.append(bytes([base+i,fx]))
            previous = tempo
    assert len(patterns) <= 16 and len(order) <= 64
    return (b'ZMT\0Paper Parade' + bytes([SECTIONS[0][1],len(patterns)]) +
            struct.pack('<Q', (1 << len(order)) - 1) +
            b''.join(order) + b''.join(patterns))


def timeline(song):
    """Model SDK ticks, including its tempo handoff as row 31 is played."""
    count = int.from_bytes(song[18:26], 'little').bit_count()
    fx = song[27:26+count*2:2]
    order = row = tick = 0
    tempo = song[16]
    for frame in range(65536):
        if tick >= tempo:
            tick = 0
        new_row = tick % (tempo//4) == 0
        if new_row and row == 0 and frame and order == 0:
            return
        sounding = order if new_row and row == 0 else None
        if new_row:
            row = (row+1) % 32
            if row == 0:
                order = (order+1) % count
                if fx[order] != 255:
                    tempo = (fx[order]-0x20+1)*4
        yield sounding, order, row
        tick += 1
    raise ValueError('Arrangement did not finish')


if __name__ == '__main__':
    (ROOT / 'assets/parade.zmt').write_bytes(compose())
