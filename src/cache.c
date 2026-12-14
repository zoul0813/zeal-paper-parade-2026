#include "show.h"
#include "score.h"
#include "graphics.h"
#include <string.h>
#include <zos_sys.h>
#include <zar.h>
#include <zgdk/sound/tracker.h>

Plate plates[SCENES];
uint16_t palette[32];
uint8_t sheet_page;
static uint8_t sheet_owned;
static uint8_t scratch[2048], song[SONG_SIZE], star_window[4*256];
static track_t track;
/* The SDK owns sequencing, tempo effects and synthesis. All pattern IDs
   share its working grid; each upcoming row is filled from packed ZMT. */
static pattern_t playing;
static uint8_t *voice_map[SONG_PATTERNS][4];
static uint8_t *cursor[4], prepared_row;
static zvb_dma_descriptor_t dma;
static const char * const names[]={"title","candles","winter","plaza","clock","finale"};

static uint32_t physical(uint8_t page,uint16_t offset) {
    return ((uint32_t)page << 14) + offset;
}

static void transfer(uint32_t src,uint32_t dst,uint16_t length) {
    uint8_t old=zvb_config_dev_idx;
    zvb_dma_set_read(&dma,src);
    zvb_dma_set_write(&dma,dst);
    dma.length=length;
    zvb_dma_start_transfer(&dma);
    zvb_config_dev_idx=old;
}

static uint16_t page_room(const void *p) {
    return BANK_BYTES-((uint16_t)p & (BANK_BYTES-1));
}

/* Page zero normally holds the kernel and interrupt vectors. Only the copy
 * runs with the temporary mapping. All caller buffers, code and stack are
 * in the three user pages and remain addressable throughout. */
static __sfr __at(0xf0) page0;
static const __sfr __banked __at(0x00f0) page0_read;

static void mapped_copy(uint32_t address, void *buffer, uint16_t len, uint8_t writing) __critical {
    uint8_t saved=page0_read;
    void *window=(void *)((uint16_t)address & (BANK_BYTES-1));
    page0=address>>14;
    if(writing) memcpy(window,buffer,len);
    else memcpy(buffer,window,len);
    page0=saved;
}

void copy_to_physical(void *src,uint32_t dst,uint16_t len) {
    uint8_t *p=src;
    while(len) {
        uint16_t n=BANK_BYTES-((uint16_t)dst & (BANK_BYTES-1));
        if(n>len) n=len;
        mapped_copy(dst,p,n,1);
        dst+=n; p+=n; len-=n;
    }
}

/* SDCC passes the two pointers in HL/DE and the byte count on the stack.
 * CPI advances HL and decrements BC while preserving the match in Z. */
static uint8_t equal_block(const void *window,const void *expected,uint16_t len) __naked {
    (void)window; (void)expected; (void)len;
    __asm
        pop af
        pop bc
        push af
    00001$:
        ld a,(de)
        cpi
        jr nz,00002$
        inc de
        jp pe,00001$
        ld a,#1
        ret
    00002$:
        xor a
        ret
    __endasm;
}

static uint8_t matches_vram(uint32_t addr,uint16_t len) __critical {
    uint8_t saved=page0_read;
    const void *window=(const void *)((uint16_t)addr & (BANK_BYTES-1));
    page0=addr>>14;
    uint8_t ok=equal_block(window,scratch,len);
    page0=saved;
    return ok;
}

/* Both ranges stay within one physical page. Only DMA into background
 * tiles. Keep the CPU copy ready for boards that fail the readback. */
static uint8_t use_dma;
static void upload_tiles(uint32_t src,uint32_t dst,uint16_t len) {
    mapped_copy(src,scratch,len,0);
    if(use_dma) {
        transfer(src,dst,len);
        if(matches_vram(dst,len)) return;
        use_dma=0;
    }
    mapped_copy(dst,scratch,len,1);
}

