#include "creator_hud.h"
#include <string.h>

void creator_prompter_init(creator_prompter_t *p) {
    if (!p) return;
    memset(p, 0, sizeof(*p));
    p->speed_px_per_sec = 28;
    p->rec_linked = true;
}

int creator_prompter_load_text(creator_prompter_t *p, const char *utf8_buf) {
    if (!p || !utf8_buf) return -1;
    p->slide_count = 0;
    p->current_slide = 0;
    p->scroll_offset_px = 0;

    const char *cur = utf8_buf;
    while (*cur != '\0' && p->slide_count < PROMPTER_MAX_SLIDES) {
        while (*cur == '\r' || *cur == '\n' || *cur == ' ') cur++;
        if (*cur == '\0') break;
        /* Skip comment lines starting with '#' */
        if (*cur == '#') {
            while (*cur != '\0' && *cur != '\n') cur++;
            continue;
        }
        const char *sep = strstr(cur, "---");
        size_t len = sep ? (size_t)(sep - cur) : strlen(cur);
        while (len > 0 && (cur[len - 1] == '\r' || cur[len - 1] == '\n' || cur[len - 1] == ' ')) {
            len--;
        }
        if (len > 0) {
            size_t copy_len = len < (PROMPTER_SLIDE_TEXT_MAX - 1) ? len : (PROMPTER_SLIDE_TEXT_MAX - 1);
            memcpy(p->slides[p->slide_count], cur, copy_len);
            p->slides[p->slide_count][copy_len] = '\0';
            p->slide_count++;
        }
        if (!sep) break;
        cur = sep + 3;
    }
    return (int)p->slide_count;
}

void creator_prompter_on_rec_change(creator_prompter_t *p, bool recording) {
    if (!p) return;
    p->rec_running = recording;
    if (p->rec_linked && recording && p->slide_count > 0) {
        p->active = true;
    }
}

void creator_prompter_on_zoom_rocker(creator_prompter_t *p, int8_t dir, bool long_press) {
    if (!p || dir == 0) return;
    if (long_press) {
        /* Long press W/T adjusts auto-scroll speed [8..90 px/s] */
        int next_spd = (int)p->speed_px_per_sec + (dir > 0 ? 6 : -6);
        if (next_spd < 8) next_spd = 8;
        if (next_spd > 90) next_spd = 90;
        p->speed_px_per_sec = (uint16_t)next_spd;
    } else if (p->slide_count > 0) {
        /* Tap W/T jumps to next/previous cue slide immediately */
        if (dir > 0 && p->current_slide + 1 < p->slide_count) {
            p->current_slide++;
            p->scroll_offset_px = 0;
        } else if (dir < 0 && p->current_slide > 0) {
            p->current_slide--;
            p->scroll_offset_px = 0;
        }
    }
}

bool creator_prompter_tick(creator_prompter_t *p, uint64_t now_ms) {
    if (!p || !p->active || p->slide_count == 0) return false;
    if (p->rec_linked && !p->rec_running) {
        p->last_tick_ms = now_ms;
        return false;
    }
    if (p->last_tick_ms == 0 || now_ms <= p->last_tick_ms) {
        p->last_tick_ms = now_ms;
        return false;
    }
    uint64_t dt_ms = now_ms - p->last_tick_ms;
    p->last_tick_ms = now_ms;
    int32_t delta = (int32_t)((dt_ms * (uint64_t)p->speed_px_per_sec) / 1000u);
    if (delta <= 0) return false;

    p->scroll_offset_px += delta;
    /* Auto-advance to next slide every 120px of scroll */
    if (p->scroll_offset_px >= 120) {
        p->scroll_offset_px = 0;
        if (p->current_slide + 1 < p->slide_count) {
            p->current_slide++;
        } else {
            p->active = false;
        }
    }
    return true;
}

creator_rect_t creator_prompter_get_hud_rect(const creator_prompter_t *p) {
    /* Top edge strip directly under lens axis (640x134) */
    creator_rect_t base = { 0, 0, CREATOR_LCD_W, 134 };
    return creator_rect_apply_rot180(base, p ? p->rot180 : false);
}
