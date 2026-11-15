# PicoStepSeq

PicoStepSeq is an 8-step MIDI sequencer using a Raspberry Pi Pico, an I2C SSD1306 OLED display, a rotary encoder. and 8 "Step Switches".  It outputs via USB MIDI and Serial MIDI via TRS-A 3.5mm.

It is designed as a potential DIY kit for people with beginner-level soldering skills
Part count is minimal, with all parts are through-hole, except for the two MIDI jacks,
which are easily solderable by hand.

<a href="./docs/picostepseq_photo1.jpg"><img width=400 src="./docs/picostepseq_photo1.jpg"/></a>
<a href="./docs/picostepseq_render2.jpg"><img width=400 src="./docs/picostepseq_render2.jpg"/></a>

## Demo videos

https://user-images.githubusercontent.com/274093/185005269-afb4c3f7-0ca1-40c8-a17d-6e4756943d87.mov

https://user-images.githubusercontent.com/274093/196536711-abd25514-53b9-4710-8ff6-1fa3559f0028.mp4

Also featured in [MagPi Magazine #123](https://magpi.raspberrypi.com/articles/picostepseq-rp2040-music-maker), and [in print too](https://magpi.raspberrypi.com/issues/123)!


## How to use

In use, PicoStepSeq has two states: Play and Pause.
It is designed so you never have to stop playing to edit and save/load a sequence.
It has 8 sequence slots that can be edited and are persistently saved to flash.

While Playing, the actions are:

- **Pause** -- Tap encoder button
- **Transpose sequence up/down** -- Turn encoder knob
- **Change tempo BPM** -- Push + turn encoder knob
- **Mute / Unmute steps** -- Tap corresponding step key
- **Change step's pitch** -- Hold step key, turn encoder knob
- **Change step's gate** -- Hold step key, push + turn encoder knob
- **Pages (synth, MIDI, load, save)** -- hold step key 1 (SHIFT) + tap key 2-5, see below

When Paused, the actions are:
- **Play** -- Tap encoder button
- **Play notes** -- tap corresponding step key to play its pitch
- **Change step's pitch** -- Hold step key, turn encoder knob

Sequence Save & Load:
- On startup, `saved_sequences.json` is read from disk and loaded into the 8 sequence slots
- Upon transitioning from Play to Pause, all 8 sequences will be written to disk as `saved_sequences.json`

### Step Keys

The 8 "step keys" have an LED that indicate current mute/unmute status and which step is currently being played.
Tap on a step key to mute/unmute it. Hold a key and turn the encoder knob to change the pitch of that step.

### Rotary Encoder

Turning the encoder adjusts the transpose amount of the playing sequence.  Push + turning adjusts the tempo.

### Display

PicoStepSeq can be used without really looking at the display (which is good because the display is very small).
The display is hopefully clear. It's divided into the top section showing 8 notes with gate info and the bottom section showing which sequence, current BPM & transpose, and if the sequencer is in play/pause mode.

<a href="./docs/picostepseq_display1.jpg"><img width=700 src="./docs/picostepseq_display1.jpg"/></a>

### Built-in synth (Arduino firmware)

The Arduino firmware has a small, deliberately gritty mono synth that plays the sequence
through a PCM5102A I2S DAC board (the common purple "GY-PCM5102" / WCMCU module).
MIDI out keeps working at the same time.

Wiring (only GP26-28 are free on the Pico, and they're exactly what I2S needs):

| PCM5102 pin | Connect to |
|---|---|
| VCC | Pico VBUS (5V, pin 40) |
| GND | Pico GND |
| BCK | GP26 |
| LCK | GP27 (must be BCK+1) |
| DIN | GP28 |
| SCL | GND (the DAC makes its own clock) |
| FLT | GND (normal filter) |
| DMP | GND (de-emphasis off) |
| FMT | GND (I2S format) |
| XMT | 3.3V (un-mute; if left floating the board may be silent) |

Leave the module's own "3.3V" pin unconnected. On some modules FLT/DMP/FMT/XMT are instead set
by solder jumpers on the back (H1L-H4L); the wiring above works either way.
Audio comes out of the module's 3.5mm "LINE OUT" jack. It's line level, so use an amp or powered speakers.

Pages: step key 1 doubles as **SHIFT** once a second key is pressed while it's held.
Hold key 1 and tap:

| SHIFT + key | Page |
|---|---|
| 2 | **SYNTH**: wave (name + icon), grit, cutoff, resonance, attack, decay, env amount |
| 3 | **WAVE**: model + its two controls (FM 2-op / FM 3-op: ratio, index; FB FM: feedback, index; PD: shape, amount; supersaw: detune, mix; noise: colour, pitch) and the master **Vol**ume |
| 4 | **STEP**: wave per step (icons); tap a step key to select it, turn to change its wave (`- - -` = follow SYNTH wave) |
| 5 | **DELAY**: stereo ping-pong delay: time (tempo-synced), **mode** (fwd / rev / frz / frz<), feedback, mix, tone, grit. Press **SHIFT+5 again** for **SPACE**: reverb size + mix, drone level, drift rate / depth / pitch (a third press leaves) |
| 6 | **MIDI**: step size, MIDI channel/velocity, send MIDI clock, **Out** (MIDI / CLK 4 / CLK 24 / TRIG) |
| 7 | **LOAD/SAVE**: turn to pick a slot, tap to load, hold 1 sec to save |
| 8 | **TRACKER**: song mode, see below |
| same key again | leave the page |

On a page: **turn** the encoder to change the selected value, **tap** it to select the next item.
Push + turn still changes BPM, and step keys still mute and edit notes (except on the STEP page,
where they select steps). The sequencer keeps running in the background.

Waves: saw, square, pulse, saw+sub, FM 2-op, FM 3-op, FB FM, PD (phase distortion), sine, tri,
supersaw, noise (colour = dark to bright, pitch = white noise to pitched, gritty sample & hold).

**Delay mode** (DELAY page, `Mod`, shown inverted when not `fwd`):

| Mod | What it does |
|---|---|
| `fwd` | normal ping-pong delay |
| `rev` | **reverse** ping-pong: every echo plays backwards (swells in), still bouncing left/right |
| `frz` | **freeze**: the input closes and the current echoes loop forever without fading; play over them |
| `frz<` | freeze, with the frozen loop playing backwards |

Turn back to `fwd` (or `rev`) to release a freeze. The mode is a performance switch and isn't saved.

**Volume** (WAVE page, bottom row): master output level for synth + delay + reverb, saved with the patch.

**Reverb** (SPACE page, left column): stereo reverb after the delay. `Siz` = room size / tail length,
`Mix` = how much reverb.

**Drift** (SPACE page, right column): slow random movement so sounds evolve on their own. `Rte` = how fast
(from ~30 s down to a fraction of a second), `Dep` = how far the cutoff and the wave's timbre control
wander, `Pit` = gentle pitch wobble (0 = stays in tune).

**HOLD**: turn **Decay** fully up on the SYNTH page (the bar shows `HOLD`) and notes sustain until the
next note instead of being cut by the gate. Stopping the sequencer releases the held note.

**Drone note**: on the main screen, **hold a step key and tap the encoder** to latch that step's note as a
drone: a second voice that fades in and sustains while the sequence keeps playing over it. Do the
same on another step to move the drone there, or on the same step to fade it out. The play screen
shows `drn A2` and the drone's step LED breathes slowly. `Drn` on the SPACE page sets its level.
The drone isn't saved (off at power-up).

**Audio load**: with a Serial Monitor open (115200 baud) the firmware prints the audio CPU use and
buffer underruns once a second.
FM ratios always snap to in-tune values. The Env amount also makes the FM index / PD amount follow
the envelope (pluck). Audio out is stereo: dry synth in the centre, delay echoes bounce left/right.

**TRACKER (song mode)**: a looping song of up to 16 cells, played down each column. Each cell plays one
of the 8 saved patterns. The first empty cell (`..`) marks the end of the loop.

![TRACKER page](docs/picostepseq_tracker.png)

- Entering the page stops pattern playback (a short "sequencer stopped" note shows). A song that is
  already playing keeps playing.
- **Turn** the encoder to move the cursor (filled box), **tap** it to play / pause the song, **hold 1 sec**
  to clear the selected cell. The playing cell has an outline (it blinks when the cursor is on it).
- **Tap step key N** to put pattern N into the selected cell; the cursor moves on.
- **Hold a step key and turn** to change the selected cell:

  | Hold key | Setting | Values |
  |---|---|---|
  | 1 | repeat / divide | x1-x6, x8 (play N times), /2-/5 (play only every Nth time round the loop) |
  | 2 | transpose | -24 .. +24 semitones |
  | 3 | length | 1-8 steps |
  | 4 | direction | fwd, rev, png (ping-pong: alternates each time the cell plays), rnd |
  | 5 | delay mix | `--` = use the DELAY page setting, or 0-127 for this cell |

- The bottom bar shows the selected cell's settings, e.g. `x2 +05 L8 fwd D--`. A small dot in a cell
  means it has transpose / length / direction / delay set.
- Leaving the page while the song plays keeps it playing; leaving while paused ends song mode.
  Tapping the encoder on the main screen ends song mode and brings your pattern back.
- The song is saved to flash (`song.json`) when you pause it or leave the page.

**Clock/trig out**: with Out set to CLK 4 / CLK 24 / TRIG, the MIDI OUT jack sends 3.3V pulses on its
data line instead of MIDI. CLK pulses run only while playing; TRIG pulses on
each active step. For a DIN socket: DIN pin 5 = signal, pin 2 = ground, leave pin 4 unconnected.

Key 1 alone still works as a normal step key (mute, pitch edit). Each step's gate length ends the note
early with a quick release. The synth patch (incl. wave and delay settings) is global and saved to
flash (`synth_patch.json`) when you pause. Sequences (incl. per-step waves) saved while playing are
written to flash on the next pause.

### MIDI

PicoStepSeq outputs both USB MIDI and Serial MIDI.
(The Arduino synth firmware on this branch has **no USB MIDI**: MIDI is DIN/serial only, and USB is
used just for uploading and the Serial monitor.)

There is preliminary support for syncing to MIDI Clock.



## Building

The schematic and PCB design is in the `hardware` directory.

An [OSHPark project](https://oshpark.com/shared_projects/vPWjBrmO) of the PCBs is ready to go.

[Build guide to come!]


### Enclosure

A 3d-printable enclosure is [available on Printables](https://www.printables.com/model/260860-picostepseq-midi-step-sequencer-w-raspberry-pi-pic)

The current enclosure is designed for the case where sockets are used for both the Pico and the OLED display.
This is so either can be removed for other uses, so you don't have to sacrifice a Pico if you want to try this out.


### Installing Firmware (CircuitPython)

#### Arduino version:

Probalby the easiest way to get PicoStepSeq running is to install the precompiled Arduino UF2
version in the [Releases](https://github.com/todbot/picostepseq/releases) section.

The Arduino firmware lives in `arduino/picostepseq`.
To compile the Arduino firmware, see the top of the `picostepseq.ino` file.


#### CircuitPython version:

To install the CircuitPython version:

The firmware lives in the `circuitpython/picostepseq` directory.

1. Copy all files in the `circuitpython/picostepseq` directory to the CIRCUITPY disk.

   If using a Mac terminal, you can do:
   ```sh
   cd picostepseq/circuitpython/picostepseq
   cp -rX * /Volumes/CIRCUITPY
   ```

2. Install the CircuitPython libraries `adafruit_displayio_ssd1306` and `adafruit_display_text`

   You can use the `circup` tool in Terminal for this:

   ```sh
   circup install adafruit_displayio_ssd1306 adafruit_display_text
   ```

   If you do not have `circup`, then you will need to copy the following files/dirs from the
   [Adafruit_CircuitPython_Bundle 8.x](https://circuitpython.org/libraries):
   ```
   adafruit_bitmap_font/
   adafruit_display_text/
   adafruit_displayio_ssd1306.mpy
   ```

3. Reset the board and the sequencer should come up!

   (The reset is important so that `boot.py` is run, which allows you to save sequences)


### Installing the Firmware (Arduino)

The Arduino version is a bit more tricky to get going. See the top of the `picostepseq.ino` file for details.



## Bill of Materials

Here is a [Digikey cart with most parts](https://www.digikey.com/short/8qh7p87z).

Links also included below for major parts

For basic USB MIDI functionality:

- 1 - "picostepseq" PCB ([OSHpark](https://oshpark.com/shared_projects/vPWjBrmO), also see "hardware" directory for gerbers)
- 1 - Raspberry Pi Pico ([Adafruit](https://www.adafruit.com/product/4864), [Digikey](https://www.digikey.com/en/products/detail/raspberry-pi/SC0915/13624793))
- 1 - 0.96" I2C OLED SSD1306 128x64 display ([Amazon](https://amzn.to/3K1ZAoo))
  - w/ pins in order GND, VCC, SCL, SDA; some have GND & VCC swapped
- 1 - EC11 style rotary encoder w/ switch ([Digikey](https://www.digikey.com/en/products/detail/bourns-inc/PEC11R-4215F-S0024/4499665), [Adafruit](https://www.adafruit.com/product/377)]
- 8 - "step switch" w/ built-in LED ([Adafruit](https://www.adafruit.com/product/5519)]
- 8 - resistor 1k (R1-R8, 500 ohm also works) ([Digikey](https://www.digikey.com/en/products/detail/stackpole-electronics-inc/CF18JT1K00/1741612), [Adafruit](https://www.adafruit.com/product/4294)]
- 1 - encoder knob ("Davies 1900" style works well, [Adafruit](https://www.adafruit.com/product/5541))

For both USB + Serial MIDI, add:

- 2 - 3.5mm TRS jack, SJ-3523-SMT-TR (J1,J2)
([Digikey](https://www.digikey.com/en/products/detail/cui-devices/SJ-3523-SMT-TR/281297))
- 1 - 6N138 optoisolator (U2) ([Digikey](https://www.digikey.com/en/products/detail/liteon/6N138/1969179))
- 1 - 100n capacitor (C1) ([Digikey](https://www.digikey.com/en/products/detail/vishay-beyschlag-draloric-bc-components/K104K15X7RF5TL2/286538), [Adafruit](https://www.adafruit.com/product/753))
- 1 - resistor 10 ohm (R1)
- 1 - resistor 30 ohm (R2) (47 ohm also works)
- 1 - resistor 220 ohm (R3)
- 1 - resistor 4.7k ohm (R4)

And if you've not used ["TRS MIDI"](https://minimidi.world/#types) and have normal 5-pin DIN MIDI jacks
on your gear, you'll need a few:
- Type A" MIDI adapter ([PerfectCircuit](https://www.perfectcircuit.com/make-noise-0-coast-midi-cable.html) or [Amazon](https://amzn.to/3Tb6DiU))


You can attach the Pico & the OLED display how you like, but if using the 3d-printable "picostepseq_headers" case, you will also need:

- 2 - 20-pin header socket ([Digikey](https://www.digikey.com/en/products/detail/sullins-connector-solutions/PPPC201LFBN-RC/810192), [Adafruit](https://www.adafruit.com/product/5583))
- 2 - 20-pin header pins ([Digikey](https://www.digikey.com/en/products/detail/adam-tech/PH1-20-UA/9830398), [Adafruit ](https://www.adafruit.com/product/392))
- 1 - 4-pin female (same as above, break off 4-pin chunk)


## Firmware Design (CircuitPython)

Timing in CircuitPython is all over the place and there's no periodic timer support (like `Timer` in MicroPython).
So, in order to minimize timing jitter due to I2C `displayio` transactions, the UI & display update code
is designed so only the minimal amount of information is changed on the display in one iteration of the main
UI loop. This is most noticable when loading a new sequence: the entire sequence is revealed only after a full
loop.

The sequencer "beat scheduler" also tries to account for the variation in CircuitPython timing by
measuring an "error" on the delta_t between beats and applies that to the next beat

[More to come!]


Thanks to [Winterbloom](https://github.com/wntrblm) and [@theacodes](https://github.com/theacodes) for the awesome
[SmolMIDI library](https://github.com/wntrblm/Winterbloom_SmolMIDI) for efficient MIDI parsing.
(and for [really cool Eurorack synthesizer devices](https://winterbloom.com/shop))

**Note:** If you have an [Adafruit MacroPad RP2040](https://www.adafruit.com/product/5128),
you can experiment with the sequencer without building any hardware! The code will auto-detect
if it's running on a MacroPad. Rotate the MacroPad so the display is on the left,
then the sequencer keys are arranged as two rows of four.

Here's a demo video of an early dev version of the sequencer running on the MacroPad:

https://user-images.githubusercontent.com/274093/196534059-c9460560-1983-42a2-818f-853e90acd9bf.mp4



## PCB layout

This is the original version that has a typo on the MIDI jacks.

<img width=700 src="./docs/picostepseq_pcbtop.png"/>

<img width=700 src="./docs/picostepseq_pcbbot.png"/>