/* Short reads and transfers across an MMU boundary both matter on real media. */
static uint8_t read_exact(zar_file_t *z,zar_entry_t *e,void *out,uint16_t size) {
    uint8_t *p=out;
    while(size) {
        uint16_t n=page_room(p), got;
        if(n>size) n=size;
        got=n;
        if(zar_entry_read(z,e,p,&got) || got!=n) return 0;
        p+=n; size-=n;
    }
    return 1;
}

static uint8_t entry(zar_file_t *z,const char *name,void *out,uint16_t size) {
    zar_entry_t e;
    return !zar_entry_from_name(z,name,&e) && e.size==size && read_exact(z,&e,out,size);
}

static uint16_t checksum(uint16_t hash,const uint8_t *data,uint16_t n) {
    while(n--) hash=hash*31u+*data++;
    return hash;
}

static uint8_t bank_read(zar_file_t *z,zar_entry_t *e,uint8_t page,uint16_t size,uint16_t *hash) {
    uint16_t offset=0;
    while(offset<size) {
        uint16_t n=size-offset;
        if(n>sizeof(scratch)) n=sizeof(scratch);
        if(!read_exact(z,e,scratch,n)) return 0;
        copy_to_physical(scratch,physical(page,offset),n);
        mapped_copy(physical(page,offset),scratch,n,0);
        *hash=checksum(*hash,scratch,n);
        offset+=n;
    }
    return 1;
}

/* The SDK ROM decoder trusts cell masks and note indices. Check the exact
   score dialect and bounds before letting it expand externally loaded bytes. */
static uint8_t valid_score(void) {
    uint16_t pos=26;
    uint8_t pattern,v,b,row;
    if(memcmp(song,"ZMT\0",4) || !song[16] || (song[16]&3) ||
       song[17]!=SONG_PATTERNS) return 0;
    for(v=0;v<64;v++)
        if(!!(song[18+(v>>3)] & (1<<(v&7))) != (v<SONG_ORDERS)) return 0;
    for(v=0;v<SONG_ORDERS;v++) {
        uint8_t id=song[pos++],fx=song[pos++];
        if(id>=SONG_PATTERNS || (fx!=255 && (fx<0x20 || fx>0x3f))) return 0;
    }
    for(pattern=0;pattern<SONG_PATTERNS;pattern++) {
        uint8_t voices;
        if(pos>=SONG_SIZE || !(voices=song[pos++]) || voices>15) return 0;
        for(v=0;v<4;v++) if(voices&(1<<v)) {
            uint16_t bitmap=pos;
            if(pos>SONG_SIZE-4) return 0;
            voice_map[pattern][v]=song+bitmap;
            pos+=4;
            for(b=0;b<4;b++) for(row=0;row<8;row++) if(song[bitmap+b]&(1<<row)) {
                uint8_t mask;
                if(pos>SONG_SIZE-2) return 0;
                mask=song[pos++];
                if(!(mask&1) || mask>7 || song[pos++]>NOTE_OFF) return 0;
                if((mask&2) && (pos>=SONG_SIZE || song[pos++]>3)) return 0;
                if((mask&4) && (pos>=SONG_SIZE || song[pos]<FX_VOL_00_0 ||
                                  song[pos++]>FX_VOL_100)) return 0;
            }
        }
    }
    return pos==SONG_SIZE;
}

