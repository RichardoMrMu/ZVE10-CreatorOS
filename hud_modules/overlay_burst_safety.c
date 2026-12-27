/*
 * ZVE10-CreatorOS — Portable C99 Super-Burst & Thermal/Read-Only Safety Guard
 * License: Apache-2.0
 */

#include "creator_hud.h"

void creator_burst_guard_init(creator_burst_guard_t *g) {
    if (!g) {
        return;
    }
    g->frames_captured = 0u;
    g->max_safe_frames = CREATOR_BURST_MAX_SAFE_FRAMES;
    g->temp_deci_c = 350; /* 35.0 C nominal */
    g->thermal_cutoff_deci_c = 520; /* 52.0 C safe stop */
    g->readonly_lock = true;
    g->active = false;
    g->thermal_throttled = false;
    g->buffer_full = false;
}

bool creator_burst_guard_can_capture(const creator_burst_guard_t *g) {
    if (!g || !g->active) {
        return false;
    }
    if (g->temp_deci_c >= g->thermal_cutoff_deci_c) {
        return false;
    }
    if (g->frames_captured >= g->max_safe_frames) {
        return false;
    }
    return true;
}

bool creator_burst_guard_record_frame(creator_burst_guard_t *g, int16_t temp_deci_c) {
    if (!g) {
        return false;
    }
    g->temp_deci_c = temp_deci_c;
    if (temp_deci_c >= g->thermal_cutoff_deci_c) {
        g->thermal_throttled = true;
        g->active = false;
        return false;
    }
    if (!g->active || g->frames_captured >= g->max_safe_frames) {
        g->buffer_full = (g->frames_captured >= g->max_safe_frames);
        g->active = false;
        return false;
    }
    g->frames_captured++;
    if (g->frames_captured >= g->max_safe_frames) {
        g->buffer_full = true;
        g->active = false;
    }
    return true;
}

creator_rect_t creator_burst_guard_get_badge_rect(bool rot180) {
    creator_rect_t r = { 14, 14, 196, 30 };
    return creator_rect_apply_rot180(r, rot180);
}
