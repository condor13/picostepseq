# Rev B spec (draft for review)

Status: **draft**, to review before and during the schematic. Items marked **[open]** still need a decision.

- **Rev A** = the current device (this repo's Arduino firmware on the original picostepseq board + PCM5102 module). Done.
- **Rev B** = the next device: new PCB, Pico 2, 16 steps, more voices, FM + granular. No drone, no DIN MIDI.

Identity (working sentence): *an ambient FM groovebox whose melodies dissolve into granular clouds, made to sit next to a small modular.*

---

## 1. Hardware

### Brain
- **Raspberry Pi Pico 2** (RP2350A: 2x Cortex-M33 with FPU, 520 KB RAM), soldered or socketed as a module.
- Core 0: audio + sequencer. Core 1: UI (display, keys, LEDs, pots).

### Display
- **2.42" OLED, SSD1309, 128x64, I2C** (same resolution as Rev A, so the page UI carries over, about twice the size).
- Check when buying: SSD1309, I2C mode (some ship in SPI mode, switched with resistors), 3.3V logic.

### Keys and LEDs
- **16 MX switches** (steps) with **16 bi-colour red/green LEDs** (3-pin, common cathode or anode).
  - Colours: off / green / red / amber (both).
  - Separate resistors for red and green, tuned so amber looks amber (start ~1 kOhm red, ~470 Ohm green).
- **Dedicated menu buttons** (decided): each page has its own button; **SHIFT + button** opens that button's
  second page. The 16 step keys are only for steps. First proposal (**[open]** final list):

  | Button | Press | SHIFT + press |
  |---|---|---|
  | SYNTH | voice: wave, filter, envelope | WAVE: model controls |
  | FX | DELAY | REVERB / drift |
  | GRAIN | granular cloud | grain extras (freeze, reverse...) |
  | STEP | per-step settings | step length / scale |
  | SONG | TRACKER | LOAD / SAVE |
  | SETUP | clock, sync, LEDs | volume, misc |
  | SHIFT | modifier | |
  | PLAY | play / stop | |

  Possible extras: TRACK (select voice/track), COPY, CLEAR.
- **Inputs (decided): 4 x 74HC165** = 32 inputs: 16 step keys + up to 16 menu/function buttons.
  Unused inputs tied to 3.3V (never floating).
- **Outputs (decided): 4 x 74HC595** = 32 outputs, all used by the 16 bi-colour step LEDs.
  Menu buttons have no LEDs in this plan (a 5th 595 on the same chain would add 8 if wanted later).
- Shared clock / latch lines: 100 nF next to every chip; optional 33-100 Ohm series resistors on clock and
  latch near the Pico. Scanning all 4 chips takes well under 0.1 ms on core 1, so it can't affect audio.
- 165 and 595 chains share the clock line. `OE` of the 595s goes to a PWM pin for global LED brightness.
- Encoder with push switch (menus, values), as in Rev A.

### Pots
- **2 x 74HC4051** (decided): 8 pots per analog pin = up to 16 pots (GP26, GP27).
- 100 nF from each mux output (ADC pin) to ground; firmware does smoothing + hysteresis + pickup (soft takeover after loading a patch).
- **[open]** Number of pots and what each controls (fixed, e.g. cutoff / grain density, or following the open page).

### Audio out
- **PCM5102A chip on the PCB** (TSSOP-20, JLCPCB assembly), configured by the PCB itself: FLT = L, DEMP = L, XSMT = H, FMT = L, SCK to GND.
- Separate low-noise **3.3V LDO for the DAC's analog supply** (cleaner audio than sharing the Pico's 3.3V).
- **Stereo line out, 3.5 mm jack.**
- **[open]** Headphone output: the PCM5102A can't drive 32 Ohm headphones well; add a small headphone amp chip, or label the jack "line out" only.
- 32-bit I2S frames (64x fs bit clock), as in Rev A.

### Modular I/O (no DIN MIDI)
- 3.5 mm jacks: **clock in**, **reset in**, **clock out**. **[open]** a second output (trig) on the spare pin.
- **Inputs:** based on Mutable Grids' transistor input stage, pulled up to **3.3V** (not 5V). Inverting, so the firmware reads it inverted. Protects against +-12V Eurorack signals.
- **Outputs:** **5V** pulses via an NPN stage or a 5V buffer (e.g. 74HCT1G125 powered from 5V) with ~1 kOhm series resistor, short-circuit safe.
- Grids hardware is CC-BY-SA: credit it if the circuit is reused, don't use the Mutable name.
- **Exposed pads:** UART TX / RX / 3V3 / GND (for debugging or a DIY MIDI add-on).

