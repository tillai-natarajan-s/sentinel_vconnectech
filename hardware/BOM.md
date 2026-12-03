# Hardware: bill of materials and wiring (planned build)

## SENTINEL node (× 3)
| Part | Spec | Qty | Approx. Rs. |
|---|---|---|---|
| STM32F103C8T6 Blue Pill | Cortex-M3 72 MHz, 64 KB flash, 20 KB RAM, 32.768 kHz crystal | 1 | 180 |
| INA219 module | I²C current/voltage monitor, 0.1 Ω shunt, on the 3.3 V rail | 1 | 150 |
| NTC thermistor | 10 kΩ, B = 3950, in a divider with 10 kΩ | 1 | 20 |
| MPU6050 module | vibration + die temperature sensor | 1 | 120 |
| Ra-02 LoRa | SX1278, SPI | 1 | 350 |
| SSD1306 OLED | 128 × 64, I²C | 1 | 180 |
| 3.3 V regulator module | feeds the node through the INA219 | 1 | 40 |
| CR2032 + holder | RTC backup on VBAT | 1 | 40 |
| Passives, switches, LEDs | | 1 set | 65 |
| CP2102 USB-UART | detection log to laptop | 1 | 120 |
| Breadboard + jumpers | | 1 set | 120 |
| **Node subtotal** | | | **1,385** |

## Blind fault-injection rig
| Part | Purpose | Cost (Rs.) |
|---|---|---|
| Per node: 2 × 74HC4066, 2 × IRLZ44N, 33 Ω 2 W, 10 Ω 2 W, 100 kΩ, 47 kΩ, 10 kΩ, 1 kΩ, 100 µF, perfboard, headers | six fault types | 225 × 3 |
| Arduino Mega 2560 | injection controller, ground-truth timestamps | 750 |
| Gateway (Blue Pill + Ra-02) | dashboard link | 530 |
| ST-Link V2, 5 V 3 A adapter, USB cables, 60 W lamp | programming, heater supply, shared heat test | 900 |
| **Total (3 nodes + rig)** | | **7,010** |

## Injection circuits (checked against ratings)
| Fault | Circuit | Check |
|---|---|---|
| Board heating | IRLZ44N switches 33 Ω 2 W from a separate 5 V supply | 151 mA, 0.76 W (38 % of rating) |
| Sensor noise | 74HC4066 couples a 100 Hz square wave via 100 kΩ into the NTC node (Thevenin 5 kΩ) | 157 mV p-p ≈ 4.3 °C p-p apparent |
| Sensor stuck | 74HC4066 ties NTC node to a 1k/1k divider | node ≈ 89 % fixed, variance −98 % |
| I²C fault | 74HC4066 opens SDA, or controller holds SDA low | exercises the 9-clock bus clear |
| Supply load | IRLZ44N switches 10 Ω 2 W onto the 3.3 V rail | 330 mA, 1.09 W, ≤ 2 s pulses |
| Slow drift | PWM → RC (10 kΩ, 100 µF) → 47 kΩ into NTC node | up to +159 mV ≈ 4.3 °C, 0.2 °C/min |

NTC slope near 25 °C in this divider: −36.7 mV/°C.