static uint8_t common_assets(zar_file_t *z) {
    uint16_t i,hash=0;
    zar_entry_t e;
    if(!entry(z,"sprites.ztp",palette,sizeof(palette)) ||
       !entry(z,"parade.zmt",song,sizeof(song))) return 0;
    if(checksum(0,(uint8_t *)palette,sizeof(palette))!=PALETTE_CHECK) return 0;
    if(checksum(0,song,sizeof(song))!=SONG_CHECK || !valid_score()) return 0;
    for(i=0;i<SONG_PATTERNS;++i) track.patterns[i]=&playing;
    zmt_track_init(&track);
    track.tempo=song[16];
    track.pattern_count=SONG_PATTERNS;
    uint8_t *arrangement=song+18;
    if(zmt_arrangement_rom_load(track.arrangement,&arrangement)) return 0;
    if(zar_entry_from_name(z,"sprites.zts",&e) || e.size!=8192 ||
       palloc(&sheet_page)) return 0;
    sheet_owned=1;
    if(!bank_read(z,&e,sheet_page,e.size,&hash) || hash!=SPRITES_CHECK || zar_entry_seek(&e,24*256) ||
       !read_exact(z,&e,scratch,256)) return 0;
    if(zar_entry_seek(&e,7*256) || !read_exact(z,&e,scratch+256,256)) return 0;
    for(i=0;i<1024;i++) {
        uint8_t x=(i&15)+((i>>8)&1)*16, y=((i>>4)&15)+(i>>9)*16;
        star_window[i]=scratch[256+(y>>1)*16+(x>>1)]?0:scratch[i&255];
    }
    /* Keep the two clipped curtain-edge tiles for each sub-tile position in
       the unused upper half of the sprite bank. No pixel work during playback. */
    for(i=0;i<16;i++) {
        uint16_t j;
        for(j=0;j<256;j++) {
            scratch[256+j]=(j&15)<i?scratch[j]:0;
            scratch[512+j]=(j&15)>=16-i?scratch[j]:0;
        }
        copy_to_physical(scratch+256,physical(sheet_page,8192+i*512),512);
    }
    return 1;
}

static uint8_t load_plate(zar_file_t *z,uint8_t i,char *file) {
    Plate *plate=&plates[i];
    uint16_t left,hash=0;
    uint8_t t;
    zar_entry_t e;
    strcpy(file,names[i]); strcat(file,".ztm");
    if(!entry(z,file,plate->map,sizeof(plate->map)) ||
       checksum(0,plate->map,sizeof(plate->map))!=scene_checks[i][0]) return 0;
    strcpy(file,names[i]); strcat(file,".zts");
    if(zar_entry_from_name(z,file,&e) || !e.size || (e.size&255) ||
       (e.size>>8)>(i==PLAZA?PINATA:(i==FINALE?230:(i==CLOCK?235:240)))) return 0;
    for(t=0;t<240;++t) if(plate->map[t]>=(e.size>>8)) return 0;
    left=plate->size=e.size;
    while(left) {
        uint16_t n=left>BANK_BYTES?BANK_BYTES:left;
        uint8_t *page=&plate->pages[plate->count];
        if(palloc(page)) return 0;
        ++plate->count;
        if(!bank_read(z,&e,*page,n,&hash)) return 0;
        left-=n;
    }
    return hash==scene_checks[i][1];
}

const char *load_show(void) {
    uint8_t i,ok;
    char file[16];
    zar_file_t z;
    dma.flags.raw=DMA_DESC_LAST;
    use_dma=page_room(&dma)>=sizeof(dma);
    zvb_map_peripheral(ZVB_PERI_DMA_IDX);
    zvb_peri_dma_clk_div=0x56;
    if(zar_file_open("theater.zar",&z)) return "Cannot open theater.zar";
    ok=common_assets(&z); zar_file_close(&z);
    if(!ok) return "Invalid theater assets or insufficient RAM";
    for(i=0;i<SCENES;++i) {
        strcpy(file,names[i]); strcat(file,".zar");
        if(zar_file_open(file,&z)) return names[i];
        ok=load_plate(&z,i,file); zar_file_close(&z);
        if(!ok) return names[i];
    }
    return 0;
}

void free_show(void) {
    uint8_t i;
    for(i=0;i<SCENES;++i)
        while(plates[i].count) pfree(plates[i].pages[--plates[i].count]);
    if(sheet_owned) { pfree(sheet_page); sheet_owned=0; }
}

