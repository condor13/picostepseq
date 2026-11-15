/**
 * synth.h -- tiny gritty mono synth voice + stereo ping-pong delay for picostepseq
 *
 * Signal flow (two voices: the sequenced voice and an optional sustained drone voice):
 *   model (saw/square/pulse/saw+sub/FM2/FM3/FBFM/PD/sine/tri/supersaw/noise)
 *     -> drive/clip -> resonant LPF -> amp env -> bitcrush
 *   voices summed (dry, centre) + stereo ping-pong delay (forward / reverse / freeze / reverse freeze)
 *     -> stereo reverb -> volume -> L/R
 * Slow "drift" random walks gently move cutoff, the model's timbre control and pitch.
 * HOLD: decay fully up = the sequenced note sustains until the next note.
 *
 * - Oscillators are intentionally NOT band-limited (aliasing = grit)
 * - One Attack/Decay envelope drives amplitude, filter cutoff and (via the Env
 *   amount) the FM index / PD amount ("pluck")
 * - Step gate ends the note early with a short release
 * - Audio runs in integer math, envelope/filter/model coefficients are computed
 *   once per block (control rate) in float
 *
 * Threading: synth_note_on()/synth_note_off() may be called from either core,
 * they only post events. synth_render_block() must only be called from one core.
 *
 * This file has no Arduino dependencies so the DSP can be tested on a desktop.
 */

#include <stdint.h>
#include <math.h>

// on the Pico, keep the audio render loop in RAM: running from flash through the small
// XIP cache (shared with core1's display code) stalls it and causes clicks / dropouts
#ifndef __not_in_flash_func
#define __not_in_flash_func(func) func  // desktop builds
#endif

const int synth_sample_rate = 22050;  // low-ish on purpose: lo-fi & cheap
const int synth_block_size = 32;      // samples per control-rate update (~1.45 ms)

enum {
  // voice
  SYN_WAVE = 0,
  SYN_ATTACK,
  SYN_DECAY,
  SYN_CUTOFF,
  SYN_RESO,
  SYN_ENVAMT,
  SYN_GRIT,
  // delay
  SYN_DLY_TIME,
  SYN_DLY_FBK,
  SYN_DLY_MIX,
  SYN_DLY_TONE,
  SYN_DLY_GRIT,
  // model controls (A, B) for each model that has them
  SYN_FM2_RATIO,
  SYN_FM2_INDEX,
  SYN_FM3_RATIO,
  SYN_FM3_INDEX,
  SYN_FBFM_FEEDBACK,
  SYN_FBFM_INDEX,
  SYN_PD_SHAPE,
  SYN_PD_AMOUNT,
  // added later (kept at the end so older patch files still load)
  SYN_SSAW_DETUNE,
  SYN_SSAW_MIX,
  SYN_NOISE_COLOR,
  SYN_NOISE_PITCH,
  SYN_VOLUME,
  // SPACE page
  SYN_REV_SIZE,
  SYN_REV_MIX,
  SYN_DRONE_LEVEL,
  SYN_DRIFT_RATE,
  SYN_DRIFT_DEPTH,
  SYN_DRIFT_PITCH,
  SYN_COUNT
};

enum {
  WAVE_SAW = 0, WAVE_SQUARE, WAVE_PULSE, WAVE_SAWSUB,
  WAVE_FM2, WAVE_FM3, WAVE_FBFM, WAVE_PD,
  WAVE_SINE, WAVE_TRI, WAVE_SUPERSAW, WAVE_NOISE,  // added later: at the end, so saved per-step waves stay valid
  WAVE_COUNT
};

const char* const synth_wave_labels[WAVE_COUNT] = {
  "saw", "square", "pulse", "saw+sub", "FM 2-op", "FM 3-op", "FB FM", "PD",
  "sine", "tri", "supersaw", "noise"
};

// which params are a model's two controls (-1 = none), and their short labels
const int synth_model_param_a[WAVE_COUNT] = { -1, -1, -1, -1, SYN_FM2_RATIO, SYN_FM3_RATIO, SYN_FBFM_FEEDBACK, SYN_PD_SHAPE,
                                              -1, -1, SYN_SSAW_DETUNE, SYN_NOISE_COLOR };
const int synth_model_param_b[WAVE_COUNT] = { -1, -1, -1, -1, SYN_FM2_INDEX, SYN_FM3_INDEX, SYN_FBFM_INDEX, SYN_PD_AMOUNT,
                                              -1, -1, SYN_SSAW_MIX, SYN_NOISE_PITCH };
const char* const synth_model_label_a[WAVE_COUNT] = { "", "", "", "", "Rat", "Rat", "Fbk", "Shp", "", "", "Dtn", "Col" };
const char* const synth_model_label_b[WAVE_COUNT] = { "", "", "", "", "Idx", "Idx", "Idx", "Amt", "", "", "Mix", "Pit" };

// FM ratios always in tune; a ratio param (0-127) snaps to one of these
const int fm_ratio_count = 9;
const uint8_t fm_ratios_x2[fm_ratio_count] = { 1, 2, 3, 4, 6, 7, 8, 10, 14 };  // ratio * 2
const char* const fm_ratio_labels[fm_ratio_count] = { "0.5", "1", "1.5", "2", "3", "3.5", "4", "5", "7" };
inline int fm_ratio_index(int p) { return (p * (fm_ratio_count - 1) + 63) / 127; }
const int fm_ratio_step = 16;  // param change per encoder detent, so each detent = next ratio

