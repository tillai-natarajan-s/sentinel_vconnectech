CC ?= gcc
CFLAGS = -std=c11 -Wall -Wextra -Werror -O2 -Iinclude
test: test/test_core.c src/sentinel_core.c include/sentinel.h
	$(CC) $(CFLAGS) test/test_core.c src/sentinel_core.c -lm -o test_core
	./test_core
clean:
	rm -f test_core
.PHONY: test clean

# Cross-compile the core for the STM32F103 (Cortex-M3) and report its size
arm: src/sentinel_core.c include/sentinel.h
	arm-none-eabi-gcc -mcpu=cortex-m3 -mthumb -Os -std=c11 -Wall -Wextra -Werror -Iinclude -c src/sentinel_core.c -o sentinel_core_m3.o
	arm-none-eabi-size sentinel_core_m3.o
.PHONY: arm
