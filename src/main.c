#include "show.h"
#include <zos_sys.h>
#include <zos_vfs.h>
#include <zos_keyboard.h>
#include <zos_video.h>
#include <string.h>

static void say(const char *s) {
    uint16_t n=strlen(s);
    write(DEV_STDOUT,s,&n);
}
static uint8_t escape_pressed(void) {
    static uint8_t release;
    uint8_t buf[16],i;
    uint16_t n=sizeof(buf);
    if(read(DEV_STDIN,buf,&n)) return 0;
    for(i=0;i<n;i++) {
        if(buf[i]==KB_RELEASED) {release=1; continue;}
        if(!release && buf[i]==KB_ESC) return 1;
        release=0;
    }
    return 0;
}
uint8_t scene_index;
uint16_t scene_frame;
void run_show(void) {
    for(scene_index=0;scene_index<SCENES;scene_index++) {
        if(scene_index!=TITLE) stage_enter(scene_index);
        for(scene_frame=0;scene_frame<duration[scene_index];scene_frame++) {
            gfx_wait_vblank(&video);
            music_frame();
            stage_frame(scene_index,scene_frame);
            gfx_wait_end_vblank(&video);
            if(escape_pressed()) return;
        }
    }
}
int main(void) {
    const char *error;
    uint8_t old=zvb_config_dev_idx;
    say("Paper Parade - unfolding the stage...\n");
    error=load_show();
    if(!error && ioctl(DEV_STDIN,KB_CMD_SET_MODE,(void*)(KB_MODE_RAW|KB_READ_NON_BLOCK)))
        error="Keyboard initialization failed";
    if(!error) {
        stage_init();
        stage_enter(TITLE);
        music_begin();
        gfx_wait_end_vblank(&video);
        gfx_wait_vblank(&video);
        gfx_enable_screen(1);
        gfx_wait_end_vblank(&video);
        run_show();
        music_end();
        stage_stop();
        ioctl(DEV_STDIN,KB_CMD_SET_MODE,(void*)(KB_MODE_COOKED|KB_READ_BLOCK));
        ioctl(DEV_STDOUT,CMD_RESET_SCREEN,0);
    }
    free_show();
    if(error) zvb_config_dev_idx=old;
    if(error) {say("Paper Parade could not load: "); say(error); say("\n"); return 1;}
    say("Paper Parade - Happy New Year!\n");
    return 0;
}
