#include "creator_hud.h"
#include <string.h>

void creator_dual_hud_init(creator_dual_hud_t *h) {
    if (!h) return;
    memset(h, 0, sizeof(*h));
    h->enabled = true;
    h->is_level = true;
}

void creator_dual_hud_update_hist(creator_dual_hud_t *h, const uint8_t luma_bins[CREATOR_HIST_BINS]) {
    if (!h || !luma_bins) return;
    for (int i = 0; i < CREATOR_HIST_BINS; ++i) {
        h->bins[i] = luma_bins[i] > 100u ? 100u : luma_bins[i];
    }
    /* Flag highlight or shadow clipping if outer 2 bins exceed 85% ceiling */
    h->shadow_clip = (h->bins[0] >= 85u || h->bins[1] >= 85u);
    h->highlight_clip = (h->bins[CREATOR_HIST_BINS - 1] >= 85u || h->bins[CREATOR_HIST_BINS - 2] >= 85u);
}

void creator_dual_hud_update_level(creator_dual_hud_t *h, int16_t roll_decideg, int16_t pitch_decideg) {
    if (!h) return;
    h->roll_decideg = roll_decideg;
    h->pitch_decideg = pitch_decideg;
    int16_t abs_roll = roll_decideg < 0 ? (int16_t)(-roll_decideg) : roll_decideg;
    int16_t abs_pitch = pitch_decideg < 0 ? (int16_t)(-pitch_decideg) : pitch_decideg;
    /* Green level tolerance: +/- 1.0 deg roll and +/- 2.0 deg pitch */
    h->is_level = (abs_roll <= 10 && abs_pitch <= 20);
}

void creator_dual_hud_get_rects(bool rot180, creator_rect_t *out_hist, creator_rect_t *out_level) {
    /* Positioned in lower-left & lower-right margins, outside the center 9:16 crop (x=185..455) */
    creator_rect_t hist = { 14, 382, 152, 82 };
    creator_rect_t lvl  = { 474, 382, 152, 82 };
    if (out_hist) *out_hist = creator_rect_apply_rot180(hist, rot180);
    if (out_level) *out_level = creator_rect_apply_rot180(lvl, rot180);
}