### Power
- USB-C 5V into the Pico 2 (VSYS through a Schottky diode if any other 5V source is added).
- The Pico 2's 3.3V for logic (OLED, 165/595, 4051); separate LDO for the DAC's analog supply (see above).
- **[open]** Clock out level: 5V needs the 5V rail on the output buffer.

---

## 2. Pin map (Pico 2, all 26 free GPIOs used)

| GPIO | Function | Notes |
|---|---|---|
| GP0 | clock in | from input transistor stage (inverted) |
| GP1 | reset in | from input transistor stage (inverted) |
| GP2 | clock out | to 5V output buffer |
| GP3 | trig out / spare | **[open]** 2nd output |
| GP4 | OLED SDA | I2C0 |
| GP5 | OLED SCL | I2C0 |
| GP6 | mux S0 | shared by both 4051s |
| GP7 | mux S1 | |
| GP8 | mux S2 | |
| GP9 | 165 data in (QH) | last 165 in the chain |
| GP10 | I2S BCK | PIO; LRCK must be BCK + 1 |
| GP11 | I2S LRCK | |
| GP12 | I2S DATA | to PCM5102A DIN |
| GP13 | 595 data out (SER) | first 595 in the chain |
| GP14 | shift clock | shared: 595 SRCLK and 165 CLK |
| GP15 | 595 latch (RCLK) | |
| GP16 | UART TX | exposed pad |
| GP17 | UART RX | exposed pad |
| GP18 | 165 load (SH/LD) | |
| GP19 | encoder A | |
| GP20 | encoder B | |
| GP21 | encoder switch | |
| GP22 | 595 OE (PWM) | global LED brightness |
| GP26 | ADC: mux 1 out | pots 1-8 |
| GP27 | ADC: mux 2 out | pots 9-16 (if fitted) |
| GP28 | ADC spare | e.g. a direct pot or expansion |

GP23-25 and GP29 are used inside the Pico 2 module (power control, VBUS sense, LED, VSYS sense).

---

## 3. Firmware (starting from Rev A)

### Keep
- FM / synth models (saw, square, pulse, saw+sub, FM 2-op, FM 3-op, FB FM, PD, sine, tri, supersaw, noise), filter, grit.
- Delay with modes (fwd / rev / frz / frz<), reverb, drift, HOLD, volume.
- Page UI style (title bar, icons, bars), tracker idea, per-step waves, clock out modes (CLK 4 / CLK 24 / TRIG).
- Audio render in RAM, CPU meter.

### Remove
- Drone voice.
- DIN / serial MIDI and the MIDI page items that only apply to MIDI.

### Add
- **16 steps.**
- **More voices: about 6-8 FM/synth voices** (estimate for one core on the Pico 2; to be confirmed with the CPU meter).
  - **[open]** Tracks or polyphony: e.g. 4 tracks x 1-2 voices, one polyphonic pad track, or a mix.
- **Granular cloud built from its own output:** the mix is recorded into a RAM buffer (several seconds), and grains are played back from it (scattered, stretched, pitched, reversed), with freeze. No audio input.
  - **[open]** Controls, e.g. position / size / density / pitch / spray / mix.
- **Clock in + reset in:** external clock overrides the internal tempo, falls back to internal when pulses stop; resolution setting (1 / 2 / 4 / 24 ppqn).
- Drivers: 165/595 keys and bi-colour LEDs, 4051 pots (smoothing, hysteresis, pickup), SSD1309.
- **[open]** Maybe from the "something new" list: evolving / generative patterns (growth, mutation), Euclidean rhythms per track, scale lock.

### RAM budget (Pico 2, 520 KB)
| Block | Approx. |
|---|---|
| Delay (2 x 1.5 s at 22.05 kHz, 16-bit) | 132 KB |
| Reverb | 20 KB |
| Granular buffer (e.g. 4 s stereo at 22.05 kHz, 16-bit) | ~176 KB |
| Voices, patterns, songs, UI | < 20 KB |
| **Total** | **~350 KB**, leaves room for the framework and stacks |

**[open]** Sample rate: 22.05 kHz (Rev A, lo-fi) or 32 kHz (cleaner; costs about 45% more CPU and buffer memory).

---

## 4. Licence

The Rev A firmware is based on picostepseq (GPL-3). Rev B firmware that builds on it must stay GPL-3: devices can be sold, but the source has to be published. Give credit to picostepseq (todbot) and use an own product name.

---

## 5. Open questions (summary)

1. Final list of menu buttons (up to 16 with the 4 x 165).
2. How many pots, fixed or page-dependent, and which parameters?
3. Headphone amp, or line out only?
4. Second modular output (trig) on GP3?
5. Voices as tracks, polyphony, or a mix?
6. Granular controls.
7. Sample rate: 22.05 or 32 kHz.
8. Which generative / "something new" features go in.
