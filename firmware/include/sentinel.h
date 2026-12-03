/*
 * SENTINEL - self-diagnosing edge node: portable core logic.
 * Target: STM32F103C8T6 (Cortex-M3, no FPU), FreeRTOS.
 * This header holds the hardware-independent part of the health layer.
 * It compiles and is unit-tested on a PC (see firmware/test). STM32 HAL drivers
 * and FreeRTOS task glue are the next implementation step.
 */
#ifndef SENTINEL_H
#define SENTINEL_H
#include <stdint.h>
#include <stdbool.h>

/* ---------- N1: learned baseline (Welford) ---------- */
typedef struct { uint32_t n; float mean; float m2; } Welford_t;            /* 12 B */
void  welford_reset(Welford_t *w);
void  welford_update(Welford_t *w, float x);
float welford_var(const Welford_t *w);

typedef struct {
    float mean;          /* current (adapted) mean               */
    float sigma;         /* learned spread                       */
    float mean_factory;  /* first calibration, never overwritten */
    float adapt_used;    /* |mean - mean_factory| / sigma        */
} SigBaseline_t;                                                            /* 16 B */

#define Z_YELLOW 2.5f
#define Z_RED    4.0f
#define Z_CONFIRM_SAMPLES 3
float zscore(const SigBaseline_t *b, float x, float sigma_floor);

/* ---------- N2: cross-sensor residual with gated two-sided CUSUM ---------- */
typedef struct {
    float mu, sigma;          /* learned residual offset and spread */
    float s_pos, s_neg;       /* CUSUM statistics                    */
    float acc; uint16_t cnt;  /* 10 s decimation accumulator         */
    uint16_t pad;
} Residual_t;                                                               /* 24 B */
#define CUSUM_K 0.5f
#define CUSUM_H 8.0f
#define RESIDUAL_SIGMA_FLOOR 0.10f
#define TRANSIENT_GATE_K_PER_MIN 0.10f
/* returns true when the CUSUM crosses H (sensor is lying) */
bool residual_step(Residual_t *r, float res_10s, float common_mode_slope_k_per_min);

/* 2-of-3 isolation: which temperature source disagrees? */
typedef enum { LIAR_NONE = 0, LIAR_NTC, LIAR_STM32, LIAR_MPU } liar_t;
liar_t isolate_liar(bool r1_ntc_vs_ref_alarm, bool r2_stm32_vs_mpu_alarm, bool stm32_is_off_vs_ntc);

/* ---------- N5: Holt level + trend precursor ---------- */
typedef struct { float level, trend; } Holt_t;                              /* 8 B */
void  holt_step(Holt_t *h, float z);   /* called at 2 Hz: alpha 0.05, beta 0.01 */
float holt_time_to_red_s(const Holt_t *h, float sample_hz);  /* < 0 if not rising */

/* ---------- N3: fleet verdict ---------- */
typedef enum { SIG_ENV = 0, SIG_SHARED_SUPPLY, SIG_INTERNAL } sig_class_t;
typedef enum {
    V_CRITICAL_HARD_LIMIT = 0, V_DEVICE_UNCONFIRMED, V_DEVICE_FAULT, V_ENVIRONMENTAL, V_FLEET_COMMON_MODE
} verdict_t;
verdict_t fleet_verdict(sig_class_t cls, uint8_t k_agree, uint8_t n_replies, bool hard_limit, bool supply_shared);

/* ---------- Fault log record and LoRa digest (wire formats) ---------- */
typedef struct __attribute__((packed)) {
    uint32_t rtc_seconds;
    uint16_t boot_count;
    uint8_t  fault_class, severity, signal_id, verdict;
    int16_t  score_x100;
    int16_t  aux;          /* time-to-threshold (s) for PRECURSOR, else 0 */
    uint8_t  peers_k_n;
    uint8_t  crc8;
} FaultRecord_t;

typedef struct __attribute__((packed)) {
    uint8_t  node_id, zone_id, seq, status;
    uint8_t  flagged, direction, active_fault, verdict;
    int8_t   z_x10[6];
    uint8_t  diag_cpu_permille, diag_stack_free_words4, zone_summary, faults_24h;
    uint16_t supply_ma;
    int16_t  temp_c10;
    uint16_t crc16;
} HealthDigest_t;

_Static_assert(sizeof(Welford_t) == 12, "Welford_t must be 12 bytes");
_Static_assert(sizeof(SigBaseline_t) == 16, "SigBaseline_t must be 16 bytes");
_Static_assert(sizeof(Residual_t) == 24, "Residual_t must be 24 bytes");
_Static_assert(sizeof(Holt_t) == 8, "Holt_t must be 8 bytes");
_Static_assert(sizeof(FaultRecord_t) == 16, "FaultRecord_t must be 16 bytes");
_Static_assert(sizeof(HealthDigest_t) == 24, "HealthDigest_t must be 24 bytes");

uint8_t  crc8_atm(const uint8_t *p, uint32_t n);
uint16_t crc16_ccitt(const uint8_t *p, uint32_t n);
#endif
