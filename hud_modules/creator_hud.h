/*
 * ZVE10-CreatorOS — Clean-Room Portable C99 HUD Modules (640x480 RGBA4444)
 * License: Apache-2.0
 *
 * Portable layout, state-machine, and coordinate-transform logic designed for
 * 640x480 transparent camera overlays with 180-degree flip-screen (rot180) support.
 * Zero proprietary symbols, zero hardware flash access.
 */

#ifndef ZVE10_CREATOR_HUD_H
#define ZVE10_CREATOR_HUD_H

#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
extern "C" {
#endif

#define CREATOR_LCD_W 640
#define CREATOR_LCD_H 480

/* Sony RGBA4444 aligned 16-level palette tokens (0x00, 0x11, ..., 0xFF) */
#define CREATOR_COL_BG_DARK   0x00000088u /* ~53% translucent dark film */
#define CREATOR_COL_AMBER     0xFFAA00EEu /* High-contrast amber accent */
#define CREATOR_COL_WHITE     0xFFFFFFFFu /* Crisp primary cue text */
#define CREATOR_COL_GREEN     0x33DD66FFu /* Level-aligned indicator */
#define CREATOR_COL_RED       0xFF3333FFu /* REC tally & clipping alert */

typedef struct {
    int16_t x;
    int16_t y;
    int16_t w;
    int16_t h;
} creator_rect_t;

/* Mirror-safe rot180 flip-screen rectangle transform */
static inline creator_rect_t creator_rect_apply_rot180(creator_rect_t r, bool rot180) {
    if (!rot180) {
        return r;
    }
    creator_rect_t out;
    out.x = (int16_t)(CREATOR_LCD_W - (r.x + r.w));
    out.y = (int16_t)(CREATOR_LCD_H - (r.y + r.h));
    out.w = r.w;
    out.h = r.h;
    return out;
}

/* Quantize 8-bit channel to RGBA4444 4-bit grid (0x00, 0x11, ..., 0xFF) */
static inline uint8_t creator_quantize_rgba4444(uint8_t v) {
    uint8_t nibble = (uint8_t)(((uint16_t)v + 8u) / 17u);
    if (nibble > 15u) nibble = 15u;
    return (uint8_t)(nibble * 17u);
}

/* --- 1. Flip-Screen Teleprompter HUD (overlay_prompter.c) --- */
#define PROMPTER_MAX_SLIDES 64
#define PROMPTER_SLIDE_TEXT_MAX 192

typedef struct {
    char slides[PROMPTER_MAX_SLIDES][PROMPTER_SLIDE_TEXT_MAX];
    uint16_t slide_count;
    uint16_t current_slide;
    int32_t scroll_offset_px;
    uint16_t speed_px_per_sec; /* Adjustable via W/T zoom rocker [8..90] */
    bool active;
    bool rec_linked;
    bool rec_running;
    bool rot180;
    uint64_t last_tick_ms;
} creator_prompter_t;

void creator_prompter_init(creator_prompter_t *p);
int  creator_prompter_load_text(creator_prompter_t *p, const char *utf8_buf);
void creator_prompter_on_rec_change(creator_prompter_t *p, bool recording);
void creator_prompter_on_zoom_rocker(creator_prompter_t *p, int8_t dir, bool long_press);
bool creator_prompter_tick(creator_prompter_t *p, uint64_t now_ms);
creator_rect_t creator_prompter_get_hud_rect(const creator_prompter_t *p);

/* --- 2. Simultaneous Dual Histogram + Electronic Level HUD (overlay_level_hist.c) --- */
#define CREATOR_HIST_BINS 32

typedef struct {
    uint8_t bins[CREATOR_HIST_BINS]; /* Normalized 0..100 */
    int16_t roll_decideg;            /* Roll angle in 0.1 deg units (-450..+450) */
    int16_t pitch_decideg;           /* Pitch angle in 0.1 deg units (-450..+450) */
    bool highlight_clip;
    bool shadow_clip;
    bool is_level;
    bool enabled;
} creator_dual_hud_t;

void creator_dual_hud_init(creator_dual_hud_t *h);
void creator_dual_hud_update_hist(creator_dual_hud_t *h, const uint8_t luma_bins[CREATOR_HIST_BINS]);
void creator_dual_hud_update_level(creator_dual_hud_t *h, int16_t roll_decideg, int16_t pitch_decideg);
void creator_dual_hud_get_rects(bool rot180, creator_rect_t *out_hist, creator_rect_t *out_level);

/* --- 3. 9:16 Social Safe-Zone & Creator Scene Preset HUD (overlay_safezone.c) --- */
typedef enum {
    CREATOR_SAFEZONE_OFF = 0,
    CREATOR_SAFEZONE_DOUYIN_9X16 = 1,
    CREATOR_SAFEZONE_XHS_9X16 = 2,
    CREATOR_SAFEZONE_XHS_3X4 = 3,
    CREATOR_SAFEZONE_SCOPE_239 = 4
} creator_safezone_mode_t;

typedef enum {
    CREATOR_PRESET_VLOG = 0,
    CREATOR_PRESET_STREET_FILM = 1,
    CREATOR_PRESET_PORTRAIT = 2
} creator_preset_t;

typedef struct {
    creator_safezone_mode_t mode;
    creator_preset_t preset;
    creator_rect_t crop_frame;
    creator_rect_t deadzone_right;
    creator_rect_t deadzone_bottom;
    bool has_right_deadzone;
    bool has_bottom_deadzone;
} creator_safezone_layout_t;

void creator_safezone_compute(creator_safezone_mode_t mode, bool rot180, creator_safezone_layout_t *out);
void creator_apply_scene_preset(
    creator_preset_t preset,
    creator_prompter_t *prompter,
    creator_dual_hud_t *dual_hud,
    creator_safezone_mode_t *out_safezone
);

/* --- 4. Super-Burst & Thermal/Read-Only Safety Guard (overlay_burst_safety.c) --- */
#define CREATOR_BURST_MAX_SAFE_FRAMES 32u

typedef struct {
    uint16_t frames_captured;
    uint16_t max_safe_frames;
    int16_t temp_deci_c;           /* Sensor/board temp in 0.1 C (e.g. 425 = 42.5 C) */
    int16_t thermal_cutoff_deci_c; /* Safe auto-stop threshold */
    bool readonly_lock;            /* Enforces non-destructive read-only safety */
    bool active;
    bool thermal_throttled;
    bool buffer_full;
} creator_burst_guard_t;

void creator_burst_guard_init(creator_burst_guard_t *g);
bool creator_burst_guard_can_capture(const creator_burst_guard_t *g);
bool creator_burst_guard_record_frame(creator_burst_guard_t *g, int16_t temp_deci_c);
creator_rect_t creator_burst_guard_get_badge_rect(bool rot180);

/* --- 5. Timelapse Intervalometer & 3-Step HDR Bracket Guard (overlay_timelapse_hdr.c) --- */
typedef struct {
    uint16_t interval_sec;
    uint16_t total_shots;
    uint16_t shots_taken;
    uint16_t elapsed_sec;
    bool hdr_bracket_mode;
    int8_t hdr_step_ev;      /* Cycles -2, 0, +2 EV when hdr_bracket_mode is true */
    uint8_t min_battery_pct; /* Safe low-battery auto-halt threshold */
    bool running;
    bool halted_safety;
} creator_timelapse_hdr_t;

void creator_timelapse_hdr_init(
    creator_timelapse_hdr_t *s,
    uint16_t interval_sec,
    uint16_t total_shots,
    bool hdr_bracket_mode
);
bool creator_timelapse_hdr_tick(
    creator_timelapse_hdr_t *s,
    uint16_t delta_sec,
    uint8_t battery_pct,
    int16_t temp_deci_c
);
creator_rect_t creator_timelapse_hdr_get_rect(bool rot180);

#ifdef __cplusplus
}
#endif

#endif /* ZVE10_CREATOR_HUD_H */
