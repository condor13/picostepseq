# Project status: Tegula (handover notes)

Last updated: 2026-12-26. Read this first in any new session.
Working branch: `claude/optimistic-darwin-w4bquz`.

## Who does what
- The owner designs the hardware (Eagle 9.6.2; moving to KiCad for later projects).
  Parts come from TME in one order; boards are fabbed at JLCPCB and hand-soldered.
- Claude writes the firmware, checks the .sch/.brd/Gerbers, and makes Eagle libraries and renders.
- Ask before big design changes. Show a mockup before changing any screen or UI.

## Rev A firmware (done, working on hardware)
- `arduino/picostepseq/`: Pico FM/PD synth and sequencer.
- Features: delay modes, reverb, drift, HOLD, drone, TRACKER, SHIFT pages, clock/trig out. No USB MIDI.
- Uses under 40% CPU at 200 MHz.

## Tegula V2 control board (ordering)
- Product name: **Tegula** (silkscreen: "Tegula FM Sequencer" / "Tegula 16 FM v1.0").
- Final files: `picostepseq_mk2_16a_controlBoard_v1_07_TZTaliexpress-DISPLAY.sch/.brd`, kept by the owner.
  Checked: 192 parts, 109 nets, 0 problems, 0 unrouted, 0 clearance violations.
- Display: **GME242-7PW** 2.42" SSD1309 SPI OLED, 7 pins. Eagle library: `hardware/v2/eagle/GME242_7P.lbr`.
  - Placed as DISP2 at R180, so the firmware must rotate the picture 180°.
  - Pins: 1 VSS = GND, 2 VDD = 3V3D, 3 SCLK, 4 SDA (MOSI), 5 RES, 6 DC, 7 CS.
- Eagle tip: when ADD can't find a new library, drag the device from Control Panel → Libraries onto the schematic.
- Gerber check: `hardware/v2/check/v1_07_gerber_*.png`.
  - Before ordering, change DRC Copper/Dimension from 10 mil to 12 mil, then approve only the trace-to-mounting-hole errors.
  - Order remark: "encoder slots are PLATED".
  - Mounting holes get nylon washers.
- Tools in `hardware/tools/`:
  - `consist.py`: checks the schematic against the board
  - `check_brd.py`: unrouted nets, clearances
  - `gerbrender.py`: renders Gerbers
  - `texture.py` / `scene.py`: Blender renders

### Pico 2 pin map
| Pin | Function |
|---|---|
| GP0 / GP1 | clock in / reset in |
| GP2–5 | display SPI |
| GP22 | display reset |
| GP6 | SK6812 LEDs, through a 74AHCT1G125 |
| GP7 / GP8 / GP9 | PLAY / STOP / SHIFT |
| GP10 / GP11 / GP12 | I2S BCK / LRCK / DATA, on J2 pins 6 / 8 / 7 |
| GP13 | MIDI in: UART0 RX, X1-5, 10k pull-up |
| GP19 | MIDI out: X1-7, PIO UART TX |
| GP14 / GP15 / GP16 | 74HC165 CLK / SH-LD / DATA: 20 keys and 4 encoders |
| GP17 / GP18 | clock / trig out, through AHCT buffers |
| GP20 / GP21 | I2C (SDA / SCL) |
| GP26 / GP27 / GP28 | DEL / REV / VOL pots |

### X1 (2x10) pinout
| X1 pin | Signal |
|---|---|
| 1, 2 | INCLK |
| 3, 4 | INRST |
| 5 | MIDI-IN |
| 6, 8, 17, 19 | GND |
| 7 | MIDI-OUT |
| 9 | OUT_CLK |
| 10, 12 | VOL-L / VOL-R send |
| 11 | OUT_TRIG |
| 13, 14 | VOL-L return |
| 15, 16 | VOL-R return |
| 18, 20 | AGND |

### J2
| J2 pin | Signal |
|---|---|
| 1–3 | VCC (9 V) |
| 4, 5, 9 | GND |
| 6 | BCK |
| 7 | DATA |
| 8 | LRCK |
| 10 | +5V |

- MIDI uses TRS type A. The MIDI circuit sits on the output board:
  - IN: H11L1 on 5 V
  - OUT: 74AHCT1G125, 220 Ω to the tip, and +5 V through 220 Ω to the ring
- Output board: DAC plus op-amps. A fuzz stage (RAT-style) is still undecided.

## Next: V2 firmware (when the boards arrive)
- SSD1309 SPI driver for the GME242, rotated 180°.
- Key and encoder scan through the 74HC165 chain. Set GP14/15 and the SPI pins to slow slew rate and low drive.
- SK6812 LEDs with a total current cap of about 250–300 mA.
- Pots with averaging.
- PLAY / STOP / SHIFT buttons.
- MIDI in and out.
- A bootloader key combo.
- Bring the board up step by step from the owner's photos.

## Later: GrainStorm (granular synth, replaces the "BeatSqueezer" STM32F407 proof of concept)
- Reuses this same control board. The Pico runs **"panel mode"** firmware:
  - shows the screen frames the main CPU sends
  - sets the LEDs
  - reports keys, encoders and pots
  - passes MIDI through
- Link: two-way UART at 2–3 Mbaud on J2. GP12 = Pico → main CPU, GP11 = main CPU → Pico, GP10 spare (sync), plus GND.
  Use 33–100 Ω series resistors at the main CPU end.
- The main CPU keeps the whole GUI:
  - draws into a 1 KB framebuffer and sends only the changed 128-byte strips (pages)
  - sends 20 × 3 bytes of LED colours
- Main CPU candidates: Daisy Seed (H750 with 64 MB SDRAM and a built-in codec, preferred), Teensy 4.1 with PSRAM, or an STM32H7.
  Target: 32 grains with polyphony.
- To write: the panel firmware, plus a small C library for the main CPU (send frame, set LEDs, read events).