// tempo-synced delay times, in quarter notes
const int dly_time_count = 6;
const float dly_time_quarters[dly_time_count] = { 0.25f, 1.0f / 3, 0.5f, 0.75f, 2.0f / 3, 1.0f };
const char* const dly_time_labels[dly_time_count] = { "1/16", "1/8T", "1/8", "1/8.", "1/4T", "1/4" };

const int synth_param_max[SYN_COUNT] = {
  WAVE_COUNT - 1, 127, 127, 127, 127, 127, 127,   // voice
  dly_time_count - 1, 127, 127, 127, 127,         // delay
  127, 127, 127, 127, 127, 127, 127, 127,         // models
  127, 127, 127, 127,                             // supersaw, noise
  127,                                            // volume
  127, 127, 127, 127, 127, 127,                   // reverb size/mix, drone level, drift rate/depth/pitch
};

// the global patch, edited by UI (core1), read by audio (core0)
volatile int synth_params[SYN_COUNT] = {
  WAVE_SAW,  // wave
  2,         // attack
  45,        // decay
  45,        // cutoff
  70,        // resonance
  70,        // env amount
  25,        // grit
  3,         // delay time: 1/8 dotted
  55,        // delay feedback
  40,        // delay mix
  70,        // delay tone
  20,        // delay grit
  16, 50,    // FM2: ratio 1, index
  48, 45,    // FM3: ratio 2, index
  60, 40,    // FBFM: feedback, index
  30, 80,    // PD: shape, amount
  50, 80,    // supersaw: detune, side mix
  70, 0,     // noise: colour, pitch (0 = white)
  127,       // volume
  80, 25,    // reverb: size, mix
  90,        // drone level
  40, 0, 0,  // drift: rate, depth (0 = off), pitch (0 = stays in tune)
};
volatile bool synth_patch_dirty = false;
volatile float synth_bpm = 120;  // set by the sequencer side, used for delay time
volatile int synth_dly_mix_override = -1;  // song mode: per-cell delay mix, -1 = use SYN_DLY_MIX
// delay mode (not saved, starts at forward)
enum { DLY_MODE_FWD = 0, DLY_MODE_REV, DLY_MODE_FRZ, DLY_MODE_FRZ_REV, DLY_MODE_COUNT };
const char* const dly_mode_labels[DLY_MODE_COUNT] = { "fwd", "rev", "frz", "frz<" };
volatile int synth_dly_mode = DLY_MODE_FWD;

// change a param by a delta, clamped to its range
void synth_param_adjust(int p, int delta) {
  if (p < 0 || p >= SYN_COUNT) { return; }
  int v = synth_params[p] + delta;
  if (v < 0) { v = 0; }
  if (v > synth_param_max[p]) { v = synth_param_max[p]; }
  synth_params[p] = v;
  synth_patch_dirty = true;
}

// --- note events (posted from any core) ---

volatile uint8_t synth_on_note = 0;
volatile int8_t synth_on_wave = -1;  // per-step wave, -1 = follow global wave
volatile uint8_t synth_off_note = 0;
volatile bool synth_off_gated = false;  // note-off came from the sequencer's gate (ignored while HOLD)
volatile uint32_t synth_on_count = 0;
volatile uint32_t synth_off_count = 0;
volatile bool synth_seq_playing = false;  // set by the sequencer side; a HOLD note releases on stop

void synth_note_on(int note, int wave = -1) {
  if (note < 0) { note = 0; }
  if (note > 127) { note = 127; }
  if (wave >= WAVE_COUNT) { wave = -1; }
  synth_on_note = note;
  synth_on_wave = wave;
  __sync_synchronize();
  synth_on_count = synth_on_count + 1;
}

// gated = true for the sequencer's gate ends (HOLD ignores those), false for key releases
void synth_note_off(int note, bool gated = false) {
  if (note < 0) { note = 0; }
  if (note > 127) { note = 127; }
  synth_off_note = note;
  synth_off_gated = gated;
  __sync_synchronize();
  synth_off_count = synth_off_count + 1;
}

// --- drone voice events ---

volatile uint8_t synth_drone_note = 0;
volatile int8_t synth_drone_wave = -1;
volatile uint32_t synth_drone_on_count = 0;
volatile uint32_t synth_drone_off_count = 0;

void synth_drone_on(int note, int wave = -1) {
  if (note < 0) { note = 0; }
  if (note > 127) { note = 127; }
  if (wave >= WAVE_COUNT) { wave = -1; }
  synth_drone_note = note;
  synth_drone_wave = wave;
  __sync_synchronize();
  synth_drone_on_count = synth_drone_on_count + 1;
}

void synth_drone_off() {
  synth_drone_off_count = synth_drone_off_count + 1;
}

// --- voice state (owned by the audio core) ---

enum { ENV_IDLE = 0, ENV_ATTACK, ENV_DECAY, ENV_RELEASE };

struct SynthVoice {
  uint32_t phase;
  uint32_t sub_phase;
  uint32_t mod1_phase, mod2_phase;  // FM modulators
  int32_t fb1, fb2;                 // FB FM feedback history
  uint32_t inc;
  uint8_t note;
  int8_t wave;                      // -1 = follow global
  int env_stage;
  float env;
  bool hold_sustain;                // HOLD ignored a gate end; release when the sequencer stops
  int32_t amp_last;  // Q15 amplitude at end of previous block
  int32_t low, band; // filter state
  uint32_t ss_phase[4];             // supersaw side oscillators
  uint32_t noise_state;             // noise: xorshift state
  uint32_t noise_hold_phase;        // noise: sample & hold clock
  int32_t noise_held, noise_lp;     // noise: held value, colour filter
  uint32_t on_seen, off_seen;
};

