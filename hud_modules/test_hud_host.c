#include "creator_hud.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static int rects_overlap(creator_rect_t a, creator_rect_t b) {
    return !(a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y);
}

int main(void) {
    /* 1. RGBA4444 quantization check */
    assert(creator_quantize_rgba4444(0) == 0x00);
    assert(creator_quantize_rgba4444(255) == 0xFF);
    assert(creator_quantize_rgba4444(136) == 0x88);

    /* 2. Teleprompter script load, REC link, W/T rocker & auto-advance */
    creator_prompter_t p;
    creator_prompter_init(&p);
    const char *script = "# TITLE: Demo\nLine One\n---\nLine Two\n---\nLine Three\n";
    int n = creator_prompter_load_text(&p, script);
    assert(n == 3);
    assert(strcmp(p.slides[0], "Line One") == 0);
    assert(strcmp(p.slides[1], "Line Two") == 0);

    /* REC link activates prompter */
    creator_prompter_on_rec_change(&p, true);
    assert(p.active == true);
    assert(creator_prompter_tick(&p, 1000) == false); /* sets baseline */
    assert(creator_prompter_tick(&p, 2000) == true);  /* advances 28px */
    assert(p.scroll_offset_px == 28);

    /* Long-press zoom rocker increases speed; tap advances slide */
    creator_prompter_on_zoom_rocker(&p, +1, true);
    assert(p.speed_px_per_sec == 34);
    creator_prompter_on_zoom_rocker(&p, +1, false);
    assert(p.current_slide == 1);
    assert(p.scroll_offset_px == 0);

    /* rot180 flip puts prompter on bottom edge of physical panel (top when flipped) */
    p.rot180 = true;
    creator_rect_t pr = creator_prompter_get_hud_rect(&p);
    assert(pr.y == CREATOR_LCD_H - 134);

    /* 3. Simultaneous Dual Histogram + Electronic Level HUD never overlaps 9:16 crop */
    creator_dual_hud_t dh;
    creator_dual_hud_init(&dh);
    uint8_t bins[CREATOR_HIST_BINS] = {0};
    bins[31] = 92;
    creator_dual_hud_update_hist(&dh, bins);
    assert(dh.highlight_clip == true);
    assert(dh.shadow_clip == false);

    creator_dual_hud_update_level(&dh, 5, -10);
    assert(dh.is_level == true);
    creator_dual_hud_update_level(&dh, 25, 0);
    assert(dh.is_level == false);

    creator_rect_t hr, lr;
    creator_dual_hud_get_rects(false, &hr, &lr);
    creator_safezone_layout_t sz;
    creator_safezone_compute(CREATOR_SAFEZONE_DOUYIN_9X16, false, &sz);
    assert(!rects_overlap(hr, sz.crop_frame));
    assert(!rects_overlap(lr, sz.crop_frame));
    assert(!rects_overlap(hr, lr));
    assert(sz.has_right_deadzone && sz.has_bottom_deadzone);

    /* 4. Creator scene preset wiring */
    creator_safezone_mode_t mode = CREATOR_SAFEZONE_OFF;
    creator_apply_scene_preset(CREATOR_PRESET_VLOG, &p, &dh, &mode);
    assert(mode == CREATOR_SAFEZONE_DOUYIN_9X16);
    assert(p.active && p.rot180 && dh.enabled);

    /* 5. Super-Burst & Thermal/Read-Only Safety Guard */
    creator_burst_guard_t bg;
    creator_burst_guard_init(&bg);
    assert(bg.readonly_lock == true);
    assert(creator_burst_guard_can_capture(&bg) == false);
    bg.active = true;
    bg.max_safe_frames = 3;
    assert(creator_burst_guard_can_capture(&bg) == true);
    assert(creator_burst_guard_record_frame(&bg, 410) == true);
    assert(bg.frames_captured == 1);
    /* Thermal cutoff halts burst safely before overheating */
    assert(creator_burst_guard_record_frame(&bg, 530) == false);
    assert(bg.thermal_throttled == true);
    assert(bg.active == false);
    creator_rect_t badge_flip = creator_burst_guard_get_badge_rect(true);
    assert(badge_flip.x == CREATOR_LCD_W - (14 + 196));

    /* 6. Timelapse Intervalometer & 3-Step HDR Bracket Safety Guard */
    creator_timelapse_hdr_t th;
    creator_timelapse_hdr_init(&th, 5, 3, true);
    th.running = true;
    assert(th.hdr_step_ev == -2);
    assert(creator_timelapse_hdr_tick(&th, 3, 80, 380) == false);
    assert(creator_timelapse_hdr_tick(&th, 2, 80, 380) == true);  /* shot 1 (-2EV -> 0EV) */
    assert(th.shots_taken == 1 && th.hdr_step_ev == 0);
    assert(creator_timelapse_hdr_tick(&th, 5, 80, 380) == true);  /* shot 2 (0EV -> +2EV) */
    assert(th.shots_taken == 2 && th.hdr_step_ev == 2);
    /* Low battery cleanly halts before corrupting the card */
    assert(creator_timelapse_hdr_tick(&th, 5, 10, 380) == false);
    assert(th.halted_safety == true && th.running == false);
    creator_rect_t tl_flip = creator_timelapse_hdr_get_rect(true);
    assert(tl_flip.x == CREATOR_LCD_W - (430 + 196));

    printf("test_hud_host: ALL C99 HUD INVARIANTS PASSED!\n");
    return 0;
}
