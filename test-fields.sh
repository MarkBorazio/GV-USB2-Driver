#!/bin/sh
# Compile the actual field handling functions against minimal userspace stubs.
set -eu
tmp=$(mktemp -d)
trap 'rm -f "$tmp/test.c" "$tmp/test"; rmdir "$tmp"' EXIT
{
cat <<'C'
#include <assert.h>
#include <stdbool.h>
#include <string.h>
#include <stdint.h>
typedef uint8_t u8;
typedef unsigned u32;
#define atomic_inc(x) (++*(x))
#define READ_ONCE(x) (x)
#define V4L2_STD_525_60 1
#define V4L2_FIELD_NONE 1
#define V4L2_FIELD_INTERLACED 4
#define dev_warn(...) assert(0)
#define gvusb2_note_frame(dev, ns) ((void)0)
#define ktime_get_ns() 0
enum vb2_buffer_state { VB2_BUF_STATE_DONE, VB2_BUF_STATE_ERROR };
struct v4l2_fract { unsigned numerator, denominator; };
struct buffer {
 struct { unsigned length; } planes[1];
 long timestamp;
 unsigned payload;
};
struct gvusb2_vb {
 int line_pos, buf_pos, field;
 struct { unsigned sequence, field; struct buffer vb2_buf; } vb;
};
#define GVUSB2_INPUT_COMPOSITE 0
#define GVUSB2_INPUT_SVIDEO 1
#define V4L2_STD_NTSC_M 1
#define V4L2_STD_NTSC 5
#include <errno.h>
typedef int s32;
static int regs[256], fail_write;
static int i2c_smbus_read_byte_data(int *c, int r) { return regs[r]; }
static int i2c_smbus_write_byte_data(int *c, int r, int v) {
 if(fail_write) return -EIO;
 regs[r]=v;
 return 0;
}
struct gvusb2_vid { int i2c_client, input_num, standard, sequence, overflows; unsigned fps_override; struct gvusb2_vb *current_buf; };
static bool progressive_240p;
void get_resolution(struct gvusb2_vid *, int *, int *);
static u8 pixels[720*576*2], input[720*240*2];
static struct gvusb2_vb slot;
static int count, errors;
#define vb2_plane_vaddr(b,i) pixels
#define vb2_set_plane_payload(b,i,n) ((b)->payload=(n))
static void vb2_buffer_done(struct buffer *b, enum vb2_buffer_state state) {
 if (state == VB2_BUF_STATE_ERROR) { assert(!b->payload); errors++; return; }
 assert(b->payload == b->planes[0].length);
 count++;
}
static struct gvusb2_vb *gvusb2_vid_next_buffer(struct gvusb2_vid *dev) {
 int w,h;
 get_resolution(dev,&w,&h);
 memset(&slot,0,sizeof(slot));
 slot.vb.vb2_buf.planes[0].length=w*h*2;
 return &slot;
}
C
sed -n '/^bool gvusb2_is_240p/,/^static int gvusb2_parm/{ /^static int gvusb2_parm/!p; }' gvusb2-v4l2.c
sed -n '/^static int gvusb2_select_input/,/^static int gvusb2_vb2_start_streaming/{ /^static int gvusb2_vb2_start_streaming/!p; }' gvusb2-v4l2.c
sed -n '/^void gvusb2_vid_copy_video/,/^void gvusb2_vid_process_data/{ /^void gvusb2_vid_process_data/!p; }' gvusb2-vid.c | sed '$d'
cat <<'C'
int main(void) {
 struct gvusb2_vid d={.standard=1};
 regs[2]=0xc3; regs[0x1c]=0x9f;
 d.input_num=1;
 assert(!gvusb2_restore_decoder(&d) && regs[2]==0xd7 && regs[0x1c]==8);
 d.standard=2; d.input_num=0;
 assert(!gvusb2_restore_decoder(&d) && regs[2]==0xc3 && regs[0x1c]==15);
 fail_write=1;
 assert(gvusb2_select_input(&d,1)==-EIO && d.input_num==0);
 fail_write=0; d.standard=1;
 d.fps_override=5982611;
 assert(gvusb2_interval(&d).numerator==200000 && gvusb2_interval(&d).denominator==5982611);
 progressive_240p=true;
 assert(gvusb2_interval(&d).numerator==100000 && gvusb2_interval(&d).denominator==5982611);
 d.fps_override=0;
 progressive_240p=true;
 assert(gvusb2_interval(&d).denominator==60000 && gvusb2_interval(&d).numerator==1001);
 gvusb2_vid_process_status_packet(&d,0);
 for(int i=0;i<120;i++){
  memset(input,i,sizeof(input));
  gvusb2_vid_copy_video(&d,input,1711);
  gvusb2_vid_copy_video(&d,input+1711,sizeof(input)-1711);
  gvusb2_vid_process_status_packet(&d,i<60?0:64);
  assert(count==i+1 && !memcmp(input,pixels,sizeof(input)));
 }
 gvusb2_vid_copy_video(&d,input,100);
 gvusb2_vid_process_status_packet(&d,0);
 assert(errors==1 && count==120);
 d.standard=2;
 assert(!gvusb2_is_240p(&d) && gvusb2_interval(&d).denominator==25);
 d.standard=1;
 progressive_240p=false;
 assert(gvusb2_interval(&d).denominator==30000);
 d.current_buf=NULL;
 gvusb2_vid_process_status_packet(&d,64);
 gvusb2_vid_copy_video(&d,input,sizeof(input));
 gvusb2_vid_process_status_packet(&d,0);
 assert(count==120);
 gvusb2_vid_copy_video(&d,input,sizeof(input));
 gvusb2_vid_process_status_packet(&d,64);
 assert(count==121);
}
C
} > "$tmp/test.c"
cc -std=c11 "$tmp/test.c" -o "$tmp/test"
"$tmp/test"
echo "Field tests passed"
