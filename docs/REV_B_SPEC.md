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
- **Two boards (decided)**, joined by a header / short ribbon (see section 2b for the pinout):
  1. **Control board**: Pico 2, display (SPI), 20 MX keys + LEDs, 4 encoders, 4 x 74HC165,
     3 x 74HCT595, **PCM5102 module**. **Works on its own**: powered from the Pico's USB, audio from the
     DAC module's own 3.5 mm jack, for quick tests without the audio board.
  2. **Audio board** (smaller): 9V input, power switch, 5V regulator, fuzz/drive, headphone amp,
     L/R line outs, clock in / reset in / clock out jacks and their circuits.
  Only line-level analog audio (L, R + its own ground) crosses to the audio board; I2S stays on the
  control board.

### Brain
- **Raspberry Pi Pico 2** (RP2350A: 2x Cortex-M33 with FPU, 520 KB RAM), soldered or socketed as a module.
- Core 0: audio + sequencer. Core 1: UI (display, keys, LEDs, pots).

### Display
- **Interface (decided): SPI** (full screen in ~1 ms; keeps the I2C bus free for the LED drivers).
  Pins: SCK, MOSI, DC, CS, RST (see pin map).
- **[open]** Which bigger 128x64 OLED (same resolution as Rev A, so the page UI carries over):
  - **2.42" SSD1309 module**, set to SPI (check the interface jumpers / resistors, 3.3V logic); or
  - **Bolymin BL12864G2** (SPD0301 controller, 60 x 30 mm viewing area, 3.3V), SPI variant or set to SPI
    (the datasheet's pin table is the 6800 parallel version). Pin 19 (DISF/VCC) high to turn the panel on.
    Up to 220 mA (all pixels on), typically much less. Controller command set to be confirmed (try the
    SSD1306/SSD1309 driver first, then SH1106 / U8g2).

### Keys, LEDs and encoders (decided)
- **20 MX keys**: 16 steps + START/STOP + SHIFT + 2 more (**[open]** what the last 2 do).
- **One LED per key, single colour** (decided; bi-colour dropped).
  - States: off = muted step, on = active step, **playhead blinks**; global dimming via the 595s' OE pin
    (PWM); the firmware can add a "dim" level by refreshing quickly (cheap on core 1).
- **4 encoders with push switch**, read through the 165 chain (no pots, no 4051 multiplexers).
  - Encoder common (C) and switch to GND; A, B, SW each to a 165 input with a 10 kOhm pull-up to 3V3.
  - Optional hardware debounce: 10 nF from each encoder A and B input to GND.
  - Firmware scans the chain at 1-2 kHz and decodes the encoders with a state table.

**Inputs: 4 x 74HC165 (SOIC-16), on the Pico's 3V3** = 32 inputs = 20 keys + 4 x (A, B, SW). Exactly full.
- 10 kOhm pull-up to 3V3 on every input (four 8-way bussed resistor networks save soldering).
- Pins people get wrong: **CLK INH (pin 15) to GND**; SER (pin 10) of the first chip to GND or 3V3,
  the others to the previous chip's QH (pin 9); the last chip's QH to the Pico; /QH (pin 7) open;
  100 nF next to every chip. **74HC, not 74LS** (LS needs 5V and would put 5V on the Pico).

**LEDs: 3 x 74HCT595 (SOIC-16), powered from +5V** = 24 outputs for 20 LEDs (4 spare).
- **HCT on 5V**: its inputs accept the Pico's 3.3V signals, its outputs are 5V, so any LED colour works
  (white / blue / true green need ~3V, too much for a 3.3V chip). Nothing goes back to the Pico, so it's safe.
- Wiring: output -> resistor -> LED -> GND. ~4-5 mA per LED: ~680 Ohm (red / yellow / green),
  ~390 Ohm (white / blue); tune by eye. About 35 mA per chip, under the ~70 mA limit.
- Shift clock shared with the 165 chain; separate latch (RCLK); OE on a PWM pin for brightness.
- 100 nF next to every chip.

### Pots
- None on the control board (encoders instead). Fuzz **Drive / Tone** (dual-gang) and the optional
  headphone volume are analog pots on the audio board. The Pico's ADC pins GP26-28 stay free.

### Audio path (decided)
**PCM5102 module -> stereo fuzz/drive (with bypass) -> headphone amp + line outs**

- **DAC: PCM5102 module on headers, on the control board** (the bare PCM5102A is TSSOP-20, too fine for
  home-made boards). Module jumpers: FLT = L, DEMP = L, XSMT = H, FMT = L; SCK to GND. 32-bit I2S frames.
- The module has **its own regulators**: feed its **VIN from VSYS (~5V)** through a small filter
  (ferrite bead or 10 Ohm + 10 uF). No separate 3V3A LDO needed.
- Standalone test: headphones in the module's own jack. With the audio board: its L / R / ground go
  through the connector to the fuzz/drive stage.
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

### Power (decided: external 9V, linear regulators, no buck; control board also runs from USB alone)
- **9V DC input, 2.1 mm barrel jack, centre negative** (guitar-pedal standard), on the audio board, with a
  **power switch**.
- **Reverse-polarity protection** (series Schottky, or a P-channel MOSFET for no voltage loss), plus a
  bulk capacitor (~100 uF) and 100 nF at the input.
- **9V -> 5V: linear regulator** (7805 / 78M05 / LM1117-5.0) on the audio board, quiet (no switching
  noise). Typical load ~200 mA -> ~0.8 W of heat: TO-220 with a small heatsink, or DPAK / SOT-223 on a
  large copper area.
- **Control board 5V = the Pico's VSYS (pin 39):**
  - USB plugged in: USB 5V -> the Pico's internal diode -> VSYS (~4.7V).
  - Audio board connected: its 5V -> **Schottky diode on the control board** -> VSYS.
  - Both: the diodes pick the higher one, no conflict. USB (up to 500 mA) is enough for the control board.
- **Rails:**

  | Rail | Where | From | Feeds |
  |---|---|---|---|
  | 9V | audio board | input, RC/LC filtered | fuzz/drive, headphone amp (biased at 4.5V) |
  | +5V | audio board | 5V regulator | the connector (-> VSYS), clock-out buffer |
  | VSYS (~4.7-5V) | control board | USB and / or audio board 5V | 74HCT595s + LEDs, DAC module VIN (filtered), display if 5V-capable |
  | 3V3 | control board | Pico pin 36 (3V3 OUT) | 74HC165s, pull-ups, clock-input pull-ups |

- Use **VSYS**, **not VBUS**, for the control board's 5V parts (VBUS is only powered with USB plugged in).
- **Pico pin 37 (3V3_EN) stays unconnected** (tying it to 3V3 can stop the regulator from starting).
- Never connect two 3.3V supplies together; one common GND.
- **[open]** Display supply: many 2.42" modules accept 5V (own regulator) -> VSYS; the Bolymin needs
  3.3V and can draw up to 220 mA, so it would get its own LDO from VSYS (e.g. LM1117-3.3, SOT-223).

---|---|---|
  | 9V | input, RC/LC filtered | fuzz/drive, headphone amp (biased at 4.5V: headroom for the DAC's full output) |
  | +5V | 5V regulator (audio board) | Pico VSYS (through a Schottky), 74HCT595s + LEDs, clock-out buffer, display if 5V-capable |
  | 3V3 | Pico pin 36 (3V3 OUT) | 74HC165s, pull-ups, clock-input pull-ups |
  | 3V3A | separate LDO (audio board), e.g. AP2112K-3.3 / MCP1700-3302 | DAC module only |

- **Pico 2: 5V into VSYS through a Schottky diode**, so USB can stay plugged in for programming and the
  Serial monitor at the same time.
- Use the board's own **+5V**, **not VBUS** (VBUS is only powered when a USB cable is plugged in).
- **Pico pin 37 (3V3_EN) stays unconnected** (tying it to 3V3 can stop the regulator from starting).
- Never connect two 3.3V supplies together; one common GND.
- **[open]** Display supply: many 2.42" modules accept 5V (own regulator); the Bolymin needs 3.3V and can
  draw up to 220 mA, so it would get its own LDO (e.g. LM1117-3.3, SOT-223).

---

## 2. Pin map (Pico 2, on the control board)

| GPIO | Function | Notes |
|---|---|---|
| GP0 | clock in | from the input transistor stage on the audio board (inverted) |
| GP1 | reset in | from the input transistor stage on the audio board (inverted) |
| GP2 | display SCK | SPI0 SCK |
| GP3 | display MOSI | SPI0 TX |
| GP4 | display DC | data / command |
| GP5 | display CS | SPI0 CSn |
| GP6 | 595 data (SER) | first 74HCT595 in the chain |
| GP7 | 595 latch (RCLK) | |
| GP8 | 595 OE (PWM) | global LED brightness (active low) |
| GP9 | spare | |
| GP10 | I2S BCK | PIO; LRCK must be BCK + 1 |
| GP11 | I2S LRCK | |
| GP12 | I2S DATA | to the PCM5102 module (control board) |
| GP13 | spare | |
| GP14 | shift clock | shared: 165 CLK and 595 SRCLK |
| GP15 | 165 load (SH/LD) | |
| GP16 | 165 data in (QH) | last 165 in the chain |
| GP17 | clock out | to the 5V output buffer on the audio board |
| GP18 | trig out / spare | **[open]** 2nd modular output |
| GP19-21 | spare | (the encoders are on the 165 chain) |
| GP22 | display RST | or an RC reset and GP22 spare |
| GP26-28 | spare (ADC-capable) | e.g. a direct pot later |

GP23-25 and GP29 are used inside the Pico 2 module (power control, VBUS sense, LED, VSYS sense).

## 2b. Connector between the boards (proposal)

2x8 pin header / 16-way ribbon, as short as practical. The audio board powers the control board when
connected; analog audio has its own ground wires next to it.

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | +5V (audio board -> Schottky -> VSYS) | 2 | +5V |
| 3 | GND | 4 | GND |
| 5 | AUDIO L (DAC module out) | 6 | AGND (audio ground) |
| 7 | AUDIO R (DAC module out) | 8 | AGND |
| 9 | GND | 10 | GND |
| 11 | CLOCK IN (to GP0) | 12 | RESET IN (to GP1) |
| 13 | CLOCK OUT (from GP17) | 14 | TRIG OUT (from GP18) |
| 15 | GND | 16 | spare |

- AGND pins connect to the DAC module's audio ground (its G pin) on the control board, and to the audio
  ground of the fuzz / amp on the audio board; GND and AGND meet at one point on the control board
  (at the DAC module).
- Clock / reset inputs: the protection transistor stage sits on the **audio board** next to its jack;
  its collector (open, inverted signal) crosses the connector, and the **10 kOhm pull-up to 3V3 is on the
  control board** (next to the Pico). Without the audio board the inputs simply read "no clock".
- Clock / trig outputs: 3.3V logic from the Pico crosses the connector to the 5V buffer on the audio board.

---|---|---|---|
| 1 | +5V | 2 | +5V |
| 3 | GND | 4 | GND |
| 5 | I2S BCK (GP10) | 6 | GND |
| 7 | I2S LRCK (GP11) | 8 | GND |
| 9 | I2S DATA (GP12) | 10 | GND |
| 11 | CLOCK IN (to GP0) | 12 | RESET IN (to GP1) |
| 13 | CLOCK OUT (from GP17) | 14 | TRIG OUT (from GP18) |
| 15 | GND | 16 | spare |

- Clock / reset inputs: the protection transistor stage sits on the **audio board** next to its jack;
  its collector (open, inverted signal) crosses the connector, and the **10 kOhm pull-up to 3V3 is on the
  control board** (next to the Pico).
- Clock / trig outputs: 3.3V logic from the Pico crosses the connector to the 5V buffer on the audio board.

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
- Drivers: 165 chain (20 keys + 4 encoders, 1-2 kHz scan, encoder state-table decoding), 595 LEDs
  (on/off, blinking playhead, OE dimming), SPI display (SSD1309, or the Bolymin's SPD0301 once its
  command set is confirmed).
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

1. Display: 2.42" SSD1309 or Bolymin BL12864G2 (SPI decided), and its supply.
2. What the 2 extra keys do (20 keys = 16 steps + START/STOP + SHIFT + 2).
3. Analog volume pot for the headphones.
4. Second modular output (trig) on GP18.
5. Voices as tracks, polyphony, or a mix.
6. Granular controls.
7. Sample rate: 22.05 or 32 kHz.
8. Which generative / "something new" features go in.
