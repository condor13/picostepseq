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
- **Two boards (decided)**, plugged together with **board-to-board pin headers** (no ribbon; see 2b):
  1. **Control board**: **9V input + power switch + 5V regulator**, Pico 2, display (SPI), 20 MX keys +
     RGB LEDs, 4 encoders, 4 x 74HC165, and a **DAC test header** (see 2c) so the board can be
     tested on its own: plug the PCM5102 module into it and listen on the module's jack.
  2. **Audio board** (smaller): **PCM5102 module** (final position), fuzz/drive, headphone amp,
     L/R line outs, clock in / reset in / clock out jacks and their circuits.
  I2S (digital) crosses the connector; all analog audio stays on the audio board.

### Brain
- **Raspberry Pi Pico 2** (RP2350A: 2x Cortex-M33 with FPU, 520 KB RAM), soldered or socketed as a module.
- Core 0: audio + sequencer. Core 1: UI (display, keys, LEDs, pots).

### Display (decided: Raystar REX012864J, 2.42", SPI)
- **Raystar REX012864JYPP3N00000**: 2.42" OLED, 128x64, **SSD1309**, yellow (the "Y"; W = white,
  B = blue, ... in the part number). Same resolution as Rev A, so the page UI carries over.
- **A module on a PCB** (75 x 52.7 x 8.5 mm, 4 mounting holes, active area 55.01 x 27.49 mm), with a
  **20-pin header at 2.54 mm**. No FPC, no external high voltage needed (generated on the module).
  Same outline as the Bolymin BL12864G2, so the two are interchangeable.
- **Supply 3.0-3.3V only (absolute max 4V)**, ~135 mA typ / 150 mA max at 50% pixels on. Gets its **own
  3.3V LDO from VSYS** (e.g. AP2112K-3.3 SOT-23-5, or LM1117-3.3 SOT-223), not the Pico's 3V3.
  10 uF + 100 nF at the module's VDD pin.
- **Ships in 8080 parallel mode**; must be switched to **SPI** (usually solder jumpers / 0 Ohm resistors on
  the back of the module; **[open]** check on the actual module).
