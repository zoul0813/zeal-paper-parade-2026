#include "show.h"
#include "score.h"
#include <string.h>

gfx_context video;
const uint16_t duration[SCENES]=SCENE_FRAMES;
/* The RPU's 24-bit instructions are written low byte first. VPOS uses
   physical 480-line timing even in the 320x240 graphics mode. */
__sfr __at(0xa0) rpu_ctrl;
__sfr __at(0xa1) rpu_addr;
__sfr __at(0xa2) rpu_data;
static void instruction(uint8_t op,uint16_t value) {
    rpu_data=(uint8_t)value; rpu_data=value>>8; rpu_data=op;
}
static void border_color(uint16_t color) {
    instruction(0x8e,color&255);
    instruction(0x8e,0x100|(color>>8));
}
static void footlights(void) {
    const uint16_t colors[]={0x1804,0x3008,0x500b,0x91a9,0x2005};
    uint8_t old=zvb_config_dev_idx,i;
    zvb_config_dev_idx=5; rpu_ctrl=0x40; rpu_addr=0;
    instruction(0x60,65535); /* Restore all raster comparison bits. */
    border_color(colors[0]);
    for(i=1;i<5;i++) {
        instruction(0,((uint16_t)(i*5)<<8)|81);
        border_color(colors[i]);
    }
    instruction(0,(47u<<7)|81); border_color(palette[0]);
    instruction(0,(431u<<7)|81); border_color(colors[4]);
    for(i=0;i<4;i++) {
        instruction(0,((uint16_t)(441+i*10)<<7)|81);
        border_color(colors[3-i]);
    }
    instruction(0,65535); rpu_ctrl=0x80; zvb_config_dev_idx=old;
}

static gfx_sprite actors[48];
static uint8_t used,previous;
static uint8_t foreground[16*80],back[16*80],curtain_width;
static uint8_t dot[256];
static int8_t pan;
static const int8_t sine[64]={
0,3,6,9,12,15,18,20,23,25,27,28,30,31,31,32,
32,32,31,31,30,28,27,25,23,20,18,15,12,9,6,3,
0,-3,-6,-9,-12,-15,-18,-20,-23,-25,-27,-28,-30,-31,-31,-32,
-32,-32,-31,-31,-30,-28,-27,-25,-23,-20,-18,-15,-12,-9,-6,-3};

static void actor(uint8_t tile,int16_t x,int16_t y) {
    gfx_sprite *s;
    if(x< -8 || x>=328 || y< -8 || y>=248 || used>=48) return;
    s=&actors[used++];
    s->x=x+8; s->y=y+8; s->tile=tile; s->flags=SPRITE_BEHIND_FG;
}
static void prop(uint8_t tile,int16_t x,int16_t y) {actor(SMALL+tile,x-pan,y+24);}
static void publish(void) {
    uint8_t n=used;
    while(n<previous) actors[n++].y=0;
    if(n) copy_to_physical(actors,VID_MEM_SPRITE_ADDR,(uint16_t)n*8);
    previous=used; used=0;
}

static void curtain(uint8_t width) {
    uint8_t row,col,full=width>>4;
    if(width==curtain_width) return;
    if((curtain_width>>4)!=full) {
        uint8_t *out=foreground+80;
        for(col=0;col<20;col++) {
            if(col<full || col>=20-full) foreground[col]=DRAPE;
            else if(col==full) foreground[col]=241;
            else if(col==19-full) foreground[col]=242;
            else foreground[col]=BLANK;
        }
        for(row=1;row<16;row++,out+=80) memcpy(out,foreground,20);
        copy_to_physical(foreground,VID_MEM_LAYER1_ADDR,sizeof(foreground));
    }
    curtain_edges(width&15);
    curtain_width=width;
}