void cached_tiles(uint8_t scene,uint16_t offset,uint16_t len) {
    Plate *p=&plates[scene];
    if(offset>=p->size) return;
    if(len>p->size-offset) len=p->size-offset;
    while(len) {
        uint16_t within=offset&(BANK_BYTES-1), n=BANK_BYTES-within;
        if(n>len) n=len;
        if(n>sizeof(scratch)) n=sizeof(scratch);
        upload_tiles(physical(p->pages[offset>>14],within),VID_MEM_TILESET_ADDR+offset,n);
        offset+=n; len-=n;
    }
}

void clear_stage_vram(void) {
    uint8_t i;
    /* The 8bpp tileset is 256 tiles of 256 bytes. Clear it in chunks so
       the 64 KiB length never wraps a 16-bit DMA count. */
    memset(scratch,0,sizeof(scratch));
    for(i=0;i<32;i++)
        copy_to_physical(scratch,VID_MEM_TILESET_ADDR+(uint32_t)i*sizeof(scratch),sizeof(scratch));
    copy_to_physical(scratch,VID_MEM_SPRITE_ADDR,128*8);
    /* Each map has 80 columns and 40 rows. Stay within the map itself:
       other VRAM structures occupy the gaps between the layers. */
    memset(scratch,BLANK,80*20);
    for(i=0;i<2;i++) {
        copy_to_physical(scratch,VID_MEM_LAYER0_ADDR+i*(80*20),80*20);
        copy_to_physical(scratch,VID_MEM_LAYER1_ADDR+i*(80*20),80*20);
    }
}

static void sheet_tiles(uint16_t offset,uint16_t tile,uint16_t len) {
    while(len) {
        uint16_t n=len>sizeof(scratch)?sizeof(scratch):len;
        mapped_copy(physical(sheet_page,offset),scratch,n,0);
        copy_to_physical(scratch,VID_MEM_TILESET_ADDR+(uint32_t)tile*256,n);
        offset+=n; tile+=n/256; len-=n;
    }
}

void curtain_edges(uint8_t pixels) {
    sheet_tiles(8192+(uint16_t)pixels*512,241,512);
}

/* Load at most four sprite tiles per refresh under the closed curtain. */
void install_props(uint8_t scene,uint8_t part) {
    if(part<2) {
        sheet_tiles(part*1024,SMALL+part*4,1024);
    } else if(scene==PLAZA && part<6) {
        sheet_tiles(8*256+(part-2)*1024,PINATA+(part-2)*4,1024);
    } else if(part==2) {
        if(scene==CLOCK) sheet_tiles(26*256,235,4*256);
        if(scene==TITLE || scene==FINALE)
            copy_to_physical(star_window,VID_MEM_TILESET_ADDR+230ul*256,sizeof(star_window));
        if(scene==TITLE) sheet_tiles(24*256,DRAPE,256);
    }
}
void music_begin(void) { zvb_sound_initialize(1); zmt_reset(VOL_75); zmt_track_reset(&track,1); prepared_row=255; }
void music_frame(void) {
    uint8_t row=zmt_track_get_next_step(&track), v;
    if(row!=prepared_row) {
        uint8_t pattern=zmt_track_get_pattern(&track);
        for(v=0;v<4;v++) {
            uint8_t *map=voice_map[pattern][v];
            step_t *step=&playing.voices[v].steps[row];
            zmt_step_init(step,row);
            if(!map) continue;
            if(!row) cursor[v]=map+4;
            if(map[row>>3] & (1<<(row&7))) {
                uint8_t *cell=cursor[v],mask=*cell++;
                step->note=*cell++;
                if(mask&2) step->waveform=*cell++;
                if(mask&4) step->fx1=*cell++;
                cursor[v]=cell;
            }
        }
        prepared_row=row;
    }
    zmt_tick(&track,1);
}
void music_end(void) { zmt_sound_off(); zvb_sound_set_volume(VOL_0); }