SynthVoice synth_voice;   // the sequenced voice
SynthVoice synth_drone;   // the sustained drone voice
uint32_t synth_note_incs[128];
int16_t synth_sine[1024];  // full-scale (Q15) sine

// --- drift: slow smoothed random walks (cutoff, timbre, pitch) ---

struct DriftWalk { float val, target, timer; };
DriftWalk drift_walk[3];
uint32_t drift_rand_state = 0x9e3779b9u;

float drift_rand() {  // -1..1
  uint32_t x = drift_rand_state;
  x ^= x << 13; x ^= x >> 17; x ^= x << 5;
  drift_rand_state = x;
  return (int32_t)x / 2147483648.0f;
}

// --- stereo ping-pong delay ---

const int dly_max_samples = synth_sample_rate * 3 / 2;  // 1.5 s per side
int16_t dly_buf_l[dly_max_samples];
int16_t dly_buf_r[dly_max_samples];
struct {
  int wr;          // write index
  float time_cur;  // current delay in samples (slews toward target)
  int32_t lp_l, lp_r;  // tone lowpass state
  // reverse playback: two read heads walk backwards through delay-time-long chunks,
  // crossfaded with complementary sin^2 / cos^2 windows so the chunk edges don't click
  uint32_t rev_phase;          // chunk phase of head A (head B is half a chunk later)
  int rev_a_start, rev_a_pos;  // head A: where its chunk started, how far back it has read
  int rev_b_start, rev_b_pos;
} dly;

// --- stereo reverb (Freeverb-style: 6 damped combs + 2 allpasses per side) ---

const int rev_combs = 6;
const int rev_allpasses = 2;
const int rev_spread = 12;  // right side is slightly longer: stereo width
const int rev_comb_len[rev_combs] = { 558, 594, 638, 678, 711, 745 };
const int rev_ap_len[rev_allpasses] = { 278, 220 };
int16_t rev_comb_buf[2][rev_combs][745 + rev_spread];
int16_t rev_ap_buf[2][rev_allpasses][278 + rev_spread];
int rev_comb_idx[2][rev_combs];
int rev_ap_idx[2][rev_allpasses];
int32_t rev_comb_store[2][rev_combs];
const int32_t rev_damp_q15 = (int32_t)(0.4f * 32767);  // fixed damping: a little dark
bool rev_was_on = false;

// empty the reverb (used at start and when it's switched back on, so no old tail bursts out)
void synth_reverb_clear() {
  for (int c = 0; c < 2; c++) {
    for (int k = 0; k < rev_combs; k++) {
      for (int i = 0; i < 745 + rev_spread; i++) { rev_comb_buf[c][k][i] = 0; }
      rev_comb_idx[c][k] = 0;
      rev_comb_store[c][k] = 0;
    }
    for (int k = 0; k < rev_allpasses; k++) {
      for (int i = 0; i < 278 + rev_spread; i++) { rev_ap_buf[c][k][i] = 0; }
      rev_ap_idx[c][k] = 0;
    }
  }
}

void synth_voice_reset(SynthVoice& v, uint32_t seed) {
  v = SynthVoice();
  v.inc = synth_note_incs[48];
  v.wave = -1;
  v.noise_state = seed;
  for (int k = 0; k < 4; k++) { v.ss_phase[k] = 0x40000000u * k + 0x1357u * k; }  // spread start phases
}

void synth_init() {
  for (int n = 0; n < 128; n++) {
    double f = 440.0 * pow(2.0, (n - 69) / 12.0);
    synth_note_incs[n] = (uint32_t)(f / synth_sample_rate * 4294967296.0);
  }
  for (int i = 0; i < 1024; i++) {
    synth_sine[i] = (int16_t)(32767 * sin(6.283185307179586 * i / 1024.0));
  }
  synth_voice_reset(synth_voice, 0x1234567u);
  synth_voice.on_seen = synth_on_count;
  synth_voice.off_seen = synth_off_count;
  synth_voice_reset(synth_drone, 0x7654321u);
  synth_drone.on_seen = synth_drone_on_count;
  synth_drone.off_seen = synth_drone_off_count;
  for (int i = 0; i < dly_max_samples; i++) { dly_buf_l[i] = 0; dly_buf_r[i] = 0; }
  dly.wr = 0;
  dly.time_cur = 0;
  dly.lp_l = dly.lp_r = 0;
  dly.rev_phase = 0;
  dly.rev_a_start = dly.rev_b_start = 0;
  dly.rev_a_pos = dly.rev_b_pos = 0;
  synth_reverb_clear();
  rev_was_on = false;
  for (int k = 0; k < 3; k++) { drift_walk[k].val = drift_walk[k].target = drift_walk[k].timer = 0; }
}

static inline int32_t synth_clamp(int32_t x, int32_t lim) {
  return (x > lim) ? lim : (x < -lim) ? -lim : x;
}

// bitcrush: drop low bits, rounding toward zero (so silence stays exactly 0, no DC offset)
static inline int32_t synth_crush(int32_t x, int32_t mask) {
  return (x >= 0) ? (x & mask) : -((-x) & mask);
}

// Q15 multiply rounding toward zero: in feedback loops this lets tails decay all the way
// to silence (a plain >> rounds negative values down and leaves a faint endless ring)
static inline int32_t mul_q15_tz(int32_t a, int32_t b) { return (a * b) / 32768; }

