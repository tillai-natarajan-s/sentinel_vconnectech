/* Host unit tests for the SENTINEL core logic. Build: make test */
#include "sentinel.h"
#include <stdio.h>
#include <math.h>
#include <string.h>

static int fails = 0, passes = 0;
#define CHECK(cond, msg) do { if (cond) { passes++; printf("  PASS  %s\n", msg); } else { fails++; printf("  FAIL  %s\n", msg); } } while (0)

static void test_welford(void)
{
    puts("Welford (N1)");
    Welford_t w; welford_reset(&w);
    welford_update(&w, 10); welford_update(&w, 12); welford_update(&w, 11);
    CHECK(fabsf(w.mean - 11.0f) < 1e-6f, "mean of 10,12,11 is 11");
    CHECK(fabsf(welford_var(&w) - 1.0f) < 1e-6f, "sample variance of 10,12,11 is 1");
}

static void test_zscore(void)
{
    puts("Z-score and sigma floor (N1)");
    SigBaseline_t b = { 34.0f, 0.3f, 34.0f, 0.0f };
    CHECK(fabsf(zscore(&b, 35.5f, 0.1f) - 5.0f) < 1e-5f, "35.5 degC vs 34.0 +/- 0.3 gives Z = 5 (RED)");
    SigBaseline_t i2c = { 100.0f, 0.0f, 100.0f, 0.0f };
    CHECK(fabsf(zscore(&i2c, 97.0f, 1.0f) - 3.0f) < 1e-5f, "I2C 97 % with sigma 0 uses 1 % floor: Z = 3 (YELLOW)");
}

static void test_cusum(void)
{
    puts("Residual CUSUM (N2), worked example from the study guide");
    Residual_t r; memset(&r, 0, sizeof r); r.mu = 0.0f; r.sigma = 1.0f;
    const float x[12] = { 0.2f, -0.3f, 0.6f, 1.2f, 1.4f, 1.1f, 1.5f, 1.3f, 1.6f, 1.4f, 1.5f, 1.6f };
    int alarm_at = -1;
    for (int i = 0; i < 12; i++) if (residual_step(&r, x[i], 0.0f) && alarm_at < 0) alarm_at = i + 1;
    CHECK(alarm_at == 12, "alarm first fires at step 12 (S = 8.2 > 8)");
    Residual_t q; memset(&q, 0, sizeof q); q.sigma = 1.0f;
    bool any = false;
    for (int i = 0; i < 50; i++) any |= residual_step(&q, 3.0f, 0.5f);
    CHECK(!any && q.s_pos == 0.0f, "CUSUM frozen while common-mode slope > 0.1 degC/min");
    Residual_t n; memset(&n, 0, sizeof n); n.sigma = 1.0f;
    any = false;
    for (int i = 0; i < 1000; i++) any |= residual_step(&n, (i % 2) ? 0.4f : -0.4f, 0.0f);
    CHECK(!any, "zero-mean noise (+/-0.4 sigma) never alarms");
}

static void test_liar(void)
{
    puts("2-of-3 isolation (N2)");
    CHECK(isolate_liar(true, false, false) == LIAR_NTC, "R1 alarm, R2 quiet -> NTC is lying");
    CHECK(isolate_liar(false, false, false) == LIAR_NONE, "no alarms -> sensors agree");
    CHECK(isolate_liar(true, true, true) == LIAR_STM32, "R2 alarm, STM32 off vs NTC -> STM32 lying");
}

static void test_holt(void)
{
    puts("Holt precursor (N5)");
    Holt_t h = { 2.0f, 0.005f };   /* 0.005 Z per sample at 2 Hz = 0.01 Z/s */
    CHECK(fabsf(holt_time_to_red_s(&h, 2.0f) - 200.0f) < 1e-3f, "level 2.0, trend 0.01 Z/s -> 200 s to RED");
    Holt_t f = { 0.0f, 0.0f };
    for (int i = 0; i < 2000; i++) holt_step(&f, 0.002f * (float)i);   /* steady ramp 0.004 Z/s */
    CHECK(fabsf(f.trend * 2.0f - 0.004f) < 0.0005f, "trend converges to the true ramp rate (0.004 Z/s)");
    Holt_t d = { 1.0f, -0.01f };
    CHECK(holt_time_to_red_s(&d, 2.0f) < 0.0f, "falling trend gives no precursor");
}

static void test_verdict(void)
{
    puts("Fleet verdict (N3)");
    CHECK(fleet_verdict(SIG_ENV, 2, 2, true, false) == V_CRITICAL_HARD_LIMIT, "hard limit wins over any vote");
    CHECK(fleet_verdict(SIG_ENV, 0, 1, false, false) == V_DEVICE_UNCONFIRMED, "1 reply -> DEVICE_UNCONFIRMED (fail-safe)");
    CHECK(fleet_verdict(SIG_ENV, 0, 2, false, false) == V_DEVICE_FAULT, "peers normal -> DEVICE_FAULT");
    CHECK(fleet_verdict(SIG_ENV, 2, 2, false, false) == V_ENVIRONMENTAL, "everyone hot -> ENVIRONMENTAL");
    CHECK(fleet_verdict(SIG_ENV, 1, 2, false, false) == V_ENVIRONMENTAL, "2 of 3 nodes hot (k/n = 1/2) -> ENVIRONMENTAL");
    CHECK(fleet_verdict(SIG_INTERNAL, 2, 2, false, false) == V_FLEET_COMMON_MODE, "everyone, internal signal -> FLEET_COMMON_MODE");
    CHECK(fleet_verdict(SIG_SHARED_SUPPLY, 2, 2, false, true) == V_ENVIRONMENTAL, "shared supply sag on all -> ENVIRONMENTAL");
    CHECK(fleet_verdict(SIG_SHARED_SUPPLY, 2, 2, false, false) == V_FLEET_COMMON_MODE, "separate supplies, all faulty -> COMMON_MODE");
}

static void test_formats(void)
{
    puts("Wire formats and CRC");
    CHECK(sizeof(FaultRecord_t) == 16, "FaultRecord_t is 16 bytes");
    CHECK(sizeof(HealthDigest_t) == 24, "HealthDigest_t is 24 bytes");
    const uint8_t s[] = "123456789";
    CHECK(crc16_ccitt(s, 9) == 0x29B1, "CRC-16/CCITT-FALSE check value 0x29B1");
    CHECK(crc8_atm(s, 9) == 0xF4, "CRC-8/ATM check value 0xF4");
}

int main(void)
{
    test_welford(); test_zscore(); test_cusum(); test_liar(); test_holt(); test_verdict(); test_formats();
    printf("\n%d passed, %d failed\n", passes, fails);
    return fails ? 1 : 0;
}
