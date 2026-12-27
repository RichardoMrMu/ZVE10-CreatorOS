/*
 * ZVE10-CreatorOS v4.0 — Clean-Room Portable C99 Timelapse & HDR Bracket Guard
 * License: Apache-2.0
 *
 * Intervalometer countdown state machine + 3-step HDR bracket (-2 / 0 / +2 EV)
 * tracker with thermal/low-battery auto-halt and rot180 flip-screen HUD rect.
 */

#include "creator_hud.h"

void creator_timelapse_hdr_init(
    creator_timelapse_hdr_t *s,
    uint16_t interval_sec,
    uint16_t total_shots,
    bool hdr_bracket_mode
) {
    if (!s) return;
    s->interval_sec = interval_sec < 1u ? 1u : interval_sec;
    s->total_shots = total_shots < 1u ? 1u : total_shots;
    s->shots_taken = 0u;
    s->elapsed_sec = 0u;
    s->hdr_bracket_mode = hdr_bracket_mode;
    s->hdr_step_ev = hdr_bracket_mode ? -2 : 0;
    s->min_battery_pct = 15u;
    s->running = false;
    s->halted_safety = false;
}

bool creator_timelapse_hdr_tick(
    creator_timelapse_hdr_t *s,
    uint16_t delta_sec,
    uint8_t battery_pct,
    int16_t temp_deci_c
) {
    if (!s || !s->running || s->halted_safety) {
        return false;
    }
    /* Safe power & thermal cutoff prevents corrupted final MP4/JPG writes */
    if (battery_pct < s->min_battery_pct || temp_deci_c >= 520) {
        s->halted_safety = true;
        s->running = false;
        return false;
    }
    if (s->shots_taken >= s->total_shots) {
        s->running = false;
        return false;
    }
    s->elapsed_sec = (uint16_t)(s->elapsed_sec + delta_sec);
    if (s->elapsed_sec >= s->interval_sec) {
        s->elapsed_sec = 0u;
        s->shots_taken++;
        if (s->hdr_bracket_mode) {
            /* Cycle -2 EV -> 0 EV -> +2 EV -> -2 EV */
            if (s->hdr_step_ev < 0) {
                s->hdr_step_ev = 0;
            } else if (s->hdr_step_ev == 0) {
                s->hdr_step_ev = 2;
            } else {
                s->hdr_step_ev = -2;
            }
        }
        if (s->shots_taken >= s->total_shots) {
            s->running = false;
        }
        return true; /* Trigger shutter cleanly */
    }
    return false;
}

creator_rect_t creator_timelapse_hdr_get_rect(bool rot180) {
    creator_rect_t r;
    r.x = 430;
    r.y = 14;
    r.w = 196;
    r.h = 44;
    return creator_rect_apply_rot180(r, rot180);
}
