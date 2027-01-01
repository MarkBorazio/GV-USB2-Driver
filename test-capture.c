// SPDX-License-Identifier: GPL-2.0-only OR BSD-3-Clause
/* Replay a 30 fps stream through the same capture loop used by the app. */
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <linux/videodev2.h>

static unsigned int count;
static unsigned char picture[720 * 480 * 2];

static int simulated_ioctl(unsigned long op, void *arg)
{
	struct v4l2_buffer *b = arg;
	switch (op) {
	case VIDIOC_G_FMT:
		((struct v4l2_format *)arg)->fmt.pix = (struct v4l2_pix_format) {
			.width = 720, .height = 480, .bytesperline = 1440,
			.pixelformat = V4L2_PIX_FMT_UYVY, .field = V4L2_FIELD_INTERLACED
		};
		break;
	case VIDIOC_G_PARM:
		((struct v4l2_streamparm *)arg)->parm.capture.timeperframe =
			(struct v4l2_fract){2, 1};
		break;
	case VIDIOC_QUERYBUF:
		b->length = sizeof(picture);
		break;
	case VIDIOC_DQBUF:
		b->sequence = count + (count >= 40);
		b->bytesused = sizeof(picture);
		b->timestamp.tv_sec = count / 30;
		b->timestamp.tv_usec = count % 30 * 1000000 / 30;
		if (count != 10)
			memset(picture, count & 255, sizeof(picture));
		if (count == 50)
			b->flags = V4L2_BUF_FLAG_ERROR;
		count++;
		break;
	case VIDIOC_STREAMOFF:
		assert(count == 900);
		break;
	}
	return 0;
}

static int simulated_clock(struct timespec *t)
{
	t->tv_sec = count / 30;
	t->tv_nsec = (count % 30) * 1000000000L / 30;
	return 0;
}

#define ioctl(fd, op, arg) simulated_ioctl(op, arg)
#define clock_gettime(clock, t) simulated_clock(t)
#define mmap(...) picture
#define poll(p, n, timeout) ((p)->fd >= 0)
#include "capture.c"