- Wiring in SPI mode:

  | Display pin | Signal | Connect to |
  |---|---|---|
  | 1 | VDD | display 3.3V LDO |
  | 2 | VSS | GND |
  | 4 | D0 = SCLK | GP2 (Pico pin 4) |
  | 5 | D1 = SDIN (MOSI) | GP3 (Pico pin 5) |
  | 6-11 | D2-D7 | GND (usual SSD1309 SPI wiring; check the module's jumper notes) |
  | 12 | CS | GP5 (Pico pin 7) |
  | 14 | /RES | GP22 (Pico pin 29) |
  | 15 | R/W | GND |
  | 16 | D/C | GP4 (Pico pin 6) |
  | 17 | E | GND |
  | 19 | DISP | 3.3V (display on) |
  | 3, 13, 18, 20 | NC | not connected |

### Keys, LEDs and encoders (decided)
- **20 MX keys**: 16 steps + START/STOP + SHIFT + 2 more (**[open]** what the last 2 do).
- **One addressable RGB LED per key: SK6812** (decided), 20 in one chain. Full colour per key (e.g.
  wave colours on the STEP page, white playhead, dim muted steps, pattern colours in the tracker).
- **4 encoders with push switch**, read through the 165 chain (no pots, no 4051 multiplexers).
  - Encoder common (C) and switch to GND; A, B, SW each to a 165 input with a 10 kOhm pull-up to 3V3.
  - Optional hardware debounce: 10 nF from each encoder A and B input to GND.
  - Firmware scans the chain at 1-2 kHz and decodes the encoders with a state table.

**Inputs: 4 x 74HC165 (SOIC-16), on the Pico's 3V3** = 32 inputs = 20 keys + 4 x (A, B, SW). Exactly full.
- 10 kOhm pull-up to 3V3 on every input (four 8-way bussed resistor networks save soldering).
- Pins people get wrong: **CLK INH (pin 15) to GND**; SER (pin 10) of the first chip to GND or 3V3,
  the others to the previous chip's QH (pin 9); the last chip's QH to the Pico; /QH (pin 7) open;
  100 nF next to every chip. **74HC, not 74LS** (LS needs 5V and would put 5V on the Pico).

**LEDs: 20 x SK6812, one chain, data from GP6** (replaces the 74HCT595s and LED resistors).
- **[open] Mounting:** **SK6812MINI-E** (reverse-mount, sits in a ~3.5 x 2.8 mm PCB cutout under each MX
  switch and shines through the switch's LED window; cutouts milled with the CNC), or a flat SK6812
  (5050 / 3535) under switches with a clear / "SMD-friendly" housing (no cutouts).
- **Chain:** Pico GP6 -> **74HCT1G125** (single buffer, powered from VSYS, its /OE to GND) -> **330 Ohm**
  -> DIN of LED 1; DOUT of each LED -> DIN of the next; DOUT of LED 20 open. Route it as a snake.
  The buffer lifts the Pico's 3.3V data to 5V (the LEDs run at ~4.7-5V and want a near-5V signal).
- **Power from VSYS:** **100 nF at every LED** (VDD to GND, right at the LED) and a **bulk capacitor**
  (~220-470 uF) where the LED supply enters the chain.
- **Brightness limited in firmware** (max ~20-25%): each LED can draw ~60 mA at full white (1.2 A for 20),
  too much for the 7805 and USB; limited, it's typically ~5-10 mA each, ~100-200 mA total.
- Driven by the RP2350's **PIO** (Adafruit NeoPixel library on arduino-pico): no CPU load, no effect on
  audio. Colour order (GRB / GRBW) is a firmware setting.

### Pots
- None on the control board (encoders instead). Fuzz **Drive / Tone** (dual-gang) and the optional
  headphone volume are analog pots on the audio board. The Pico's ADC pins GP26-28 stay free.

### Audio path (decided)
**PCM5102 module -> stereo fuzz/drive (with bypass) -> headphone amp + line outs**

- **DAC: PCM5102 module on headers, on the audio board** (the bare PCM5102A is TSSOP-20, too fine for
  home-made boards). Module jumpers: FLT = L, DEMP = L, XSMT = H, FMT = L; SCK to GND. 32-bit I2S frames.
- The module has **its own regulators**: feed its **VIN from the 5V (VSYS) line** through a small filter
  (ferrite bead or 10 Ohm + 10 uF). No separate 3V3A LDO needed.
- I2S comes from the control board through the connector (GND pins between the I2S lines).
- For testing the control board alone, the same module plugs into the **DAC test header** on the
  control board (section 2c).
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
- No MIDI and no UART pads (pins are used; the USB Serial monitor is used for debugging).

### Power (decided: external 9V on the control board, linear 5V regulator, no buck)
- **9V DC input on the control board**: 2.1 mm barrel jack, **centre negative** (guitar-pedal standard),
  **power switch**.
- **Reverse-polarity protection:** a series Schottky (**SS34** or **SS14**, SMA) or a P-channel MOSFET
  (no voltage loss). Bulk capacitor (~100 uF) + 100 nF after it.
- **9V -> 5V: linear regulator** on the control board: **7805** (TO-220, small heatsink) or **78M05**
  (DPAK, large copper area). Datasheet capacitors (0.33 uF in, 0.1 uF out) plus ~10 uF each side.
  About (9 - 5) V x 250 mA = ~1 W of heat.
- **5V regulator -> Schottky (SS14 / SS34 / B5819W, 40V >= 1A) -> Pico VSYS (pin 39).**
  Anode at the regulator, cathode (band) at VSYS. VSYS ends up ~4.6-4.7V.
  - USB plugged in at the same time: USB 5V reaches VSYS through the Pico's own internal diode;
    the diodes pick the higher supply, no conflict. USB alone also runs the control board (testing).
- **Rails:**

  | Rail | Board | From | Feeds |
  |---|---|---|---|
  | 9V | control | input, after the reverse-polarity diode | 5V regulator; through the connector to the audio board (RC/LC filtered there) for fuzz/drive + headphone amp (biased at 4.5V) |
  | VSYS (~4.7V, "5V") | control | 5V regulator via Schottky, and / or USB | SK6812 LEDs + 74HCT1G125 buffer, display 3.3V LDO, DAC test header VIN; through the connector: DAC module VIN (filtered), clock-out buffer |
  | 3V3 | control | Pico pin 36 (3V3 OUT) | 74HC165s, all pull-ups (keys, encoders, clock / reset inputs) |

- Use **VSYS**, **not VBUS**, for the 5V parts (VBUS only has power while USB is plugged in).
- **Pico pin 37 (3V3_EN) stays unconnected** (tying it to 3V3 can stop the regulator from starting).
- Never connect two 3.3V supplies together; one common GND.
- With only USB connected, the audio board's fuzz/headphone stage has no 9V: use the DAC test header
  (or plug in the 9V supply) for sound.
- **Display 3.3V LDO** from VSYS (AP2112K-3.3 or LM1117-3.3): the REX012864J needs 3.0-3.3V (max 4V),
  ~135-150 mA.

---

## 2. Pin map: every Pico 2 pin (control board)

| Pico pin | Name | Connect to |
|---|---|---|
| 1 | GP0 | **CLOCK IN**: connector pin 13; 10 kOhm pull-up to 3V3 (on the control board) |
| 2 | GP1 | **RESET IN**: connector pin 14; 10 kOhm pull-up to 3V3 |
| 3 | GND | GND |
| 4 | GP2 | **display SCK** (SPI0 SCK) |
| 5 | GP3 | **display MOSI** (SPI0 TX; "SDA" / "D1" / "DIN" on some modules) |
| 6 | GP4 | **display DC** (data / command) |
| 7 | GP5 | **display CS** |
| 8 | GND | GND |
| 9 | GP6 | **LED data**: 74HCT1G125 input -> 330 Ohm -> DIN of the first SK6812 |
| 10 | GP7 | spare |
| 11 | GP8 | spare |
| 12 | GP9 | spare |
| 13 | GND | GND |
| 14 | GP10 | **I2S BCK**: DAC test header + connector pin 7 |
| 15 | GP11 | **I2S LRCK**: DAC test header + connector pin 9 (must be BCK + 1) |
| 16 | GP12 | **I2S DATA**: DAC test header + connector pin 11 |
| 17 | GP13 | spare |
| 18 | GND | GND |
| 19 | GP14 | **165 clock**: pin 2 (CLK) of **all** 74HC165s |
| 20 | GP15 | **165 load**: pin 1 (SH/LD) of **all** 74HC165s |
| 21 | GP16 | **165 data in**: pin 9 (QH) of the **last** 74HC165 |
| 22 | GP17 | **CLOCK OUT**: connector pin 15 (3.3V logic to the 5V buffer on the audio board) |
| 23 | GND | GND |
| 24 | GP18 | **TRIG OUT**: connector pin 16 (or spare) |
| 25 | GP19 | spare |
| 26 | GP20 | spare |
| 27 | GP21 | spare |
| 28 | GND | GND |
| 29 | GP22 | **display RST** (or an RC reset on the display and GP22 spare) |
| 30 | RUN | optional reset button to GND; otherwise unconnected |
| 31 | GP26 / ADC0 | spare |
| 32 | GP27 / ADC1 | spare |
| 33 | AGND | GND |
| 34 | GP28 / ADC2 | spare |
| 35 | ADC_VREF | unconnected |
| 36 | 3V3 (OUT) | **3V3 rail** (165s, pull-ups) |
| 37 | 3V3_EN | **unconnected** |
| 38 | GND | GND |
| 39 | VSYS | **VSYS rail**: Schottky cathode from the 5V regulator; feeds SK6812s + buffer, test header VIN, connector |
| 40 | VBUS | unconnected (USB 5V, used inside the Pico) |
| debug pads | SWCLK / GND / SWDIO | unconnected (optional test pads) |

Chip chains (for reference):
- **74HC165 x 4 (3V3):** pin 1 SH/LD <- GP15; pin 2 CLK <- GP14; **pin 15 CLK INH -> GND**; pin 10 SER:
  first chip -> GND, others <- previous chip's pin 9; pin 9 QH -> next chip's pin 10, last chip's -> GP16;
  pin 7 /QH open; pin 16 -> 3V3, pin 8 -> GND, 100 nF; inputs A-H (pins 11-14, 3-6) <- keys / encoders
  with 10 kOhm pull-ups to 3V3; keys and encoder commons to GND.
- **SK6812 x 20 (VSYS):** GP6 -> 74HCT1G125 -> 330 Ohm -> LED 1 DIN; each DOUT -> next DIN; 100 nF at every
  LED; bulk 220-470 uF at the start of the chain.
- **74HCT1G125 (SOT-23-5), 3.3V -> 5V level shifter for the LED data:** pin 1 /OE -> GND; pin 2 A <- GP6
  (Pico pin 9); pin 3 GND; pin 4 Y -> 330 Ohm -> LED 1 DIN; pin 5 VCC -> VSYS; 100 nF from pin 5 to GND.
  If SOT-23-5 (0.95 mm pitch) is too fine for the home process: **74HCT125 (SOIC-14)**, one buffer used
  (pin 1 /OE1 -> GND, pin 2 A1 <- GP6, pin 3 Y1 -> 330 Ohm -> LED 1, pin 14 VCC -> VSYS, pin 7 GND);
  unused inputs and /OE pins -> GND.

## 2b. Connector between the boards

Board-to-board pin headers (male on one board, female on the other), **2x8, 2.54 mm**, no ribbon.

| Pin | Signal | Pin | Signal |
|---|---|---|---|
| 1 | +9V | 2 | +9V |
| 3 | VSYS ("5V") | 4 | VSYS |
| 5 | GND | 6 | GND |
| 7 | I2S BCK (GP10) | 8 | GND |
| 9 | I2S LRCK (GP11) | 10 | GND |
| 11 | I2S DATA (GP12) | 12 | GND |
| 13 | CLOCK IN (to GP0) | 14 | RESET IN (to GP1) |
| 15 | CLOCK OUT (from GP17) | 16 | TRIG OUT (from GP18) |

- Clock / reset inputs: the protection transistor stage sits on the **audio board** next to its jack;
  its collector (open, inverted signal) crosses the connector, and the **10 kOhm pull-up to 3V3 is on the
  control board**. Without the audio board the inputs simply read "no clock".
- Clock / trig outputs: 3.3V logic from the Pico crosses to the 5V buffer on the audio board.
- On the audio board, the analog ground of the fuzz / amp / jacks and the digital GND meet at one point
  (at the DAC module).

## 2c. DAC test header (control board)

6-pin, 2.54 mm, **in the same order as the PCM5102 module's pins**, so the module plugs straight in:

| Header pin | Module pin | Connect to |
|---|---|---|
| 1 | SCK | GND (the module makes its own clock) |
| 2 | BCK | GP10 |
| 3 | DIN | GP12 |
| 4 | LCK | GP11 |
| 5 | GND | GND |
| 6 | VIN | VSYS |

Only fit one DAC module at a time (test header **or** audio board), both share the same I2S lines.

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
- Drivers: 165 chain (20 keys + 4 encoders, 1-2 kHz scan, encoder state-table decoding), SK6812 RGB LEDs
  via PIO (colour states, brightness limit), SPI display (SSD1309).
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

1. Display: Raystar REX012864J decided; check how its SPI jumpers are set on the actual module.
1b. SK6812 mounting: MINI-E reverse-mount (PCB cutouts) or flat under clear-housing switches.
2. What the 2 extra keys do (20 keys = 16 steps + START/STOP + SHIFT + 2).
3. Analog volume pot for the headphones.
4. Second modular output (trig) on GP18.
5. Voices as tracks, polyphony, or a mix.
6. Granular controls.
7. Sample rate: 22.05 or 32 kHz.
8. Which generative / "something new" features go in.