// soft knee above ~0.75 full scale: 4:1 compression, then hard limit
static inline int32_t synth_soft_limit(int32_t x) {
  const int32_t knee = 24576;
  if (x > knee) { x = knee + ((x - knee) >> 2); }
  else if (x < -knee) { x = -knee + ((x + knee) >> 2); }
  return synth_clamp(x, 32767);
}

// sine lookup from a 32-bit phase
static inline int32_t sine32(uint32_t ph) { return synth_sine[ph >> 22]; }

// which model control the timbre drift moves (-1 = none)
int drift_timbre_param(int wave) {
  switch (wave) {
    case WAVE_FM2: case WAVE_FM3: case WAVE_FBFM: case WAVE_PD: return synth_model_param_b[wave];
    case WAVE_SUPERSAW: case WAVE_NOISE: return synth_model_param_a[wave];
    default: return -1;
  }
}

// per-block values shared by both voices
struct BlockShared {
  float p_cut, p_res, p_env, p_grit;
  float drift_cut_oct;     // cutoff offset in octaves
  float drift_timbre;      // offset added to the timbre control (0..1 units)
  float pitch_ratio;       // drift pitch
};

// render one voice (oscillator -> drive -> filter -> amp -> crush) into dry[]
// amp_start/amp_end: Q15-ish amplitude ramp for this block; env drives filter + pluck
static void __not_in_flash_func(voice_render)(SynthVoice& v, int wave, float env,
                                              int32_t amp_start, int32_t amp_end,
                                              const BlockShared& sh, int32_t* dry) {
  int pa = synth_model_param_a[wave];
  int pb = synth_model_param_b[wave];
  float p_a = (pa >= 0) ? synth_params[pa] / 127.0f : 0;
  float p_b = (pb >= 0) ? synth_params[pb] / 127.0f : 0;
  int dp = drift_timbre_param(wave);
  if (dp == pa) { p_a += sh.drift_timbre; if (p_a < 0) { p_a = 0; } if (p_a > 1) { p_a = 1; } }
  if (dp == pb) { p_b += sh.drift_timbre; if (p_b < 0) { p_b = 0; } if (p_b > 1) { p_b = 1; } }

  // -- filter coefficients (Chamberlin state-variable, Q14)
  float octaves = sh.p_cut * 7.0f + sh.p_env * 6.0f * env + sh.drift_cut_oct;
  float fc = 30.0f * powf(2.0f, octaves);
  float f = 2.0f * sinf(3.14159265f * fc / synth_sample_rate);
  if (f > 1.0f) { f = 1.0f; }  // keep the SVF stable (~sr/6)
  if (f < 0.001f) { f = 0.001f; }
  float q = 1.9f - sh.p_res * 1.84f;  // 1/Q: 1.9 (mellow) .. 0.06 (screamy)
  int32_t f14 = (int32_t)(f * 16384);
  int32_t q14 = (int32_t)(q * 16384);

  // -- grit: pre-filter drive + post bitcrush
  int32_t drive16 = 16 + (int32_t)(sh.p_grit * 112);   // 1x .. 8x  (Q4)
  int crush_bits = (int)(sh.p_grit * 10);              // drop 0..10 bits
  int32_t crush_mask = ~((1 << crush_bits) - 1);

  // -- model coefficients
  // "pluck": with Env amount up, the FM index / PD amount follows the envelope
  float envmix = 1.0f - 0.8f * sh.p_env * (1.0f - env);
  float finc = (float)v.inc * sh.pitch_ratio;
  uint32_t inc = (finc >= 4.29e9f) ? 4290000000u : (uint32_t)finc;
  uint32_t mod1_inc = inc, mod2_inc = inc;
  int32_t idx1_q12 = 0, idx2_q12 = 0, fb_q12 = 0;    // phase-mod depths, Q12 of a full cycle
  int32_t pd_knee = 32768, pd_s1_q8 = 256, pd_s2_q8 = 256, pd_reso_q8 = 256, pd_mix_q8 = 0;
  const float rad_to_q12 = 4096.0f / 6.2831853f;
  if (wave == WAVE_FM2 || wave == WAVE_FM3) {
    uint32_t r2 = fm_ratios_x2[fm_ratio_index(synth_params[pa])];
    mod1_inc = (uint32_t)(((uint64_t)inc * r2) >> 1);   // wraps at very high notes = more grit
    mod2_inc = mod1_inc * 2;                             // FM3: 2nd modulator an octave above the 1st
    float index = p_b * p_b * 10.0f * envmix;            // squared: finer control in the dark range
    idx1_q12 = (int32_t)(index * rad_to_q12);
    idx2_q12 = (int32_t)(index * 0.6f * rad_to_q12);
  } else if (wave == WAVE_FBFM) {
    fb_q12 = (int32_t)(p_a * 3.2f * rad_to_q12);
    idx1_q12 = (int32_t)((0.5f + p_b * p_b * 5.0f * envmix) * rad_to_q12);
  } else if (wave == WAVE_PD) {
    float d = 0.5f - 0.49f * p_b * envmix;               // knee: 0.5 = sine .. 0.01 = sharp
    pd_knee = (int32_t)(d * 65536);
    pd_s1_q8 = (int32_t)(0.5f / d * 256);
    pd_s2_q8 = (int32_t)(0.5f / (1.0f - d) * 256);
    pd_reso_q8 = (int32_t)((1.0f + p_a * 7.0f * envmix) * 256);
    pd_mix_q8 = (int32_t)(p_a * 256);
  }
  // supersaw: centre saw + 4 detuned side saws
  uint32_t ss_inc[4] = { inc, inc, inc, inc };
  int32_t ss_c_q15 = 32767, ss_s_q15 = 0;
  if (wave == WAVE_SUPERSAW) {
    float det = 0.002f + p_a * p_a * 0.03f;            // up to ~50 cents
    const float spread[4] = { -2.0f, -1.0f, 1.0f, 2.0f };
    for (int k = 0; k < 4; k++) { ss_inc[k] = (uint32_t)((float)inc * (1.0f + det * spread[k])); }
    float g = 1.0f / (1.0f + 2.0f * p_b);              // keep level roughly constant as sides come in
    ss_c_q15 = (int32_t)(32767 * g);
    ss_s_q15 = (int32_t)(32767 * 4.0f * p_b * g);
  }
  // noise: colour = lowpass, pitch = sample & hold rate (from ~white down to the note's frequency)
  int32_t noise_col_q14 = 16384;
  uint32_t noise_hold_inc = 0;   // 0 = new sample every sample (white)
  if (wave == WAVE_NOISE) {
    noise_col_q14 = (int32_t)((0.02f + 0.98f * p_a * p_a) * 16384);
    float hinc = (float)inc * powf(2.0f, (1.0f - p_b) * 10.0f);
    noise_hold_inc = (hinc >= 4.0e9f) ? 0 : (uint32_t)hinc;
  }

  uint32_t phase = v.phase;
  uint32_t sub_phase = v.sub_phase;
  uint32_t m1 = v.mod1_phase, m2 = v.mod2_phase;
  int32_t fb1 = v.fb1, fb2 = v.fb2;
  int32_t low = v.low, band = v.band;

  for (int i = 0; i < synth_block_size; i++) {
    // oscillator / model, about +/-32767 for classic waves, quieter for FM/PD/sine/tri
    int32_t s;
    switch (wave) {
      default:
      case WAVE_SAW: s = (int32_t)(phase >> 16) - 32768; break;
      case WAVE_SQUARE: s = (phase & 0x80000000u) ? 32767 : -32767; break;
      case WAVE_PULSE: s = (phase < 0x40000000u) ? 32767 : -32767; break;
      case WAVE_SAWSUB:
        s = (((int32_t)(phase >> 16) - 32768) >> 1) + ((sub_phase & 0x80000000u) ? 16383 : -16383);
        break;
      case WAVE_FM2: {
        int32_t mod = sine32(m1);
        s = sine32(phase + ((uint32_t)(mod * idx1_q12) << 5));
        s = (s * 5) >> 3;
        break; }
      case WAVE_FM3: {
        int32_t mod2 = sine32(m2);
        int32_t mod1 = sine32(m1 + ((uint32_t)(mod2 * idx2_q12) << 5));
        s = sine32(phase + ((uint32_t)(mod1 * idx1_q12) << 5));
        s = (s * 5) >> 3;
        break; }
      case WAVE_FBFM: {
        int32_t mod = sine32(m1 + ((uint32_t)(((fb1 + fb2) >> 1) * fb_q12) << 5));
        fb2 = fb1;
        fb1 = mod;
        s = sine32(phase + ((uint32_t)(mod * idx1_q12) << 5));
        s = (s * 5) >> 3;
        break; }
      case WAVE_PD: {
        int32_t p = phase >> 16;  // 0..65535
        // casio-style bent phase -> -cos
        int32_t pw = (p < pd_knee) ? ((p * pd_s1_q8) >> 8) : 32768 + (((p - pd_knee) * pd_s2_q8) >> 8);
        int32_t bent = -synth_sine[((pw >> 6) + 256) & 1023];
        // windowed resonant sine
        int32_t rp = ((p * pd_reso_q8) >> 8) & 0xffff;
        int32_t reso = (((65535 - p) >> 1) * synth_sine[rp >> 6]) >> 15;
        s = (((256 - pd_mix_q8) * bent + ((pd_mix_q8 * reso * 3) >> 1)) >> 8);
        s = (s * 17) >> 5;
        break; }
      case WAVE_SINE:  // same level as the FM models: stays clean for drones
        s = (sine32(phase) * 5) >> 3;
        break;
      case WAVE_TRI: {
        uint32_t p2 = (phase & 0x80000000u) ? ~(phase << 1) : (phase << 1);
        s = (((int32_t)(p2 >> 16) - 32768) * 5) >> 3;
        break; }
      case WAVE_SUPERSAW: {
        int32_t c = (int32_t)(phase >> 16) - 32768;
        int32_t sides = 0;
        for (int k = 0; k < 4; k++) {
          sides += (int32_t)(v.ss_phase[k] >> 16) - 32768;
          v.ss_phase[k] += ss_inc[k];
        }
        sides >>= 2;  // average of the 4 side saws
        s = ((c * ss_c_q15) >> 15) + ((sides * ss_s_q15) >> 15);
        break; }
      case WAVE_NOISE: {
        uint32_t hp = v.noise_hold_phase;
        v.noise_hold_phase += noise_hold_inc;
        if (noise_hold_inc == 0 || v.noise_hold_phase < hp) {  // time for a new random value
          uint32_t x = v.noise_state;
          x ^= x << 13; x ^= x >> 17; x ^= x << 5;  // xorshift32
          v.noise_state = x;
          v.noise_held = (int32_t)(x >> 16) - 32768;
        }
        v.noise_lp += ((v.noise_held - v.noise_lp) * noise_col_q14) >> 14;
        s = v.noise_lp;
        break; }
    }
    phase += inc;
    sub_phase += inc >> 1;
    m1 += mod1_inc;
    m2 += mod2_inc;

    // drive into hard clip
    s = synth_clamp((s * drive16) >> 4, 32767);

    // state-variable lowpass, run at half scale so Q14 math fits in 32 bits
    s >>= 1;
    low = synth_clamp(low + ((f14 * band) >> 14), 32767);
    int32_t high = synth_clamp(s - low - ((q14 * band) >> 14), 32767);
    band = synth_clamp(band + ((f14 * high) >> 14), 32767);

    // amp envelope, ramped across block
    int32_t amp = amp_start + ((amp_end - amp_start) * i) / synth_block_size;
    dry[i] = synth_crush(synth_clamp(((low << 1) * amp) >> 15, 32767), crush_mask);
  }

  v.phase = phase;
  v.sub_phase = sub_phase;
  v.mod1_phase = m1;
  v.mod2_phase = m2;
  v.fb1 = fb1;
  v.fb2 = fb2;
  v.low = low;
  v.band = band;
}

