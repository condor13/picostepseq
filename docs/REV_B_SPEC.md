# V2 hardware spec (Rev B, draft for review)

Status: **draft**, to review before and during the schematic. Items marked **[open]** still need a decision.

- **Rev A** = the current device (this repo's Arduino firmware on the original picostepseq board + PCM5102 module). Done.
- **Rev B / V2** = the next device, meant for commercial use: new PCBs, Pico 2, 16 steps, more voices,
  FM + granular, stereo fuzz/drive, headphone + line outs, clock in/out. No drone, no MIDI.

Identity (working sentence): *an ambient FM groovebox whose melodies dissolve into granular clouds, made to sit next to a small modular.*

---

## 1. Hardware

### Build approach (decided): made and assembled at home
- **PCBs made at home**: paint + laser method (paint the copper, laser-ablate the paint, etch).
- **SMD on one side**, so few holes to align. Single-sided where possible; crossings with 0 Ohm (1206)
  bridges or wire links.
- Comfortable sizes for this process: **SOIC** chips (1.27 mm pitch), **0805 / 1206** passives,
  **traces and gaps >= 0.4 mm** (0.3 mm once the process is dialled in). **No TSSOP / QFN.**
- **Copper pour as ground** everywhere unused: less etching, sturdier boards, lower audio noise.
- Through-hole parts that remain (MX switches, jacks, pots) are **drilled**; the laser can etch centre marks.
- **Modules on headers**: Pico 2 (castellated, can also be soldered flat), PCM5102 module, display.
- **Two boards**, joined by a pin header / ribbon cable:
  1. **Control board**: 16 MX switches + bi-colour LEDs, START/STOP, SHIFT, encoder, 165 / 595 chains.
  2. **Main board**: Pico 2, PCM5102 module, fuzz/drive, headphone amp, line outs, clock jacks, power.
     Keeps the audio away from the switching of the LEDs and buttons.

### Brain
- **Raspberry Pi Pico 2** (RP2350A: 2x Cortex-M33 with FPU, 520 KB RAM), soldered or socketed as a module.
- Core 0: audio + sequencer. Core 1: UI (display, keys, LEDs, pots).

### Display
- **[open]** Bigger 128x64 OLED (same resolution as Rev A, so the page UI carries over):
  - **2.42" SSD1309 module**: I2C or SPI, check 3.3V logic and the interface jumpers; or
  - **Bolymin BL12864G2** (SPD0301 controller, 60 x 30 mm viewing area, 3.3V): ships as 6800 parallel,
    SPI or I2C variant; must be set to SPI or I2C (parallel needs ~13 pins). Pin 19 (DISF/VCC) high to
    turn the panel on. Up to 220 mA (all pixels on), typically much less; controller command set to be
    confirmed (try SSD1306/SSD1309 driver first, then SH1106 / U8g2).
- SPI is faster than I2C (full screen ~1 ms) but needs SCK, MOSI, DC, CS (+ RST): see pin map note.

### Keys and LEDs
- **16 MX switches** (steps) with **16 bi-colour red/green LEDs** (3-pin, common cathode or anode).
  - Colours: off / green / red / amber (both).
  - Separate resistors for red and green, tuned so amber looks amber (start ~1 kOhm red, ~470 Ohm green).
- **START/STOP** and **SHIFT** buttons (decided), in addition to the 16 step keys.
- **[open]** Dedicated menu buttons as well (earlier idea: each page has its own button, **SHIFT + button**
  opens that button's second page). First proposal:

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
- **Inputs: 74HC165 (SOIC-16)**: 16 step keys + START/STOP + SHIFT = 18 inputs -> **3 chips** (24 inputs,
  6 spare). A **4th chip** (footprint can be left on the board) if menu buttons are added.
  Unused inputs tied to 3.3V (never floating).
- **Outputs (decided): 4 x 74HC595 (SOIC-16)** = 32 outputs, all used by the 16 bi-colour step LEDs.
  Menu buttons have no LEDs in this plan (a 5th 595 on the same chain would add 8 if wanted later).
- Shared clock / latch lines: 100 nF next to every chip; optional 33-100 Ohm series resistors on clock and
  latch near the Pico. Scanning all 4 chips takes well under 0.1 ms on core 1, so it can't affect audio.
- 165 and 595 chains share the clock line. `OE` of the 595s goes to a PWM pin for global LED brightness.
- Encoder with push switch (menus, values), as in Rev A.

### Pots / encoders
- **[open]** Pots via **2 x 74HC4051** (8 pots per analog pin = up to 16 pots, GP26 / GP27), or endless
  encoders in the 165 chain (2 more 165s instead of the 4051s), or a mix.
- 100 nF from each mux output (ADC pin) to ground; firmware does smoothing + hysteresis + pickup (soft takeover after loading a patch).
- **[open]** Number of pots and what each controls (fixed, e.g. cutoff / grain density, or following the open page).

### Audio path (decided)
**PCM5102 module -> stereo fuzz/drive (with bypass) -> headphone amp + line outs**

- **DAC: PCM5102 module on headers** (the bare PCM5102A is TSSOP-20, too fine for home-made boards).
  Module jumpers: FLT = L, DEMP = L, XSMT = H, FMT = L; SCK to GND. 32-bit I2S frames.
- Separate low-noise **3.3V LDO** for the DAC module's supply (cleaner than the Pico's 3.3V).
- **Fuzz / drive, stereo, analog:** one dual op-amp (SOIC-8) per stage, diode clipping, **Drive** and
  **Tone** pots (**dual-gang**, so both channels move together), **bypass switch**. It processes the whole
  mix (after the digital delay / reverb), a "master character" stage.
- **Headphone out (stereo 3.5 mm):** **NJM4556AM** (SOIC-8, op-amp made to drive headphones), on the
  filtered **9V** with a 4.5V bias, capacitor-coupled in and out (enough headroom for the PCM5102's full
  output). **[open]** analog volume pot for the headphones.
- **Line outs: L and R on separate mono 3.5 mm jacks**, buffered, ~1 kOhm series resistor each
  (short-circuit safe; fine for mixers and modular).
- Avoid PAM8403 (speaker amp, bridged outputs) and LM386 (noisy) for headphones.
- Later idea (v3): Pico-controlled stereo analog OTA filter (e.g. LM13700).

### Modular I/O (decided, no MIDI)
- 3.5 mm jacks: **clock in**, **reset in**, **clock out**. **[open]** a second output (trig) on the spare pin.
- **Inputs:** based on Mutable Grids' transistor input stage, pulled up to **3.3V** (not 5V). Inverting, so the firmware reads it inverted. Protects against +-12V Eurorack signals.
- **Outputs:** **5V** pulses via an NPN stage or a 5V buffer (e.g. 74HCT1G125 powered from 5V) with ~1 kOhm series resistor, short-circuit safe.
- Grids hardware is CC-BY-SA: credit it if the circuit is reused, don't use the Mutable name.
- **Exposed pads:** UART TX / RX / 3V3 / GND (debugging; optional DIY add-ons). No MIDI on the device itself.

### Power (decided: external 9V)
- **9V DC input, 2.1 mm barrel jack, centre negative** (guitar-pedal standard, so pedal supplies work).
- **Reverse-polarity protection** (series Schottky, or a P-channel MOSFET for no voltage loss), plus
  bulk capacitor (~100 uF) and 100 nF at the input.
- **9V -> 5V with a small buck (switching) module** on headers (e.g. MP1584-type): worst case ~400-500 mA
  (display up to 220 mA, LEDs, Pico, audio); a 7805 would burn ~2 W. Filter its output (ferrite / small
  LC + capacitors).
- **Pico 2: 5V into VSYS through a Schottky diode**, so USB can stay plugged in for programming and the
  Serial monitor at the same time.
- **3.3V LDOs after the 5V**: one for the DAC module (clean), and **[open]** one for the display.
- **Analog stage (fuzz/drive + headphone amp) from filtered 9V**, biased at 4.5V: more headroom, so the
  PCM5102's ~+-3V peaks fit without dividing the signal down. RC/LC filter on this 9V branch (pedal
  supplies, especially daisy chains, can be noisy).
- Clock out buffer from the 5V rail (5V pulses).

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

If the display runs on **SPI** instead of I2C: SCK / MOSI on GP4 / GP5 (moved to an SPI-capable pair if
needed), DC on GP3 (the spare output) and CS on GP28 (or CS tied to GND if it's the only SPI device);
RST to the Pico's RUN pin or an RC reset.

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

1. Display: 2.42" SSD1309 or Bolymin BL12864G2; I2C or SPI.
2. Menu buttons in addition to START/STOP and SHIFT (needs a 4th 165)?
3. Pots, encoders or a mix; how many, fixed or page-dependent.
4. Analog volume pot for the headphones.
5. Second modular output (trig) on GP3 (only if the display isn't on SPI).
6. Voices as tracks, polyphony, or a mix?
7. Granular controls.
8. Sample rate: 22.05 or 32 kHz.
9. Which generative / "something new" features go in.
