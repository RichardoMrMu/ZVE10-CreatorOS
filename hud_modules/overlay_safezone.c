#include "creator_hud.h"
#include <string.h>

void creator_safezone_compute(
    creator_safezone_mode_t mode,
    bool rot180,
    creator_safezone_layout_t *out
) {
    if (!out) return;
    memset(out, 0, sizeof(*out));
    out->mode = mode;

    creator_rect_t crop = { 0, 0, CREATOR_LCD_W, CREATOR_LCD_H };
    if (mode == CREATOR_SAFEZONE_DOUYIN_9X16 || mode == CREATOR_SAFEZONE_XHS_9X16) {
        /* 9:16 centered inside 640x480 -> width 270 (x=185..455) */
        crop.x = 185; crop.y = 2; crop.w = 270; crop.h = 476;
        if (mode == CREATOR_SAFEZONE_DOUYIN_9X16) {
            creator_rect_t r = { 398, 202, 54, 192 };
            creator_rect_t b = { 191, 392, 258, 82 };
            out->deadzone_right = creator_rect_apply_rot180(r, rot180);
            out->deadzone_bottom = creator_rect_apply_rot180(b, rot180);
            out->has_right_deadzone = true;
            out->has_bottom_deadzone = true;
        } else {
            creator_rect_t b = { 191, 378, 258, 96 };
            out->deadzone_bottom = creator_rect_apply_rot180(b, rot180);
            out->has_bottom_deadzone = true;
        }
    } else if (mode == CREATOR_SAFEZONE_XHS_3X4) {
        /* 3:4 vertical card inside 640x480 -> width 360 (x=140..500) */
        crop.x = 140; crop.y = 2; crop.w = 360; crop.h = 476;
    } else if (mode == CREATOR_SAFEZONE_SCOPE_239) {
        /* 2.39:1 CinemaScope inside 640x480 -> height 268 (y=106..374) */
        crop.x = 2; crop.y = 106; crop.w = 636; crop.h = 268;
    }
    out->crop_frame = creator_rect_apply_rot180(crop, rot180);
}

void creator_apply_scene_preset(
    creator_preset_t preset,
    creator_prompter_t *prompter,
    creator_dual_hud_t *dual_hud,
    creator_safezone_mode_t *out_safezone
) {
    if (preset == CREATOR_PRESET_VLOG) {
        if (prompter) {
            prompter->active = true;
            prompter->rec_linked = true;
            prompter->rot180 = true;
        }
        if (dual_hud) dual_hud->enabled = true;
        if (out_safezone) *out_safezone = CREATOR_SAFEZONE_DOUYIN_9X16;
    } else if (preset == CREATOR_PRESET_STREET_FILM) {
        if (prompter) prompter->active = false;
        if (dual_hud) dual_hud->enabled = true;
        if (out_safezone) *out_safezone = CREATOR_SAFEZONE_XHS_3X4;
    } else {
        if (prompter) prompter->active = false;
        if (dual_hud) dual_hud->enabled = true;
        if (out_safezone) *out_safezone = CREATOR_SAFEZONE_XHS_9X16;
    }
}