// render one block of stereo 16-bit samples
void __not_in_flash_func(synth_render_block)(int16_t* out_l, int16_t* out_r) {
  SynthVoice& v = synth_voice;
  SynthVoice& d = synth_drone;
  const float block_secs = (float)synth_block_size / synth_sample_rate;
  bool hold = (synth_params[SYN_DECAY] >= 127);  // HOLD: decay fully up

  // -- sequenced voice note events
  uint32_t onc = synth_on_count;
  if (onc != v.on_seen) {
    v.on_seen = onc;
    __sync_synchronize();
    v.note = synth_on_note;
    v.wave = synth_on_wave;
    v.inc = synth_note_incs[v.note];
    v.env_stage = ENV_ATTACK;  // retrigger from current level (no click)
    v.hold_sustain = false;
  }
  uint32_t offc = synth_off_count;
  if (offc != v.off_seen) {
    v.off_seen = offc;
    __sync_synchronize();
    if (synth_off_note == v.note && v.env_stage != ENV_IDLE) {
      if (hold && synth_off_gated) {
        v.hold_sustain = true;  // HOLD: keep sounding until the next note (or until stop)
      } else {
        v.env_stage = ENV_RELEASE;
      }
    }
  }
  if (v.hold_sustain && (!synth_seq_playing || !hold)) {  // stopped, or HOLD turned off
    v.hold_sustain = false;
    v.env_stage = ENV_RELEASE;
  }

  // -- drone voice events
  uint32_t donc = synth_drone_on_count;
  if (donc != d.on_seen) {
    d.on_seen = donc;
    __sync_synchronize();
    d.note = synth_drone_note;
    d.wave = synth_drone_wave;
    d.inc = synth_note_incs[d.note];
    d.env_stage = ENV_ATTACK;
  }
  uint32_t doffc = synth_drone_off_count;
  if (doffc != d.off_seen) {
    d.off_seen = doffc;
    if (d.env_stage != ENV_IDLE) { d.env_stage = ENV_RELEASE; }
  }

  // -- envelopes, advanced once per block
  float p_atk = synth_params[SYN_ATTACK] / 127.0f;
  float p_dcy = synth_params[SYN_DECAY] / 127.0f;
  float env_start = v.env;
  if (v.env_stage == ENV_ATTACK) {
    float attack_secs = 0.001f + p_atk * p_atk * 2.0f;  // 1ms - 2s
    v.env += block_secs / attack_secs;
    if (v.env >= 1.0f) { v.env = 1.0f; v.env_stage = ENV_DECAY; }
  } else if (v.env_stage == ENV_DECAY) {
    if (!hold) {
      float decay_secs = 0.02f + p_dcy * p_dcy * 4.0f;    // 20ms - 4s
      v.env *= expf(-block_secs * 4.0f / decay_secs);
    }
  } else if (v.env_stage == ENV_RELEASE) {
    v.env *= expf(-block_secs / (hold ? 0.08f : 0.006f));  // HOLD notes fade a little softer
  }
  if (v.env_stage >= ENV_DECAY && v.env < 0.0005f) {
    v.env = 0;
    v.env_stage = ENV_IDLE;
  }
  (void)env_start;
  // drone: slow fade in, sustain, slow fade out
  if (d.env_stage == ENV_ATTACK) {
    d.env += block_secs / 2.5f;
    if (d.env >= 1.0f) { d.env = 1.0f; d.env_stage = ENV_DECAY; }  // DECAY = sustain for the drone
  } else if (d.env_stage == ENV_RELEASE) {
    d.env *= expf(-block_secs / 0.9f);
    if (d.env < 0.0005f) { d.env = 0; d.env_stage = ENV_IDLE; }
  }

  // -- drift: three slow smoothed random walks
  float rate = synth_params[SYN_DRIFT_RATE] / 127.0f;
  float period = 30.0f * powf(0.01f, rate);   // 30 s .. 0.3 s between new targets
  float slew = block_secs / (period * 0.5f);
  if (slew > 1.0f) { slew = 1.0f; }
  for (int k = 0; k < 3; k++) {
    DriftWalk& w = drift_walk[k];
    w.timer -= block_secs;
    if (w.timer <= 0) {
      w.target = drift_rand();
      w.timer = period * (0.6f + 0.4f * (drift_rand() + 1.0f));  // a little irregular
    }
    w.val += (w.target - w.val) * slew;
  }
  float depth = synth_params[SYN_DRIFT_DEPTH] / 127.0f;
  float pitch_amt = synth_params[SYN_DRIFT_PITCH] / 127.0f;
  BlockShared sh;
  sh.p_cut = synth_params[SYN_CUTOFF] / 127.0f;
  sh.p_res = synth_params[SYN_RESO] / 127.0f;
  sh.p_env = synth_params[SYN_ENVAMT] / 127.0f;
  sh.p_grit = synth_params[SYN_GRIT] / 127.0f;
  sh.drift_cut_oct = drift_walk[0].val * depth * 2.5f;
  sh.drift_timbre = drift_walk[1].val * depth * 0.35f;
  sh.pitch_ratio = powf(2.0f, drift_walk[2].val * pitch_amt * 40.0f / 1200.0f);  // up to +-40 cents

  // -- render the voices
  int32_t dry[synth_block_size];
  int32_t amp_end = (int32_t)(v.env * 26000);  // leave headroom for resonance
  if (v.env_stage != ENV_IDLE || v.amp_last != 0) {
    int wave = (v.wave >= 0) ? v.wave : synth_params[SYN_WAVE];
    voice_render(v, wave, v.env, v.amp_last, amp_end, sh, dry);
  } else {
    for (int i = 0; i < synth_block_size; i++) { dry[i] = 0; }
  }
  v.amp_last = amp_end;

  float drone_level = synth_params[SYN_DRONE_LEVEL] / 127.0f;
  int32_t d_amp_end = (int32_t)(d.env * 26000 * drone_level);
  if (d.env_stage != ENV_IDLE || d.amp_last != 0) {
    int32_t drone_dry[synth_block_size];
    int dwave = (d.wave >= 0) ? d.wave : synth_params[SYN_WAVE];
    voice_render(d, dwave, d.env, d.amp_last, d_amp_end, sh, drone_dry);
    for (int i = 0; i < synth_block_size; i++) { dry[i] = synth_clamp(dry[i] + drone_dry[i], 32767); }
  }
  d.amp_last = d_amp_end;

  // -- delay coefficients
  float dly_target = dly_time_quarters[synth_params[SYN_DLY_TIME]] * (60.0f / synth_bpm) * synth_sample_rate;
  if (dly_target > dly_max_samples - 1) { dly_target = dly_max_samples - 1; }
  if (dly_target < 1) { dly_target = 1; }
  float dslew = dly_target - dly.time_cur;  // slew = short tape-like warble on tempo/time change
  const float max_slew = synth_block_size * 0.25f;
  if (dslew > max_slew) { dslew = max_slew; }
  if (dslew < -max_slew) { dslew = -max_slew; }
  if (dly.time_cur == 0) { dslew = dly_target; }  // first block: jump
  dly.time_cur += dslew;
  int dly_samples = (int)dly.time_cur;
  int32_t dly_fbk_q15 = (int32_t)(synth_params[SYN_DLY_FBK] / 127.0f * 0.95f * 32767);
  int dly_mix = (synth_dly_mix_override >= 0) ? synth_dly_mix_override : synth_params[SYN_DLY_MIX];
  int32_t dly_mix_q15 = (int32_t)(dly_mix / 127.0f * 32767);
  float tone = synth_params[SYN_DLY_TONE] / 127.0f;
  float tone_fc = 300.0f * powf(2.0f, tone * 5.2f);   // 300 Hz .. ~11 kHz
  int32_t dly_tone_q14 = (int32_t)((1.0f - expf(-6.2831853f * tone_fc / synth_sample_rate)) * 16384);
  float dg = synth_params[SYN_DLY_GRIT] / 127.0f;
  int32_t dly_drive16 = 16 + (int32_t)(dg * 32);      // 1x .. 3x per pass, compounding
  int dly_crush = (int)(dg * 7);
  int32_t dly_crush_mask = ~((1 << dly_crush) - 1);
  int dmode = synth_dly_mode;
  bool freeze = (dmode == DLY_MODE_FRZ || dmode == DLY_MODE_FRZ_REV);
  bool reverse = (dmode == DLY_MODE_REV || dmode == DLY_MODE_FRZ_REV);
  uint32_t rev_inc = (uint32_t)(4294967296.0 / dly_samples);  // one chunk = one delay time

  // -- reverb coefficients
  float rsize = synth_params[SYN_REV_SIZE] / 127.0f;
  int32_t rev_fb_q15 = (int32_t)((0.70f + 0.26f * rsize) * 32767);  // room size (max 0.96: long, but never endless)
  float rmix = synth_params[SYN_REV_MIX] / 127.0f;
  int32_t rev_mix_q15 = (int32_t)(rmix * 32767);
  bool rev_on = (rev_mix_q15 > 0);  // Mix 0 = reverb bypassed (not computed at all)
  if (rev_on && !rev_was_on) { synth_reverb_clear(); }  // start clean, no stale tail
  rev_was_on = rev_on;
  const int32_t damp1 = rev_damp_q15, damp2 = 32767 - rev_damp_q15;

  float vol = synth_params[SYN_VOLUME] / 127.0f;
  int32_t vol_q15 = (int32_t)(vol * vol * 32767);  // squared: natural-feeling volume taper

  int wr = dly.wr;
  int32_t lp_l = dly.lp_l, lp_r = dly.lp_r;

  for (int i = 0; i < synth_block_size; i++) {
    int32_t dr = dry[i];

    // ping-pong delay: dry -> L line, L -> R line, R -> L line
    int rd = wr - dly_samples;
    if (rd < 0) { rd += dly_max_samples; }
    int32_t fwd_l = dly_buf_l[rd];
    int32_t fwd_r = dly_buf_r[rd];
    int32_t tap_l = fwd_l, tap_r = fwd_r;
    if (reverse) {
      // two heads read backwards from where their chunk started; each restarts at the newest audio
      uint32_t old_ph = dly.rev_phase;
      dly.rev_phase += rev_inc;
      if (dly.rev_phase < old_ph) { dly.rev_a_start = wr; dly.rev_a_pos = 0; }       // head A wraps
      if ((dly.rev_phase ^ 0x80000000u) < (old_ph ^ 0x80000000u)) {                  // head B wraps
        dly.rev_b_start = wr; dly.rev_b_pos = 0;
      }
      int ia = dly.rev_a_start - dly.rev_a_pos;
      int ib = dly.rev_b_start - dly.rev_b_pos;
      if (ia < 0) { ia += dly_max_samples; }
      if (ib < 0) { ib += dly_max_samples; }
      if (dly.rev_a_pos < dly_max_samples - 1) { dly.rev_a_pos++; }
      if (dly.rev_b_pos < dly_max_samples - 1) { dly.rev_b_pos++; }
      int32_t sn = synth_sine[dly.rev_phase >> 23];  // sin(pi * phase): 0 at head A's chunk edges
      int32_t wa = (sn * sn) >> 15;                  // sin^2
      int32_t wb = 32767 - wa;                       // cos^2: 0 at head B's chunk edges
      tap_l = ((dly_buf_l[ia] * wa) >> 15) + ((dly_buf_l[ib] * wb) >> 15);
      tap_r = ((dly_buf_r[ia] * wa) >> 15) + ((dly_buf_r[ib] * wb) >> 15);
    }
    if (freeze) {
      // freeze: input closed, loop recirculates unchanged (no feedback loss, tone or grit);
      // always recirculated forwards so the loop stays intact, reverse only changes what you hear
      dly_buf_l[wr] = (int16_t)fwd_r;
      dly_buf_r[wr] = (int16_t)fwd_l;
      lp_l = fwd_r;  // keep filters in step for a smooth unfreeze
      lp_r = fwd_l;
    } else {
      int32_t in_l = synth_clamp(dr + mul_q15_tz(tap_r, dly_fbk_q15), 32767);
      int32_t in_r = mul_q15_tz(tap_l, dly_fbk_q15);
      lp_l += ((in_l - lp_l) * dly_tone_q14) >> 14;   // tone: darker each repeat
      lp_r += ((in_r - lp_r) * dly_tone_q14) >> 14;
      int32_t w_l = synth_crush(synth_clamp((lp_l * dly_drive16) >> 4, 32767), dly_crush_mask);  // grit: dirtier each repeat
      int32_t w_r = synth_crush(synth_clamp((lp_r * dly_drive16) >> 4, 32767), dly_crush_mask);
      dly_buf_l[wr] = (int16_t)w_l;
      dly_buf_r[wr] = (int16_t)w_r;
    }
    if (++wr >= dly_max_samples) { wr = 0; }

    int32_t mix_l = synth_clamp(dr + ((tap_l * dly_mix_q15) >> 15), 32767);
    int32_t mix_r = synth_clamp(dr + ((tap_r * dly_mix_q15) >> 15), 32767);

    // reverb: mono in (from dry + delay), stereo out
    if (rev_on) {
      int32_t rin = (mix_l + mix_r) >> 4;  // headroom for the comb sums
      int32_t wet[2];
      for (int c = 0; c < 2; c++) {
        int32_t acc = 0;
        for (int k = 0; k < rev_combs; k++) {
          int len = rev_comb_len[k] + c * rev_spread;
          int idx = rev_comb_idx[c][k];
          int32_t out = rev_comb_buf[c][k][idx];
          int32_t st = mul_q15_tz(out, damp2) + mul_q15_tz(rev_comb_store[c][k], damp1);  // damping lowpass
          rev_comb_store[c][k] = st;
          rev_comb_buf[c][k][idx] = (int16_t)synth_clamp(rin + mul_q15_tz(st, rev_fb_q15), 32767);
          if (++idx >= len) { idx = 0; }
          rev_comb_idx[c][k] = idx;
          acc += out;
        }
        for (int k = 0; k < rev_allpasses; k++) {
          int len = rev_ap_len[k] + c * rev_spread;
          int idx = rev_ap_idx[c][k];
          int32_t bufout = rev_ap_buf[c][k][idx];
          rev_ap_buf[c][k][idx] = (int16_t)synth_clamp(acc + bufout / 2, 32767);
          acc = bufout - acc;
          if (++idx >= len) { idx = 0; }
          rev_ap_idx[c][k] = idx;
        }
        wet[c] = acc;
      }
      mix_l += (wet[0] * rev_mix_q15) >> 15;
      mix_r += (wet[1] * rev_mix_q15) >> 15;
    }

    // master: soft limiter (stacked voices + delay + reverb compress instead of hard-clipping), then volume
    mix_l = synth_soft_limit(mix_l);
    mix_r = synth_soft_limit(mix_r);
    out_l[i] = (int16_t)((mix_l * vol_q15) >> 15);
    out_r[i] = (int16_t)((mix_r * vol_q15) >> 15);
  }

  dly.wr = wr;
  dly.lp_l = lp_l;
  dly.lp_r = lp_r;
}
