// SPDX-License-Identifier: GPL-2.0-only OR BSD-3-Clause
/* Read the current format without changing input, rate or deinterlacing. */
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <linux/videodev2.h>

static int64_t now_us(void)
{
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return (int64_t)t.tv_sec * 1000000 + t.tv_nsec / 1000;
}

static void check(int result, const char *operation)
{
	if (result < 0) {
		perror(operation);
		exit(1);
	}
}

#define CALL(op, arg) check(ioctl(fd, op, &(arg)), #op)

int main(int argc, char **argv)
{
	if (argc != 2)
		return 1;
	int fd = open(argv[1], O_RDWR | O_NONBLOCK);
	check(fd, "Open camera");
	struct v4l2_format fmt = { .type = V4L2_BUF_TYPE_VIDEO_CAPTURE };
	struct v4l2_streamparm rate = { .type = fmt.type };
	CALL(VIDIOC_G_FMT, fmt);
	CALL(VIDIOC_G_PARM, rate);
	struct v4l2_pix_format p = fmt.fmt.pix;
	struct v4l2_fract r = rate.parm.capture.timeperframe;
	if (p.pixelformat != V4L2_PIX_FMT_UYVY || p.width != 720 ||
	    p.height > 576 || !p.height || p.bytesperline != 1440) {
		fputs("Expected GV-USB2 UYVY video.", stderr);
		return 1;
	}
	unsigned int size = p.height * p.bytesperline;
	unsigned char *previous = malloc(size);
	if (!previous)
		return 1;
	struct v4l2_requestbuffers req = {
		.count = 8, .type = fmt.type, .memory = V4L2_MEMORY_MMAP
	};
	CALL(VIDIOC_REQBUFS, req);
	unsigned char *maps[VIDEO_MAX_FRAME];
	if (!req.count || req.count > VIDEO_MAX_FRAME)
		return 1;
	for (unsigned int i = 0; i < req.count; ++i) {
		struct v4l2_buffer b = { .type = req.type, .memory = req.memory, .index = i };
		CALL(VIDIOC_QUERYBUF, b);
		if (b.length < size)
			return 1;
		maps[i] = mmap(NULL, b.length, PROT_READ | PROT_WRITE, MAP_SHARED, fd, b.m.offset);
		if (maps[i] == MAP_FAILED) {
			perror("mmap");
			return 1;
		}
		CALL(VIDIOC_QBUF, b);
	}
	CALL(VIDIOC_STREAMON, req.type);
	printf("720x%u UYVY %s, reported capture FPS %.6f\n", p.height,
	       p.field == V4L2_FIELD_NONE ? "progressive" : "interlaced",
	       r.numerator ? (double)r.denominator / r.numerator : 0);
	struct pollfd pollfd = { .fd = fd, .events = POLLIN };
	int64_t start = now_us();
	int valid = 0;
	while (now_us() - start < 30000000) {
		int ready = poll(&pollfd, 1, 250);
		check(ready, "poll");
		if (!ready)
			continue;
		struct v4l2_buffer b = { .type = req.type, .memory = req.memory };
		int rc = ioctl(fd, VIDIOC_DQBUF, &b);
		int64_t arrival = now_us();
		if (rc < 0 && errno == EAGAIN)
			continue;
		check(rc, "VIDIOC_DQBUF");
		if (b.index >= req.count)
			return 1;
		int bad = (b.flags & V4L2_BUF_FLAG_ERROR) || b.bytesused != size;
		int same = -1;
		double mad = -1;
		unsigned char *frame = maps[b.index];
		if (!bad && valid) {
			same = memcmp(previous, frame, size) == 0;
			/* One luma sample per eight pixels, on every line. */
			unsigned int delta = 0;
			for (unsigned int j = 1; j < size; j += 16)
				delta += abs(frame[j] - previous[j]);
			mad = (double)delta / (size / 16);
		}
		if (!bad)
			memcpy(previous, frame, size);
		valid = !bad;
		long long stamp = (long long)b.timestamp.tv_sec * 1000000 + b.timestamp.tv_usec;
		printf("%u,%lld,%lld,%d,%d,%.4f\n", b.sequence, stamp - start,
		       (long long)(arrival - start), bad, same, mad);
		CALL(VIDIOC_QBUF, b);
	}
	CALL(VIDIOC_STREAMOFF, req.type);
	free(previous);
	close(fd);
	return 0;
}
