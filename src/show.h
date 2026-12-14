#pragma once
#include <stdint.h>
#include <zvb_gfx.h>
#include <zvb_sprite.h>
#include <zvb_dma.h>

enum {TITLE, CANDLES, WINTER, PLAZA, CLOCK, FINALE, SCENES};
/* Plaza uses 16 consecutive sprite tiles below the live curtain edges at 241/242. */
enum {BLANK=255, DRAPE=254, SMALL=246, PINATA=224};
#define BANK_BYTES 16384u
typedef struct {
    uint8_t map[240], pages[4], count;
    uint16_t size;
} Plate;
extern Plate plates[SCENES];
extern gfx_context video;
extern const uint16_t duration[SCENES];
extern uint16_t palette[32];
extern uint8_t sheet_page;
extern const char *load_show(void);
extern void free_show(void);
extern void copy_to_physical(void *src, uint32_t dst, uint16_t len);
extern void cached_tiles(uint8_t scene,uint16_t offset,uint16_t len);
extern void clear_stage_vram(void);
extern void curtain_edges(uint8_t pixels);
extern void install_props(uint8_t scene,uint8_t part);
extern void stage_init(void);
extern void stage_stop(void);
extern void stage_enter(uint8_t scene);
extern void stage_frame(uint8_t scene,uint16_t frame);
extern void music_begin(void);
extern void music_frame(void);
extern void music_end(void);