void stage_init(void) {
    gfx_enable_screen(0);
    zvb_config_dev_idx=5; rpu_ctrl=0x40;
    gfx_initialize(ZVB_CTRL_VID_MODE_GFX_320_8BIT,&video);
    clear_stage_vram();
    gfx_palette_load(&video,palette,sizeof(palette),0);
    memset(foreground,BLANK,sizeof(foreground));
    memset(back,BLANK,sizeof(back));
    memset(dot,0,sizeof(dot));
    dot[7*16+7]=dot[7*16+8]=dot[8*16+7]=dot[8*16+8]=29; /* dark teal against the cream clock face */
    copy_to_physical(dot,VID_MEM_TILESET_ADDR+243ul*256,256);
    cached_tiles(TITLE,0,plates[TITLE].size);
    /* Install the drape before composing the first foreground map. */
    for(uint8_t part=0;part<3;part++) install_props(TITLE,part);
    zvb_ctrl_l0_scr_x_low=0; zvb_ctrl_l0_scr_x_high=0;
    zvb_ctrl_l0_scr_y_low=8; zvb_ctrl_l0_scr_y_high=0;
    zvb_ctrl_l1_scr_y_low=8; zvb_ctrl_l1_scr_y_high=0;
    zvb_ctrl_l1_scr_x_low=0; zvb_ctrl_l1_scr_x_high=0;
    curtain_width=255; curtain(160); footlights();
}
void stage_enter(uint8_t scene) {
    uint8_t row;
    for(row=0;row<12;row++) {
        uint8_t *dest=back+80*(row+2);
        memcpy(dest,plates[scene].map+row*20,20);
        dest[20]=dest[19];
    }
    copy_to_physical(back,VID_MEM_LAYER0_ADDR,sizeof(back));
}
void stage_stop(void) {
    gfx_enable_screen(0);
    zvb_config_dev_idx=5; rpu_ctrl=0x40;
    used=0; publish();
    zvb_config_dev_idx=0;
    zvb_ctrl_l0_scr_x_low=0; zvb_ctrl_l0_scr_x_high=0;
    zvb_ctrl_l0_scr_y_low=0; zvb_ctrl_l0_scr_y_high=0;
    zvb_ctrl_l1_scr_y_low=0; zvb_ctrl_l1_scr_y_high=0;
}

static void opening(uint16_t f) {
    /* The spark traces the folded star at center before the curtain opens. */
    static const int8_t x[]={0,13,-21,21,-13,0},y[]={-22,18,-8,-8,18,-22};
    if(f<80) {
        uint8_t side=f>>4, t=f&15;
        actor(SMALL,160+x[side]+((x[side+1]-x[side])*t>>4),
                    120+y[side]+((y[side+1]-y[side])*t>>4));
        actors[used-1].flags=0;
    } else {
        prop(0,160+(sine[(f>>2)&63]*3),47+(sine[(f>>3)&63]>>2));
    }
}
static void candles(uint16_t f) {
    static const uint8_t order[]={7,6,5,4,3,2,1,0};
    static const uint8_t tops[]={96,112,128,144,176,192,208,224};
    uint8_t lit=f/(3*28),i;
    int16_t x=160,y=83;
    if(lit>8) lit=8;
    prop(1,160,85);
    for(i=0;i<lit;i++) prop(1,tops[order[i]],100);
    if(lit<8) {
        uint8_t t=f-lit*(3*28);
        if(t>64) t=64;
        x+=((int16_t)(tops[order[lit]]-160)*t)>>6;
        y+=(16*t>>6)-(sine[t>>1]>>1);
    } else { x=96+(sine[(f>>3)&63]>>2); y=87; }
    prop(0,x,y);
}
static void winter(uint16_t f) {
    static const int8_t bx[]={-38,14,-26,16,-8,0};
    static const uint8_t by[]={142,140,122,98,86,62};
    uint8_t i,phase=f>>3;
    for(i=0;i<18;i++) {
        int16_t x=(int16_t)((uint8_t)(i*41+(f>>3)))+((i&3)*23);
        int16_t y=(uint8_t)(i*31+(f>>(i&1?1:2)));
        if(y<190) prop(2,x+(sine[(phase+i*5)&63]>>2),y);
    }
    for(i=0;i<6;i++) if(f>=96+i*72 && ((phase+i)&7)!=0)
        prop(6,160+bx[i],by[i]);
    for(i=0;i<3;i++) {
        int16_t x=(int16_t)((f>>2)+i*117)%352-16;
        prop(5,x,176+(i&1)*7);
    }
    prop(0,160+(sine[(f>>2)&63]>>2),62+(sine[phase&63]>>3));
}
static void plaza(uint16_t f) {
    int16_t x=162+(sine[(f>>2)&63]>>1),y=88+(sine[(f>>1)&63]>>3);
    uint8_t i;
    for(i=0;i<16;i++) actor(PINATA+i,x-24+(i&3)*16,y+24-24+(i>>2)*16);
    static const uint16_t lamp_x[]={8,50,68,106,216,254,272,314};
    static const uint8_t lamp_y[]={60,60,76,76,72,72,56,56};
    uint8_t lit=f/(5*20);
    if(lit>8) lit=8;
    for(i=0;i<lit;i++) prop(4,lamp_x[i],lamp_y[i]);
    if(lit<8) {
        uint16_t t=f-lit*(5*20);
        int16_t tx=lamp_x[lit],ty=lamp_y[lit];
        if(t<64) {
            tx=x+((tx-x)*(int16_t)t>>6);
            ty=y+((ty-y)*(int16_t)t>>6)-(sine[t>>1]>>1);
        }
        prop(0,tx,ty);
    } else prop(0,x-24+(sine[(f>>1)&63]>>1),y-22);
}
static void clock_scene(uint16_t f) {
    uint8_t i;
    for(i=0;i<9;i++) {
        uint8_t h=(uint8_t)((f>>2)+i*29);
        if(h<188) prop(3,24+i*33+(sine[((f>>3)+i*7)&63]>>2),184-h);
    }
    /* Each hand is a line of dark pins. Both meet precisely at midnight. */
    uint8_t minute=f>=duration[CLOCK]-120?64:48+((f<<4)/(duration[CLOCK]-120));
    for(i=0;i<21;i+=2)
        actor(243,242+(sine[minute&63]*i>>5),110-(sine[(minute+16)&63]*i>>5));
    for(i=0;i<13;i+=2) actor(243,242,110-i);
    prop(0,242+(sine[minute&63]*21>>5),86-(sine[(minute+16)&63]*21>>5));
}
static void fireworks(uint16_t f) {
    uint8_t burst,i;
    for(burst=0;burst<3;burst++) {
        uint8_t age=(uint8_t)(f+burst*43)&127;
        uint8_t cx=49+burst*109,cy=42+(burst&1)*32;
        if(age<18) { prop(0,cx,cy+(18-age)*4); continue; }
        age-=18;
        if(age>74) continue;
        for(i=0;i<10;i++) {
            uint8_t a=i*6+burst;
            int16_t x=cx+(sine[a&63]*(int16_t)age>>6);
            int16_t y=cy+(sine[(a+16)&63]*(int16_t)age>>6)+(age>>3);
            prop(4,x,y);
        }
    }
}
/* A lantern lifts the clock off its tower. The four quarters stay in
   sprite VRAM while DMA installs the new year behind the closed curtain. */
