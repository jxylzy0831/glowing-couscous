"""Generate a small original, seamless-loop demo without external assets.

Soft additive-synthesis keyboard over a quiet sustained accompaniment.
Python standard library only. Run from any directory to recreate the WAV.
"""
import array
import math
import random
import sys
import wave
from pathlib import Path

RATE = 22050
BEAT = 0.75
DURATION = 48
SAMPLES = RATE * DURATION
TAU = math.tau
track = array.array('f', [0.0]) * SAMPLES
random.seed(31)


def add_note(midi, start, duration, strength, soft=False):
    frequency = 440 * 2 ** ((midi - 69) / 12)
    offset = int(start * RATE)
    length = int(duration * RATE)
    phase = random.random() * TAU
    for i in range(length):
        t = i / RATE
        if soft:
            envelope = min(t / 0.65, 1.0) * min((duration - t) / 1.4, 1.0)
            tone = math.sin(TAU * frequency * t + phase) + 0.13 * math.sin(TAU * frequency * 2 * t + phase)
        else:
            envelope = (1 - math.exp(-t * 45)) * math.exp(-t * 1.35) * min((duration - t) / 0.2, 1.0)
            tone = math.sin(TAU * frequency * t) + 0.24 * math.sin(TAU * frequency * 2 * t) * math.exp(-t * 2.0) + 0.06 * math.sin(TAU * frequency * 3 * t) * math.exp(-t * 3.2)
        value = tone * envelope * strength
        # Wrap note tails across the loop boundary instead of cutting them.
        track[(offset + i) % SAMPLES] += value


chords = [(48, 55, 60, 64), (45, 52, 57, 60), (41, 48, 53, 57), (43, 50, 55, 59)]
melodies = [(72, 76, 79, 76), (72, 71, 69, 76), (69, 72, 77, 76), (74, 71, 67, 71), (72, 79, 76, 74), (72, 69, 67, 69), (65, 69, 72, 77), (74, 71, 67, 60)]
for bar in range(8):
    start = bar * 6
    chord = chords[bar % 4]
    for midi in chord:
        add_note(midi, start, 7.0, 0.016, soft=True)
    for beat, midi in enumerate((chord[0] + 12, chord[1] + 12, chord[2] + 12, chord[3] + 12, chord[2] + 12, chord[1] + 12)):
        add_note(midi, start + beat * 0.75, 3.6, 0.043)
    for note, midi in enumerate(melodies[bar]):
        add_note(midi, start + 0.35 + note * 1.4, 4.0, 0.069)

# Short, circular echoes create a gentle room without discontinuities.
dry = array.array('f', track)
for delay, strength in [(0.19, 0.14), (0.37, 0.09), (0.61, 0.045)]:
    shift = int(delay * RATE)
    for i, sample in enumerate(dry):
        track[(i + shift) % SAMPLES] += sample * strength

peak = max(abs(value) for value in track)
pcm = array.array('h', (round(value / max(peak, 0.001) * 21000) for value in track))
if sys.byteorder != 'little':
    pcm.byteswap()
output = Path(__file__).resolve().parent.parent / 'assets' / 'quiet-letter.wav'
output.parent.mkdir(parents=True, exist_ok=True)
with wave.open(str(output), 'wb') as stream:
    stream.setnchannels(1)
    stream.setsampwidth(2)
    stream.setframerate(RATE)
    stream.writeframes(pcm.tobytes())
print(f'Created original {DURATION}s demo: {output.name} ({output.stat().st_size:,} bytes)')
