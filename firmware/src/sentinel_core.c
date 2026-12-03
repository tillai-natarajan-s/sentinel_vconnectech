#include "sentinel.h"
#include <math.h>

/* ---------- Welford ---------- */
void welford_reset(Welford_t *w) { w->n = 0; w->mean = 0.0f; w->m2 = 0.0f; }
void welford_update(Welford_t *w, float x)
{
    w->n++;
    float d1 = x - w->mean;
    w->mean += d1 / (float)w->n;
    w->m2 += d1 * (x - w->mean);
}
float welford_var(const Welford_t *w) { return (w->n > 1) ? w->m2 / (float)(w->n - 1) : 0.0f; }

float zscore(const SigBaseline_t *b, float x, float sigma_floor)
{
    float s = (b->sigma > sigma_floor) ? b->sigma : sigma_floor;
    return fabsf(x - b->mean) / s;
}

/* ---------- N2 residual CUSUM ---------- */
bool residual_step(Residual_t *r, float res_10s, float cm_slope)
{
    if (fabsf(cm_slope) > TRANSIENT_GATE_K_PER_MIN) return false;          /* thermal transient: freeze */
    float s = (r->sigma > RESIDUAL_SIGMA_FLOOR) ? r->sigma : RESIDUAL_SIGMA_FLOOR;
    float x = (res_10s - r->mu) / s;
    r->s_pos = fmaxf(0.0f, r->s_pos + x - CUSUM_K);
    r->s_neg = fmaxf(0.0f, r->s_neg - x - CUSUM_K);
    return (r->s_pos > CUSUM_H) || (r->s_neg > CUSUM_H);
}

liar_t isolate_liar(bool r1, bool r2, bool stm32_off_vs_ntc)
{
    if (r1 && !r2) return LIAR_NTC;                         /* NTC disagrees with both references   */
    if (r2) return stm32_off_vs_ntc ? LIAR_STM32 : LIAR_MPU; /* the reference that disagrees with NTC */
    return LIAR_NONE;
}

/* ---------- N5 Holt ---------- */
void holt_step(Holt_t *h, float z)
{
    float prev = h->level;
    h->level = 0.05f * z + 0.95f * (h->level + h->trend);
    h->trend = 0.01f * (h->level - prev) + 0.99f * h->trend;
}
float holt_time_to_red_s(const Holt_t *h, float hz)
{
    float tr = h->trend * hz;                 /* Z per second */
    if (tr <= 0.0f) return -1.0f;
    return (Z_RED - h->level) / tr;
}

/* ---------- N3 fleet verdict ---------- */
verdict_t fleet_verdict(sig_class_t cls, uint8_t k, uint8_t n, bool hard_limit, bool supply_shared)
{
    if (hard_limit)  return V_CRITICAL_HARD_LIMIT;           /* never suppressed               */
    if (n < 2)       return V_DEVICE_UNCONFIRMED;            /* fail-safe: no evidence, no mute */
    if (2u * k < n)  return V_DEVICE_FAULT;                  /* only me                         */
    bool physical = (cls == SIG_ENV) || (cls == SIG_SHARED_SUPPLY && supply_shared);
    return physical ? V_ENVIRONMENTAL : V_FLEET_COMMON_MODE;
}

/* ---------- CRCs ---------- */
uint8_t crc8_atm(const uint8_t *p, uint32_t n)
{
    uint8_t c = 0;
    while (n--) { c ^= *p++; for (int i = 0; i < 8; i++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x07) : (uint8_t)(c << 1); }
    return c;
}
uint16_t crc16_ccitt(const uint8_t *p, uint32_t n)
{
    uint16_t c = 0xFFFF;
    while (n--) { c ^= (uint16_t)(*p++) << 8; for (int i = 0; i < 8; i++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1); }
    return c;
}