static void midnight(uint8_t scene,uint16_t f,uint16_t left) {
    int16_t x=160,y=104,spread=0;
    uint8_t i;
    if(scene==CLOCK) {
        uint8_t t=left>128?0:128-left;
        x=242-((82*(int16_t)t)>>7);
        y=110-(sine[t>>2]>>1);
        actor(SMALL+3,x,y-20);
        actors[used-1].flags=0;
    } else {
        spread=f*2;
        y+=f>>2;
    }
    for(i=0;i<4;i++) {
        int16_t dx=(i&1)?8+spread:-8-spread;
        int16_t dy=(i&2)?8+(spread>>1):-8-(spread>>1);
        uint8_t previous_count=used;
        actor(235+i,x+dx,y+dy);
        if(used!=previous_count) actors[used-1].flags=scene==FINALE && (f&16)?SPRITE_FLIP_X:0;
    }
}
void stage_frame(uint8_t scene,uint16_t f) {
    uint16_t left=duration[scene]-f;
    uint8_t w=0;
    uint16_t opening_delay=scene==TITLE?80:0;
    if(f<opening_delay) w=160;
    else if(f-opening_delay<80) w=160-(f-opening_delay)*2;
    if(left<150) w=left<=70?160:(150-left)*2;
    curtain(w);
    if((scene==TITLE && f==64) || (scene==FINALE && left==39)) {
        static const uint8_t hole[]={230,231,232,233};
        copy_to_physical((void*)hole,VID_MEM_LAYER1_ADDR+7*80+9,2);
        copy_to_physical((void*)(hole+2),VID_MEM_LAYER1_ADDR+8*80+9,2);
    }
    pan=scene==WINTER?(32+sine[(f>>3)&63])>>4:0;
    zvb_ctrl_l0_scr_x_low=pan; zvb_ctrl_l0_scr_x_high=0;
    if(w<160 || (scene==TITLE && f<80)) {
        switch(scene) {
        case TITLE: opening(f); break;
        case CANDLES: candles(f); break;
        case WINTER: winter(f); break;
        case PLAZA: plaza(f); break;
        case CLOCK: clock_scene(f); break;
        case FINALE: fireworks(f); break;
        }
    }
    if((scene==CLOCK && left<=120) || (scene==FINALE && f<80)) midnight(scene,f,left);
    if(scene==FINALE && left<=100) {
        actor(SMALL,160+(int16_t)(left-1),120-(left>>2));
        actors[used-1].flags=0;
    }
    publish();
    /* The largest plate occupies at most 60 KiB. Verify one KiB per
       refresh, then install the incoming props before reopening. */
    if(scene+1<SCENES && left<=69 && left>9)
        cached_tiles(scene+1,(69-left)*1024u,1024);
    if(scene+1<SCENES && left<=9 && left>3)
        install_props(scene+1,9-left);
}
